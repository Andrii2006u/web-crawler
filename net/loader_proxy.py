"""Шаблон Proxy: «чемний» посередник між сканером і мережею.

Проблема: сканер не повинен
  - завантажувати ту саму сторінку двічі (наприклад, після паузи або коли
    на неї ведуть посилання з різних сторінок);
  - заходити на сторінки, заборонені у robots.txt (НФВ-6);
  - засипати сайт запитами без перерви (НФВ-6).
Усе це можна було б написати прямо в Crawler, але тоді ядро стало б великим
і заплутаним. Тому ці перевірки винесено в окремий клас, який має той самий
метод load(), що й HttpLoader. Сканер навіть не знає, що працює через проксі.
"""
import time
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

from net.http_loader import PageLoader


class LoaderProxy(PageLoader):
    def __init__(self, real_loader, delay=0.5, check_robots=True):
        self.real_loader = real_loader
        self.delay = delay                 # пауза між запитами до одного сайту, с
        self.check_robots = check_robots
        self.cache = {}                    # адреса -> LoadedPage
        self.robots = {}                   # сайт -> RobotFileParser
        self.last_request = {}             # сайт -> час останнього запиту
        self.cache_hits = 0                # скільки разів сторінку взято з кешу

    def load(self, url):
        """Повертає LoadedPage або None, якщо сторінку заборонено в robots.txt."""
        if url in self.cache:
            self.cache_hits += 1
            return self.cache[url]
        if self.check_robots and not self.is_allowed(url):
            return None
        self._wait_for_turn(url)
        page = self.real_loader.load(url)
        self.cache[url] = page
        return page

    def is_allowed(self, url):
        site = self._site(url)
        if site not in self.robots:
            self.robots[site] = self._read_robots(site)
        parser = self.robots[site]
        return parser is None or parser.can_fetch("StudentWebCrawler", url)

    def _read_robots(self, site):
        """Завантажує robots.txt сайту. Якщо файлу немає — дозволено все (None)."""
        self._wait_for_turn(site)
        answer = self.real_loader.load(site + "/robots.txt")
        if answer.status != 200:
            return None
        parser = RobotFileParser()
        parser.parse(answer.html.splitlines())
        return parser

    def _wait_for_turn(self, url):
        site = self._site(url)
        passed = time.time() - self.last_request.get(site, 0)
        if passed < self.delay:
            time.sleep(self.delay - passed)
        self.last_request[site] = time.time()

    @staticmethod
    def _site(url):
        parts = urlparse(url)
        return "%s://%s" % (parts.scheme, parts.netloc)
