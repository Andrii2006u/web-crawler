"""Завантаження сторінок з інтернету по HTTP."""
import time
from dataclasses import dataclass

import requests


@dataclass
class LoadedPage:
    url: str          # кінцева адреса (після перенаправлень)
    status: int       # код відповіді HTTP (200, 404, ...); 0 якщо сайт недоступний
    html: str
    load_time_ms: int


class PageLoader:
    """Спільний інтерфейс для всіх завантажувачів.

    Ядро сканера знає лише про цей клас, тому йому однаково,
    хто саме завантажує сторінку: справжній HttpLoader чи LoaderProxy.
    """

    def load(self, url):
        raise NotImplementedError


class HttpLoader(PageLoader):
    """Справжній завантажувач: просто робить HTTP-запит."""

    def __init__(self, timeout=10):
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers["User-Agent"] = "StudentWebCrawler/1.0"

    def load(self, url):
        start = time.time()
        try:
            resp = self.session.get(url, timeout=self.timeout)
            # якщо сервер не вказав кодування, вгадуємо його за вмістом (НФВ-5)
            if "charset" not in resp.headers.get("Content-Type", "").lower():
                resp.encoding = resp.apparent_encoding
            content_type = resp.headers.get("Content-Type", "text/html")
            html = resp.text if ("html" in content_type or "text/plain" in content_type) else ""
            status = resp.status_code
            final_url = resp.url
        except requests.RequestException:
            html, status, final_url = "", 0, url
        ms = int((time.time() - start) * 1000)
        return LoadedPage(final_url, status, html, ms)
