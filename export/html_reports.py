"""Шаблон Template Method: однакова структура всіх HTML-файлів звіту.

Проблема: при експорті створюються файли трьох видів — головна сторінка
(index.html), сторінка для кожної відвіданої сторінки сайту і сторінка
статистики (stats.html). У всіх них однакові «шапка» зі стилями, меню і
«підвал», а відрізняється лише заголовок і основний вміст.
Тому алгоритм побудови файлу (метод save) записано один раз у базовому
класі, а нащадки перевизначають тільки ті кроки, що відрізняються:
title() і body(). Новий вид звіту = новий маленький клас (НФВ-9).
"""
import html
import os
import re

from core.models import now_text

STYLE = """body{font-family:Arial,sans-serif;max-width:900px;margin:20px auto;color:#222}
nav a{margin-right:15px} table{border-collapse:collapse;width:100%}
td,th{border:1px solid #999;padding:4px 8px;text-align:left} mark{background:#ffe066}
.frag{background:#f4f4f4;padding:6px;margin:6px 0} footer{margin-top:30px;color:#777;font-size:13px}"""


class HtmlReport:
    """Базовий клас. save() — шаблонний метод, його нащадки не змінюють."""

    def __init__(self, task, root_prefix=""):
        self.task = task
        self.root_prefix = root_prefix     # "../../" — шлях до кореня звіту з вкладених тек

    def save(self, path):
        content = self.header() + self.body() + self.footer()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)

    # ----- спільні кроки -----
    def header(self):
        return ("<!doctype html>\n<html lang=\"uk\"><head><meta charset=\"utf-8\">"
                "<title>%s</title><style>%s</style></head><body>\n"
                "<nav><a href=\"%sindex.html\">Результати</a><a href=\"%sstats.html\">Статистика</a></nav>\n"
                "<h1>%s</h1>\n" % (self.esc(self.title()), STYLE, self.root_prefix,
                                   self.root_prefix, self.esc(self.title())))

    def footer(self):
        return ("<footer>Звіт веб-сканера. Завдання №%d, термін «%s». Створено %s.</footer>\n"
                "</body></html>\n" % (self.task.id, self.esc(self.task.search_term), now_text()))

    # ----- кроки, які визначають нащадки -----
    def title(self):
        raise NotImplementedError

    def body(self):
        raise NotImplementedError

    @staticmethod
    def esc(text):
        return html.escape(str(text))


class IndexReport(HtmlReport):
    """index.html — список сторінок, де знайдено термін, у вигляді дерева розділів."""

    def __init__(self, task, tree, file_of_page):
        super().__init__(task)
        self.tree = tree
        self.file_of_page = file_of_page   # page.id -> відносний шлях файлу

    def title(self):
        return "Результати пошуку «%s»" % self.task.search_term

    def body(self):
        text = ("<p>Стартова адреса: %s<br>Відвідано сторінок: %d, знайдено збігів: %d.</p>\n"
                % (self.esc(self.task.start_url), self.tree.page_count(), self.tree.match_count()))
        return text + self._section_html(self.tree)

    def _section_html(self, section):
        items = []
        for child in section.sorted_children():
            if child.is_section():
                items.append("<li><b>%s/</b> (сторінок: %d, збігів: %d)%s</li>" % (
                    self.esc(child.name), child.page_count(), child.match_count(),
                    self._section_html(child)))
            else:
                p = child.page
                items.append("<li><a href=\"%s\">%s</a> — %s, збігів: %d</li>" % (
                    self.file_of_page[p.id], self.esc(child.name), self.esc(p.title or p.url),
                    p.match_count))
        return "<ul>%s</ul>\n" % "".join(items)


class PageReport(HtmlReport):
    """Окремий файл для однієї сторінки: метадані, фрагменти і очищений текст."""

    def __init__(self, task, page, hits, metadata, root_prefix):
        super().__init__(task, root_prefix)
        self.page, self.hits, self.metadata = page, hits, metadata

    def title(self):
        return self.page.title or self.page.url

    def body(self):
        p = self.page
        rows = [("Адреса", "<a href=\"%s\">%s</a>" % (self.esc(p.url), self.esc(p.url))),
                ("Код відповіді", p.http_status), ("Глибина", p.depth),
                ("Розмір, байт", p.size_bytes), ("Час завантаження, мс", p.load_time_ms),
                ("Джерело", "ця програма" if p.source == "local" else "вузол " + p.source)]
        rows += [(name, self.esc(value)) for name, value in self.metadata.items()]
        table = "".join("<tr><th>%s</th><td>%s</td></tr>" % (k, v) for k, v in rows)
        frags = "".join("<div class=\"frag\">%s</div>" % self.highlight(h) for h in self.hits)
        return ("<table>%s</table>\n<h2>Знайдені фрагменти (%d)</h2>\n%s\n"
                "<h2>Текст сторінки без реклами і скриптів</h2>\n<p>%s</p>\n"
                % (table, len(self.hits), frags or "<p>Збігів немає.</p>",
                   self.highlight(p.clean_text)))

    def highlight(self, text):
        """Виділяє пошуковий термін тегом <mark>."""
        pattern = re.compile(re.escape(self.task.search_term), re.IGNORECASE)
        return pattern.sub(lambda m: "<mark>%s</mark>" % m.group(0), self.esc(text))


class StatsReport(HtmlReport):
    """stats.html — статистика відвіданих сайтів."""

    def __init__(self, task, stats):
        super().__init__(task)
        self.stats = stats

    def title(self):
        return "Статистика відвіданих сайтів"

    def body(self):
        head = ("<tr><th>Сайт</th><th>Сторінок</th><th>Помилок</th><th>Збігів</th>"
                "<th>Середній час, мс</th><th>Останній візит</th></tr>")
        rows = "".join("<tr><td>%s</td><td>%d</td><td>%d</td><td>%d</td><td>%d</td><td>%s</td></tr>"
                       % (self.esc(s["site"]), s["pages"], s["errors"], s["matches"] or 0,
                          s["avg_ms"] or 0, s["last_visit"]) for s in self.stats)
        return "<table>%s%s</table>\n" % (head, rows)
