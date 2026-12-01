"""Головне вікно програми."""
import os
import queue
import socket
import tkinter as tk
import webbrowser
from pathlib import Path
from datetime import datetime
from tkinter import filedialog, messagebox, ttk

from core.crawler import Crawler
from core.models import STATUS_FINISHED, STATUS_PAUSED, STATUS_RUNNING
from core.site_tree import build_site_tree
from export.exporter import export_task
from p2p.page_sharing import PageSharing
from p2p.peer_node import PeerNode
from ui.p2p_window import P2PWindow
from ui.stats_window import StatsWindow
from ui.task_dialog import TaskDialog
from ui.look import TEXT_OPTIONS, bigger_fonts, light_window


class MainWindow(tk.Tk):
    def __init__(self, task_repo, page_repo, snapshot_repo, loader, results_dir):
        super().__init__()
        light_window(self)
        bigger_fonts(self)
        self.title("Веб-сканер")
        self.geometry("1200x720")

        self.task_repo = task_repo
        self.page_repo = page_repo
        self.snapshot_repo = snapshot_repo
        self.loader = loader
        self.results_dir = results_dir
        self.crawlers = {}             # task_id -> Crawler
        self.events = queue.Queue()    # події з інших потоків (сканер, P2P)
        self.p2p_log = []

        # P2P-вузол: ім'я = ім'я комп'ютера
        self.node = PeerNode(socket.gethostname(),
                             on_message=lambda peer, msg: self.sharing.handle(peer, msg),
                             on_log=lambda text: self.events.put(("log", text)))
        self.sharing = PageSharing(self.node, page_repo, lambda: list(self.crawlers.values()),
                                   on_remote_page=lambda page: self.events.put(("page", page)))

        self._recover_after_crash()
        self._build()
        self.refresh_tasks()
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.after(200, self._poll_events)

    # ---------- побудова вікна ----------
    def _build(self):
        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")    # світла тема, однакова на всіх ОС
        style.configure("Treeview", rowheight=26)

        toolbar = ttk.Frame(self, padding=(8, 8, 8, 0))
        toolbar.pack(fill="x")
        for text, command in (("Нове завдання", self.new_task), ("Старт / Продовжити", self.start_task),
                              ("Пауза", self.pause_task), ("Видалити", self.delete_task),
                              ("Експорт у HTML", self.export)):
            ttk.Button(toolbar, text=text, command=command).pack(side="left", padx=3)
        ttk.Button(toolbar, text="Мережа (P2P)", command=self.show_p2p).pack(side="right", padx=3)
        ttk.Button(toolbar, text="Статистика сайтів", command=self.show_stats).pack(side="right", padx=3)

        paned = ttk.PanedWindow(self, orient="horizontal")
        paned.pack(fill="both", expand=True, padx=8, pady=8)

        # ліва частина: список завдань
        left = ttk.LabelFrame(paned, text="Завдання", padding=5)
        self.tasks_view = ttk.Treeview(left, columns=("id", "term", "status"), show="headings")
        for col, text, width in (("id", "№", 40), ("term", "Термін", 110), ("status", "Статус", 90)):
            self.tasks_view.heading(col, text=text)
            self.tasks_view.column(col, width=width)
        self.tasks_view.pack(fill="both", expand=True)
        self.tasks_view.bind("<<TreeviewSelect>>", lambda e: self.show_pages())
        self.task_info = ttk.Label(left, text="", wraplength=230, justify="left")
        self.task_info.pack(fill="x", pady=(6, 0))
        paned.add(left, weight=1)

        # права частина: вкладки «Сторінки» і «Структура сайту» + фрагменти
        right = ttk.Frame(paned)
        self.tabs = tabs = ttk.Notebook(right)
        tabs.pack(fill="both", expand=True)

        cols = (("url", "Адреса", 330), ("depth", "Глибина", 60), ("status", "Код", 50),
                ("title", "Заголовок", 170), ("matches", "Збігів", 55), ("ms", "Час, мс", 60),
                ("source", "Джерело", 90))
        pages_tab = ttk.Frame(tabs, padding=5)
        self.pages_view = ttk.Treeview(pages_tab, columns=[c[0] for c in cols], show="headings")
        for col, text, width in cols:
            self.pages_view.heading(col, text=text)
            self.pages_view.column(col, width=width)
        self.pages_view.pack(fill="both", expand=True)
        self.pages_view.bind("<<TreeviewSelect>>", lambda e: self.show_hits())
        tabs.add(pages_tab, text="Сторінки")

        tree_tab = ttk.Frame(tabs, padding=5)
        self.site_view = ttk.Treeview(tree_tab, columns=("pages", "matches"))
        self.site_view.heading("#0", text="Розділ / сторінка")
        self.site_view.heading("pages", text="Сторінок")
        self.site_view.heading("matches", text="Збігів")
        self.site_view.column("#0", width=420)
        self.site_view.column("pages", width=80)
        self.site_view.column("matches", width=80)
        self.site_view.pack(fill="both", expand=True)
        tabs.add(tree_tab, text="Структура сайту")

        hits_box = ttk.LabelFrame(right, text="Метадані і знайдені фрагменти", padding=5)
        hits_box.pack(fill="both", expand=False, pady=(8, 0))
        self.hits_text = tk.Text(hits_box, height=9, wrap="word", **TEXT_OPTIONS)
        self.hits_text.pack(fill="both", expand=True)
        self.hits_text.tag_configure("term", background="#ffe066")
        paned.add(right, weight=4)

        self.status_var = tk.StringVar(value="Готово")
        ttk.Label(self, textvariable=self.status_var, anchor="w", padding=(10, 3)).pack(fill="x")

    # ---------- дії кнопок ----------
    def selected_task_id(self):
        sel = self.tasks_view.selection()
        return int(sel[0]) if sel else None

    def new_task(self):
        dialog = TaskDialog(self)
        self.wait_window(dialog)
        if dialog.result:
            task = self.task_repo.add(dialog.result)
            self.refresh_tasks(select=task.id)

    def start_task(self):
        task_id = self.selected_task_id()
        if task_id is None:
            messagebox.showinfo("Веб-сканер", "Спочатку виберіть завдання")
            return
        crawler = self.crawlers.get(task_id)
        if crawler and crawler.is_running():
            return
        task = self.task_repo.get(task_id)
        if task.status == STATUS_FINISHED:
            messagebox.showinfo("Веб-сканер", "Це завдання вже завершене")
            return
        crawler = Crawler(task, self.loader, self.task_repo, self.page_repo,
                          on_page=lambda p: self.events.put(("page", p)),
                          on_finish=lambda t: self.events.put(("finish", t)),
                          on_claim=lambda url: self.sharing.claim(task, url),
                          on_visited=lambda p, hits, links: self.sharing.share(task, p, hits, links))
        snapshot = self.snapshot_repo.load(task_id)       # Memento: відновлюємо стан після паузи
        if snapshot:
            crawler.restore(snapshot)
        self.crawlers[task_id] = crawler
        crawler.start()
        self.status_var.set("Сканування завдання №%d..." % task_id)
        self.refresh_tasks(select=task_id)

    def pause_task(self):
        crawler = self.crawlers.get(self.selected_task_id())
        if crawler and crawler.is_running():
            crawler.pause()
            self.status_var.set("Зупиняю сканування після поточної сторінки...")

    def delete_task(self):
        task_id = self.selected_task_id()
        if task_id is None:
            return
        crawler = self.crawlers.get(task_id)
        if crawler and crawler.is_running():
            messagebox.showwarning("Веб-сканер", "Спочатку поставте сканування на паузу")
            return
        if messagebox.askyesno("Веб-сканер", "Видалити завдання №%d разом з результатами?" % task_id):
            self.task_repo.delete(task_id)
            self.crawlers.pop(task_id, None)
            self.refresh_tasks()

    def export(self):
        task_id = self.selected_task_id()
        if task_id is None:
            messagebox.showinfo("Веб-сканер", "Спочатку виберіть завдання")
            return
        base = filedialog.askdirectory(title="Куди зберегти результати?", initialdir=self.results_dir)
        if not base:
            return
        folder = os.path.join(base, "task_%d_%s" % (task_id, datetime.now().strftime("%Y%m%d_%H%M%S")))
        try:
            index = export_task(self.task_repo.get(task_id), self.page_repo, folder)
        except OSError as e:
            messagebox.showerror("Веб-сканер", "Не вдалося записати файли:\n%s" % e)
            return
        if messagebox.askyesno("Веб-сканер", "Результати збережено в теку:\n%s\n\nВідкрити в браузері?" % folder):
            webbrowser.open(Path(index).resolve().as_uri())

    def show_stats(self):
        StatsWindow(self, self.page_repo.site_statistics())

    def show_p2p(self):
        P2PWindow(self, self.node, self.p2p_log)

    # ---------- оновлення таблиць ----------
    def refresh_tasks(self, select=None):
        self.tasks_view.delete(*self.tasks_view.get_children())
        for t in self.task_repo.get_all():
            self.tasks_view.insert("", "end", iid=str(t.id), values=(t.id, t.search_term, t.status))
        if select is not None and self.tasks_view.exists(str(select)):
            self.tasks_view.selection_set(str(select))
        self.show_pages()

    def show_pages(self):
        self.pages_view.delete(*self.pages_view.get_children())
        self.site_view.delete(*self.site_view.get_children())
        task_id = self.selected_task_id()
        if task_id is None:
            self.task_info.config(text="")
            return
        task = self.task_repo.get(task_id)
        self.task_info.config(text="Адреса: %s\nГлибина: %d, ліміт: %d" % (
            task.start_url, task.max_depth, task.max_pages))
        pages = self.page_repo.get_by_task(task_id)
        for p in pages:
            self._add_page_row(p)
        self._fill_tree("", build_site_tree(pages))

    def _fill_tree(self, parent_id, section):
        """Composite: однаково показуємо і розділ, і сторінку."""
        for child in section.sorted_children():
            item = self.site_view.insert(parent_id, "end", text=child.name,
                                         values=(child.page_count(), child.match_count()), open=True)
            if child.is_section():
                self._fill_tree(item, child)

    def _add_page_row(self, p):
        if p.id is None or self.pages_view.exists(str(p.id)):
            return
        source = "ця програма" if p.source == "local" else p.source
        self.pages_view.insert("", "end", iid=str(p.id), values=(
            p.url, p.depth, p.http_status, p.title, p.match_count, p.load_time_ms, source))

    def show_hits(self):
        sel = self.pages_view.selection()
        self.hits_text.delete("1.0", "end")
        if not sel:
            return
        page_id = int(sel[0])
        for name, value in self.page_repo.get_metadata(page_id).items():
            self.hits_text.insert("end", "%s: %s\n" % (name, value))
        hits = self.page_repo.get_hits(page_id)
        self.hits_text.insert("end", "\nЗнайдено збігів: %d\n" % len(hits))
        for h in hits:
            self.hits_text.insert("end", "• " + h + "\n")
        self._highlight_term()

    def _highlight_term(self):
        task = self.task_repo.get(self.selected_task_id())
        start = "1.0"
        while True:
            pos = self.hits_text.search(task.search_term, start, stopindex="end", nocase=True)
            if not pos:
                break
            end = "%s+%dc" % (pos, len(task.search_term))
            self.hits_text.tag_add("term", pos, end)
            start = end

    def _poll_events(self):
        """Забирає події від інших потоків (Tkinter можна чіпати лише з головного потоку)."""
        while not self.events.empty():
            kind, obj = self.events.get()
            if kind == "page" and obj.task_id == self.selected_task_id():
                self._add_page_row(obj)
            elif kind == "finish":
                self._on_finish(obj)
            elif kind == "log":
                self.p2p_log.append(datetime.now().strftime("%H:%M:%S  ") + obj)
        self.after(200, self._poll_events)

    def _on_finish(self, task):
        crawler = self.crawlers[task.id]
        if task.status == STATUS_PAUSED:
            self.snapshot_repo.save(task.id, crawler.make_snapshot())   # Caretaker зберігає знімок
            text = "Завдання №%d на паузі, оброблено сторінок: %d" % (task.id, crawler.pages_done)
        else:
            self.snapshot_repo.delete(task.id)
            text = "Завдання №%d завершено, оброблено сторінок: %d" % (task.id, crawler.pages_done)
        self.status_var.set(text)
        self.refresh_tasks(select=self.selected_task_id())

    # ---------- запуск і закриття ----------
    def _recover_after_crash(self):
        """Якщо програму минулого разу закрили аварійно, завдання лишилось у статусі RUNNING."""
        for t in self.task_repo.get_all():
            if t.status == STATUS_RUNNING:
                self.task_repo.set_status(t.id, STATUS_PAUSED)

    def on_close(self):
        running = [c for c in self.crawlers.values() if c.is_running()]
        for c in running:
            c.pause()
        for c in running:
            c.wait(15)
            self.snapshot_repo.save(c.task.id, c.make_snapshot())
            self.task_repo.set_status(c.task.id, STATUS_PAUSED)
        self.node.close()
        self.destroy()
