"""Шаблон Memento: знімок стану сканування.

Проблема: користувач натискає «Пауза» або закриває програму посеред
сканування великого сайту. Потім він хоче продовжити з того самого місця,
а не починати все заново (ФВ-9, НФВ-4). Для цього треба зберегти чергу
адрес і множину відвіданих адрес — внутрішні дані об'єкта Crawler.

Щоб не відкривати «нутрощі» сканера іншим класам:
  - Crawler (Originator) сам створює знімок: make_snapshot();
  - Crawler сам відновлюється зі знімка: restore(snapshot);
  - SnapshotRepository (Caretaker, у storage/) лише зберігає знімок у БД
    як текст і не знає, що в ньому всередині.
"""
import json
from dataclasses import dataclass

from core.models import now_text


@dataclass(frozen=True)          # frozen: після створення знімок змінити не можна
class CrawlSnapshot:
    queue: tuple                 # елементи: (адреса, глибина, батьківська адреса)
    visited: tuple
    pages_done: int
    created_at: str

    @staticmethod
    def create(queue, visited, pages_done):
        return CrawlSnapshot(tuple(tuple(item) for item in queue), tuple(sorted(visited)),
                             pages_done, now_text())

    def to_text(self):
        return json.dumps({"queue": self.queue, "visited": self.visited,
                           "pages_done": self.pages_done, "created_at": self.created_at},
                          ensure_ascii=False)

    @staticmethod
    def from_text(text):
        data = json.loads(text)
        return CrawlSnapshot(tuple(tuple(item) for item in data["queue"]), tuple(data["visited"]),
                             data["pages_done"], data["created_at"])
