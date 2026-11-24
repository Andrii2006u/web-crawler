"""Шаблон Composite: дерево структури сайту.

Проблема: сайт складається з розділів (тек), у розділах є підрозділи і
сторінки. Програмі потрібно:
  - показати це дерево у вікні (ФВ-3);
  - для будь-якого розділу порахувати кількість сторінок і збігів;
  - при експорті розкласти HTML-файли по теках так само, як на сайті (ФВ-7).
Завдяки Composite розділ і окрема сторінка мають однакові методи
(page_count, match_count, files), тому код, що з ними працює, не перевіряє,
що перед ним: одна сторінка чи цілий розділ.
"""
from urllib.parse import unquote, urlparse


class SiteNode:
    """Спільний предок для сторінки і розділу."""

    def __init__(self, name):
        self.name = name

    def page_count(self):
        raise NotImplementedError

    def match_count(self):
        raise NotImplementedError

    def files(self, folder=""):
        """Повертає список пар (відносний шлях файлу, сторінка)."""
        raise NotImplementedError

    def is_section(self):
        return False


class PageLeaf(SiteNode):
    """Лист дерева — одна сторінка."""

    def __init__(self, name, page):
        super().__init__(name)
        self.page = page

    def page_count(self):
        return 1

    def match_count(self):
        return self.page.match_count

    def files(self, folder=""):
        name = self.name if self.name.endswith((".html", ".htm")) else self.name + ".html"
        return [(folder + name, self.page)]


class SectionNode(SiteNode):
    """Розділ сайту — містить сторінки та інші розділи."""

    def __init__(self, name):
        super().__init__(name)
        self.children = {}

    def is_section(self):
        return True

    def add(self, node):
        self.children[node.name] = node
        return node

    def section(self, name):
        """Повертає підрозділ з такою назвою (створює, якщо його ще немає)."""
        node = self.children.get(name)
        if node is None:
            node = self.add(SectionNode(name))
        elif not node.is_section():
            # рідкісний випадок: уже є сторінка з такою самою назвою
            node = self.section(name + "_dir")
        return node

    def page_count(self):
        return sum(child.page_count() for child in self.children.values())

    def match_count(self):
        return sum(child.match_count() for child in self.children.values())

    def files(self, folder=""):
        result = []
        for child in self.sorted_children():
            sub = folder + child.name + "/" if child.is_section() else folder
            result.extend(child.files(sub))
        return result

    def sorted_children(self):
        """Спочатку розділи, потім сторінки, усе за алфавітом."""
        return sorted(self.children.values(), key=lambda n: (not n.is_section(), n.name))


def build_site_tree(pages):
    """Будує дерево з плоского списку сторінок за їхніми адресами."""
    root = SectionNode("Сайти")
    for page in pages:
        parts = urlparse(page.url)
        section = root.section(parts.netloc.replace(":", "_"))   # ":" не можна в назві теки Windows
        path = unquote(parts.path)
        segments = [s for s in path.split("/") if s]
        if not segments or path.endswith("/"):
            segments.append("index.html")
        for folder in segments[:-1]:
            section = section.section(folder)
        name = segments[-1]
        if parts.query:
            name += "_" + "".join(c if c.isalnum() else "_" for c in parts.query)
        section.add(PageLeaf(name, page))
    return root
