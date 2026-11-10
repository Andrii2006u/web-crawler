"""Класи предметної області (просто дані, без логіки)."""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


# Статуси завдання сканування
STATUS_NEW = "NEW"
STATUS_RUNNING = "RUNNING"
STATUS_PAUSED = "PAUSED"
STATUS_FINISHED = "FINISHED"

# Звідки взялася сторінка: оброблена цією програмою чи отримана від іншого вузла
SOURCE_LOCAL = "local"


def now_text():
    """Поточний час у вигляді рядка для збереження в БД."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


@dataclass
class CrawlTask:
    """Завдання сканування: з якої адреси починати і що шукати."""
    start_url: str
    search_term: str
    max_depth: int = 2
    max_pages: int = 50
    same_domain_only: bool = True
    status: str = STATUS_NEW
    created_at: str = field(default_factory=now_text)
    id: Optional[int] = None


@dataclass
class Page:
    """Одна відвідана сторінка."""
    task_id: int
    url: str
    depth: int
    http_status: int
    title: str = ""
    size_bytes: int = 0
    load_time_ms: int = 0
    match_count: int = 0
    parent_url: Optional[str] = None
    clean_text: str = ""
    source: str = SOURCE_LOCAL
    loaded_at: str = field(default_factory=now_text)
    id: Optional[int] = None
