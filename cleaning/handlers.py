"""Шаблон Chain of Responsibility: очищення сторінки ланцюжком обробників.

Проблема: «сміття» на сторінці буває різне (скрипти, стилі, фрейми, коментарі,
реклама), і з часом з'являтимуться нові види. Якщо все чистити в одній
функції, вона буде рости і ламатися. Тому кожен вид сміття прибирає свій
маленький клас, а сторінка передається по ланцюжку від одного до іншого.
Щоб додати новий фільтр, достатньо написати один клас і вставити його
в ланцюжок у build_chain() (НФВ-9).
"""
from bs4 import Comment


class CleanHandler:
    """Базовий обробник: прибирає своє і передає сторінку далі."""
    name = "обробник"

    def __init__(self):
        self.next_handler = None

    def set_next(self, handler):
        self.next_handler = handler
        return handler          # щоб можна було писати a.set_next(b).set_next(c)

    def handle(self, soup, report):
        removed = self.clean(soup)
        report[self.name] = report.get(self.name, 0) + removed
        if self.next_handler:
            self.next_handler.handle(soup, report)

    def clean(self, soup):
        """Видаляє елементи і повертає, скільки видалено."""
        raise NotImplementedError


class TagHandler(CleanHandler):
    """Видаляє теги з заданими назвами разом із вмістом."""

    def __init__(self, name, tags):
        super().__init__()
        self.name = name
        self.tags = tags

    def clean(self, soup):
        found = soup.find_all(self.tags)
        for tag in found:
            tag.decompose()
        return len(found)


class CommentHandler(CleanHandler):
    name = "коментарі"

    def clean(self, soup):
        comments = soup.find_all(string=lambda s: isinstance(s, Comment))
        for c in comments:
            c.extract()
        return len(comments)


class AdHandler(CleanHandler):
    """Реклама розпізнається за словами в class або id елемента."""
    name = "реклама"
    AD_WORDS = ("advert", "ads", "banner", "promo", "sponsor", "reklama")

    def clean(self, soup):
        count = 0
        for tag in soup.find_all(True):
            if tag.decomposed:          # уже видалений разом з батьківським тегом
                continue
            names = " ".join(tag.get("class") or []) + " " + (tag.get("id") or "")
            names = names.lower().replace("_", "-")
            words = names.replace("-", " ").split()
            if any(w in self.AD_WORDS for w in words):
                tag.decompose()
                count += 1
        return count


def build_chain():
    """Збирає ланцюжок обробників. Порядок: від простого до складного."""
    first = TagHandler("скрипти", ["script", "noscript"])
    (first.set_next(TagHandler("стилі", ["style", "link"]))
          .set_next(TagHandler("фрейми", ["iframe", "embed", "object"]))
          .set_next(CommentHandler())
          .set_next(AdHandler()))
    return first
