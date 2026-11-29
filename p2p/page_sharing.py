"""Зв'язок між сканерами і P2P-вузлом.

Два вузли допомагають один одному, лише якщо в обох запущено завдання для
того самого сайту з тим самим терміном (ключ = сайт + термін).
"""
from urllib.parse import urlparse

from core.models import Page


def task_key(task):
    return urlparse(task.start_url).netloc, task.search_term.lower()


class PageSharing:
    def __init__(self, node, page_repo, get_crawlers, on_remote_page=None):
        self.node = node
        self.page_repo = page_repo
        self.get_crawlers = get_crawlers          # функція, що повертає список Crawler
        self.on_remote_page = on_remote_page or (lambda page: None)

    def claim(self, task, url):
        """Сканер узяв адресу в роботу — повідомляємо інших, щоб вони її не брали."""
        if self.node.peers:
            site, term = task_key(task)
            self.node.send_to_all({"type": "VISITED", "site": site, "term": term, "urls": [url]})

    def share(self, task, page, hits, links):
        """Сторінку оброблено — надсилаємо результат і знайдені посилання."""
        if self.node.peers:
            site, term = task_key(task)
            self.node.send_to_all({"type": "RESULT", "site": site, "term": term, "url": page.url,
                                   "depth": page.depth, "title": page.title,
                                   "status": page.http_status, "matches": page.match_count,
                                   "fragments": hits, "parent": page.parent_url, "links": links})

    def handle(self, peer, message):
        """Повідомлення від іншого вузла (викликається з потоку з'єднання)."""
        key = (message.get("site"), message.get("term"))
        for crawler in self.get_crawlers():
            if task_key(crawler.task) != key:
                continue
            if message.get("type") == "VISITED":
                for url in message.get("urls", []):
                    crawler.accept_remote_visited(url)
            elif message.get("type") == "RESULT":
                crawler.accept_remote_links(message["url"], int(message.get("depth", 0)),
                                            list(message.get("links", [])))
                page = Page(task_id=crawler.task.id, url=message["url"],
                            depth=int(message.get("depth", 0)),
                            http_status=int(message.get("status", 0)),
                            title=str(message.get("title", "")),
                            match_count=int(message.get("matches", 0)),
                            parent_url=message.get("parent"), source=peer.name)
                if self.page_repo.add(page, list(message.get("fragments", [])), {}):
                    self.on_remote_page(page)
