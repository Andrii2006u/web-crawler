"""Ядро програми: обхід сайту за посиланнями."""
import re
import threading
import time
from collections import deque
from urllib.parse import urldefrag, urljoin, urlparse

from bs4 import BeautifulSoup
from requests.utils import requote_uri

from cleaning.handlers import build_chain
from core.models import Page, STATUS_FINISHED, STATUS_PAUSED, STATUS_RUNNING
from core.snapshot import CrawlSnapshot


class Crawler:
    """Обходить сайт у ширину (спочатку всі сторінки глибини 1, потім 2 і т.д.).

    Працює в окремому потоці, щоб вікно програми не "зависало" (НФВ-2).
    Про кожну оброблену сторінку повідомляє через функцію on_page.
    """

    def __init__(self, task, loader, task_repo, page_repo,
                 on_page=None, on_finish=None, on_claim=None, on_visited=None):
        self.task = task
        self.loader = loader              # будь-який PageLoader (у програмі — LoaderProxy)
        self.task_repo = task_repo
        self.page_repo = page_repo
        self.cleaner = build_chain()      # ланцюжок обробників очищення
        self.on_page = on_page or (lambda page: None)
        self.on_finish = on_finish or (lambda task: None)
        self.on_claim = on_claim or (lambda url: None)                     # для P2P: «беру цю адресу»
        self.on_visited = on_visited or (lambda page, hits, links: None)   # для P2P: результат

        self._queue = deque([(self.clean_url(task.start_url), 0, None)])   # (адреса, глибина, батьківська адреса)
        self._visited = set()
        self.pages_done = 0
        self._remote_pending = set()       # адреси, які зараз обробляють інші вузли
        self.last_remote = 0              # коли останній раз щось прийшло від вузлів
        self.lock = threading.Lock()      # чергу змінюють і сканер, і потік P2P
        self._stop = threading.Event()
        self._thread = None

    # ---------- керування ----------
    def start(self):
        self._stop.clear()
        self.task.status = STATUS_RUNNING
        self.task_repo.set_status(self.task.id, STATUS_RUNNING)
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def pause(self):
        self._stop.set()

    def wait(self, timeout=None):
        if self._thread:
            self._thread.join(timeout)

    def is_running(self):
        return self._thread is not None and self._thread.is_alive()

    # ---------- Memento ----------
    def make_snapshot(self):
        with self.lock:
            return CrawlSnapshot.create(self._queue, self._visited, self.pages_done)

    def restore(self, snapshot):
        with self.lock:
            self._queue = deque(tuple(item) for item in snapshot.queue)
            self._visited |= set(snapshot.visited)
            self.pages_done = max(self.pages_done, snapshot.pages_done)

    # ---------- основний цикл ----------
    def _run(self):
        while not self._stop.is_set() and self.pages_done < self.task.max_pages:
            item = self._next_url()
            if item is None:
                if self._waiting_for_peers():
                    time.sleep(0.1)       # чекаємо посилань від інших вузлів
                    continue
                break                     # черга порожня — сайт оброблено
            url, depth, parent = item
            self.on_claim(url)            # одразу кажемо іншим вузлам, що цю адресу взяли ми
            try:
                page = self._process(url, depth, parent)
            except Exception as e:        # одна "погана" сторінка не зупиняє сканування (НФВ-3)
                print("Помилка обробки", url, e)
                continue
            if page is not None:
                self.on_page(page)

        if self._stop.is_set():
            self.task.status = STATUS_PAUSED
        else:
            self.task.status = STATUS_FINISHED
        self.task_repo.set_status(self.task.id, self.task.status)
        self.on_finish(self.task)

    def _next_url(self):
        with self.lock:
            while self._queue:
                url, depth, parent = self._queue.popleft()
                if url not in self._visited:
                    self._visited.add(url)
                    return url, depth, parent
            return None

    def _process(self, url, depth, parent):
        loaded = self.loader.load(url)
        if loaded is None:                # заборонено в robots.txt
            return None
        with self.lock:                   # після перенаправлення кінцеву адресу теж вважаємо відвіданою
            self._visited.add(self.clean_url(loaded.url))
        soup = BeautifulSoup(loaded.html, "html.parser")

        title = soup.title.get_text(strip=True) if soup.title else ""
        metadata = self._read_metadata(soup)
        links = self._find_links(soup, loaded.url)   # посилання беремо ДО очищення

        self.cleaner.handle(soup, {})
        text = soup.get_text(" ", strip=True)
        hits = self.find_term(text, self.task.search_term)

        page = Page(task_id=self.task.id, url=url, depth=depth, http_status=loaded.status,
                    title=title, size_bytes=len(loaded.html.encode("utf-8")),
                    load_time_ms=loaded.load_time_ms, match_count=len(hits),
                    parent_url=parent, clean_text=text)
        self.page_repo.add(page, hits, metadata)
        with self.lock:
            self.pages_done += 1
            if depth < self.task.max_depth:
                for link in links:
                    if link not in self._visited:
                        self._queue.append((link, depth + 1, url))
        self.on_visited(page, hits, links if depth < self.task.max_depth else [])
        return page

    # ---------- дані від інших вузлів (P2P) ----------
    def accept_remote_visited(self, url):
        """Інший вузол узяв цю адресу в роботу — нам її завантажувати не треба."""
        with self.lock:
            if url not in self._visited:
                self._visited.add(url)
                self._remote_pending.add(url)
            self.last_remote = time.time()

    def accept_remote_links(self, url, depth, links):
        """Інший вузол обробив сторінку: додаємо в чергу посилання, знайдені на ній."""
        with self.lock:
            self._visited.add(url)
            self._remote_pending.discard(url)
            self.last_remote = time.time()
            if depth < self.task.max_depth:
                for link in links:
                    if link not in self._visited and self._link_allowed(link):
                        self._queue.append((link, depth + 1, url))

    def _waiting_for_peers(self, max_wait=10):
        """Чи варто ще почекати: інші вузли обробляють сторінки і нещодавно щось надсилали."""
        with self.lock:
            return bool(self._remote_pending) and time.time() - self.last_remote < max_wait

    # ---------- допоміжні методи ----------
    def _find_links(self, soup, base_url):
        result = []
        for a in soup.find_all("a", href=True):
            link = self.clean_url(urljoin(base_url, a["href"]))
            if self._link_allowed(link) and link not in result:
                result.append(link)
        return result

    def _link_allowed(self, link):
        parsed = urlparse(link)
        if parsed.scheme not in ("http", "https"):
            return False
        if self.task.same_domain_only and \
                self._host(parsed.netloc) != self._host(urlparse(self.task.start_url).netloc):
            return False
        return True

    @staticmethod
    def _host(netloc):
        """example.com і www.example.com — це один сайт (багато сайтів перекидають на www)."""
        netloc = netloc.lower()
        return netloc[4:] if netloc.startswith("www.") else netloc

    @staticmethod
    def clean_url(url):
        """Приводить адресу до одного вигляду, щоб та сама сторінка не оброблялась двічі:
        прибирає #якір, кодує кирилицю (%D0%...) і додає "/" до адреси без шляху."""
        url, _ = urldefrag(url.strip())
        url = requote_uri(url)
        if not urlparse(url).path:
            url += "/"
        return url

    @staticmethod
    def _read_metadata(soup):
        data = {}
        for name in ("description", "keywords", "author"):
            tag = soup.find("meta", attrs={"name": name})
            if tag and tag.get("content"):
                data[name] = tag["content"]
        if soup.html and soup.html.get("lang"):
            data["lang"] = soup.html["lang"]
        return data

    @staticmethod
    def find_term(text, term, around=60):
        """Повертає фрагменти тексту навколо кожного входження терміна (без урахування регістру)."""
        fragments = []
        for m in re.finditer(re.escape(term), text, re.IGNORECASE):
            start = max(0, m.start() - around)
            end = min(len(text), m.end() + around)
            fragments.append("..." + text[start:end] + "...")
        return fragments
