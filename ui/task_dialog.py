"""Вікно створення нового завдання сканування."""
import tkinter as tk
from tkinter import messagebox, ttk
from urllib.parse import urlparse

from core.models import CrawlTask
from ui.look import light_window


class TaskDialog(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        light_window(self)
        self.title("Нове завдання сканування")
        self.resizable(False, False)
        self.result = None

        frame = ttk.Frame(self, padding=15)
        frame.pack(fill="both", expand=True)

        self.url_var = tk.StringVar(value="http://localhost:8000/index.html")
        self.term_var = tk.StringVar(value="Python")
        self.depth_var = tk.IntVar(value=2)
        self.pages_var = tk.IntVar(value=50)
        self.domain_var = tk.BooleanVar(value=True)

        ttk.Label(frame, text="Стартова адреса:").grid(row=0, column=0, sticky="w", pady=4)
        ttk.Entry(frame, textvariable=self.url_var, width=45).grid(row=0, column=1, pady=4)
        ttk.Label(frame, text="Пошуковий термін:").grid(row=1, column=0, sticky="w", pady=4)
        ttk.Entry(frame, textvariable=self.term_var, width=45).grid(row=1, column=1, pady=4)
        ttk.Label(frame, text="Глибина переходів:").grid(row=2, column=0, sticky="w", pady=4)
        ttk.Spinbox(frame, from_=0, to=10, textvariable=self.depth_var, width=6).grid(
            row=2, column=1, sticky="w", pady=4)
        ttk.Label(frame, text="Максимум сторінок:").grid(row=3, column=0, sticky="w", pady=4)
        ttk.Spinbox(frame, from_=1, to=5000, textvariable=self.pages_var, width=6).grid(
            row=3, column=1, sticky="w", pady=4)
        ttk.Checkbutton(frame, text="Тільки сторінки цього ж сайту",
                        variable=self.domain_var).grid(row=4, column=1, sticky="w", pady=4)

        buttons = ttk.Frame(frame)
        buttons.grid(row=5, column=0, columnspan=2, pady=(10, 0))
        ttk.Button(buttons, text="Створити", command=self._ok).pack(side="left", padx=5)
        ttk.Button(buttons, text="Скасувати", command=self.destroy).pack(side="left", padx=5)

        self.transient(parent)
        self.grab_set()

    def _ok(self):
        url = self.url_var.get().strip()
        term = self.term_var.get().strip()
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            messagebox.showerror("Помилка", "Адреса має починатися з http:// або https://", parent=self)
            return
        if not term:
            messagebox.showerror("Помилка", "Введіть пошуковий термін", parent=self)
            return
        try:
            depth, pages = int(self.depth_var.get()), int(self.pages_var.get())
        except (tk.TclError, ValueError):
            messagebox.showerror("Помилка", "Глибина і кількість сторінок мають бути числами", parent=self)
            return
        if depth < 0 or pages < 1:
            messagebox.showerror("Помилка", "Глибина не може бути від'ємною, а сторінок має бути хоча б 1",
                                 parent=self)
            return
        self.result = CrawlTask(start_url=url, search_term=term, max_depth=depth,
                                max_pages=pages, same_domain_only=self.domain_var.get())
        self.destroy()
