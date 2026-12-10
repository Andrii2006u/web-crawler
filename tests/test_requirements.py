"""Тести, які перевіряють виконання вимог (запуск: python -m unittest -v).

Для тестів піднімається локальний сервер з навчальним сайтом demo-site,
тому інтернет не потрібен.
"""
import functools
import os
import tempfile
import threading
import time
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from core.crawler import Crawler
from core.models import CrawlTask, STATUS_FINISHED, STATUS_PAUSED
from core.site_tree import build_site_tree
from cleaning.handlers import build_chain
from export.exporter import export_task
from net.http_loader import HttpLoader
from net.loader_proxy import LoaderProxy
from p2p.page_sharing import PageSharing
from p2p.peer_node import PeerNode
from storage.database import Database
from storage.repositories import PageRepository, SnapshotRepository, TaskRepository

HERE = os.path.dirname(os.path.abspath(__file__))
DEMO = os.path.join(HERE, "..", "demo-site")
DEMO_PAGES = 12     # усі сторінки demo-site, крім забороненої в robots.txt


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def start_demo_server():
    handler = functools.partial(QuietHandler, directory=DEMO)
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, "http://127.0.0.1:%d/" % server.server_address[1]


class Env:
    """База даних у тимчасовому файлі + репозиторії."""

    def __init__(self, path=None):
        self.path = path or tempfile.mktemp(suffix=".db")
        self.db = Database(self.path)
        self.tasks = TaskRepository(self.db)
        self.pages = PageRepository(self.db)
        self.snapshots = SnapshotRepository(self.db)

    def crawl(self, task, loader=None, **kwargs):
        loader = loader or LoaderProxy(HttpLoader(), delay=0)
        crawler = Crawler(task, loader, self.tasks, self.pages, **kwargs)
        crawler.start()
        crawler.wait(60)
        return crawler


class RequirementsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server, cls.base = start_demo_server()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def new_task(self, env, **kw):
        params = dict(start_url=self.base + "index.html", search_term="Python", max_depth=3, max_pages=100)
        params.update(kw)
        return env.tasks.add(CrawlTask(**params))

    def test_fr2_nfr1_whole_site_fast(self):
        """ФВ-2, НФВ-1: увесь тестовий сайт обходиться менш ніж за 5 секунд."""
        env = Env()
        task = self.new_task(env)
        start = time.time()
        env.crawl(task)
        seconds = time.time() - start
        pages = env.pages.get_by_task(task.id)
        print("\n  сторінок: %d, час: %.2f с" % (len(pages), seconds))
        self.assertEqual(len(pages), DEMO_PAGES)
        self.assertEqual(len({p.url for p in pages}), len(pages))       # без повторів
        self.assertLess(seconds, 5)

    def test_fr4_cleaning_chain(self):
        """ФВ-4: реклама, скрипт і коментар не впливають на пошук."""
        from bs4 import BeautifulSoup
        with open(os.path.join(DEMO, "index.html"), encoding="utf-8") as f:
            html = f.read()
        soup = BeautifulSoup(html, "html.parser")
        report = {}
        build_chain().handle(soup, report)
        text = soup.get_text(" ")
        print("\n  видалено:", report)
        self.assertEqual(len(Crawler.find_term(text, "python")), 1)
        self.assertNotIn("Акція", text)
        self.assertEqual(report["скрипти"], 1)
        self.assertEqual(report["реклама"], 1)
        self.assertEqual(report["коментарі"], 1)

    def test_fr12_nfr3_errors_do_not_stop(self):
        """ФВ-12, НФВ-3: сторінка 404 і недоступний сайт не зупиняють сканування."""
        env = Env()
        task = self.new_task(env)
        env.crawl(task)
        pages = {p.url: p for p in env.pages.get_by_task(task.id)}
        self.assertEqual(pages[self.base + "old-page.html"].http_status, 404)
        self.assertEqual(env.tasks.get(task.id).status, STATUS_FINISHED)

        task2 = self.new_task(env, start_url="http://127.0.0.1:9/")     # порт, де ніхто не слухає
        env.crawl(task2)
        page = env.pages.get_by_task(task2.id)[0]
        self.assertEqual(page.http_status, 0)
        self.assertEqual(env.tasks.get(task2.id).status, STATUS_FINISHED)

    def test_fr9_nfr4_resume_after_restart(self):
        """ФВ-9, НФВ-4: пауза, «перезапуск програми» і продовження без повторів."""
        env = Env()
        task = self.new_task(env)
        crawler = Crawler(task, LoaderProxy(HttpLoader(), delay=0), env.tasks, env.pages)
        crawler.on_page = lambda p: crawler.pause() if crawler.pages_done >= 4 else None
        crawler.start()
        crawler.wait(30)
        self.assertEqual(env.tasks.get(task.id).status, STATUS_PAUSED)
        env.snapshots.save(task.id, crawler.make_snapshot())
        done_before = len(env.pages.get_by_task(task.id))
        env.db.close()

        env2 = Env(env.path)                                   # нове з'єднання = новий запуск
        task = env2.tasks.get(task.id)
        loader = LoaderProxy(HttpLoader(), delay=0)
        crawler2 = Crawler(task, loader, env2.tasks, env2.pages)
        crawler2.restore(env2.snapshots.load(task.id))
        crawler2.start()
        crawler2.wait(30)
        pages = env2.pages.get_by_task(task.id)
        print("\n  до паузи: %d, після продовження: %d" % (done_before, len(pages)))
        self.assertEqual(len(pages), DEMO_PAGES)
        self.assertEqual(len(loader.cache), DEMO_PAGES - done_before)  # старі сторінки не завантажувались

    def test_nfr5_windows1251(self):
        """НФВ-5: сторінка в кодуванні Windows-1251 читається правильно."""
        env = Env()
        task = self.new_task(env)
        env.crawl(task)
        page = [p for p in env.pages.get_by_task(task.id) if p.url.endswith("archive-2015.html")][0]
        self.assertIn("Архів новин 2015 року", page.clean_text)
        self.assertEqual(page.match_count, 1)

    def test_nfr6_robots_and_delay(self):
        """НФВ-6: robots.txt виконується, між запитами до сайту є пауза."""
        env = Env()
        task = self.new_task(env)
        env.crawl(task)
        urls = [p.url for p in env.pages.get_by_task(task.id)]
        self.assertFalse(any("/private/" in u for u in urls))

        proxy = LoaderProxy(HttpLoader(), delay=0.3, check_robots=False)
        start = time.time()
        proxy.load(self.base + "index.html")
        proxy.load(self.base + "about.html")
        self.assertGreaterEqual(time.time() - start, 0.3)
        proxy.load(self.base + "index.html")                    # другий раз — з кешу
        self.assertEqual(proxy.cache_hits, 1)

    def test_fr3_fr7_tree_and_export(self):
        """ФВ-3, ФВ-7: дерево сайту і набір HTML-файлів з теками розділів."""
        env = Env()
        task = self.new_task(env)
        env.crawl(task)
        pages = env.pages.get_by_task(task.id)
        tree = build_site_tree(pages)
        self.assertEqual(tree.page_count(), len(pages))
        self.assertEqual(tree.match_count(), sum(p.match_count for p in pages))

        folder = tempfile.mkdtemp()
        index = export_task(task, env.pages, folder)
        files = [os.path.relpath(os.path.join(d, f), folder) for d, _, fs in os.walk(folder) for f in fs]
        print("\n  файлів у звіті:", len(files))
        self.assertTrue(os.path.exists(index))
        self.assertIn("stats.html", files)
        self.assertTrue(any(f.replace("\\", "/").endswith("courses/python.html") for f in files))
        python_file = os.path.join(folder, [f for f in files if f.endswith("python.html")][0])
        with open(python_file, encoding="utf-8") as f:
            self.assertIn("<mark>Python</mark>", f.read())

    def test_fr11_p2p_two_nodes_share_work(self):
        """ФВ-11: два вузли сканують один сайт і ділять роботу між собою."""
        envs = [Env(), Env()]
        tasks = [self.new_task(e) for e in envs]
        crawlers, nodes = [], []
        for i, env in enumerate(envs):
            holder = []
            node = PeerNode("вузол-%d" % (i + 1), on_message=lambda peer, msg, h=holder: h[0].handle(peer, msg))
            sharing = PageSharing(node, env.pages, lambda h=crawlers, i=i: [h[i]] if len(h) > i else [])
            holder.append(sharing)
            crawler = Crawler(tasks[i], LoaderProxy(HttpLoader(), delay=0.15), env.tasks, env.pages,
                              on_claim=lambda url, s=sharing, t=tasks[i]: s.claim(t, url),
                              on_visited=lambda p, hits, links, s=sharing, t=tasks[i]: s.share(t, p, hits, links))
            crawlers.append(crawler)
            nodes.append(node)
        nodes[0].start_listening(9123)
        nodes[1].connect("127.0.0.1", 9123)
        time.sleep(0.3)
        crawlers[0].start()
        time.sleep(0.07)           # у житті користувачі натискають «Старт» не одночасно
        crawlers[1].start()
        for c in crawlers:
            c.wait(60)
        for n in nodes:
            n.close()

        loaded_by = [{p.url for p in e.pages.get_by_task(t.id) if p.source == "local"}
                     for e, t in zip(envs, tasks)]
        total = [len(e.pages.get_by_task(t.id)) for e, t in zip(envs, tasks)]
        print("\n  вузол 1 завантажив: %d, вузол 2: %d, усього у кожного в БД: %s"
              % (len(loaded_by[0]), len(loaded_by[1]), total))
        self.assertEqual(len(loaded_by[0] | loaded_by[1]), DEMO_PAGES)   # разом обійшли весь сайт
        self.assertLess(len(loaded_by[0]), DEMO_PAGES)                    # і кожен зробив лише частину
        self.assertLess(len(loaded_by[1]), DEMO_PAGES)


if __name__ == "__main__":
    unittest.main()
