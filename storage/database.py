"""Підключення до SQLite і створення таблиць."""
import sqlite3
import threading

SCHEMA = """
CREATE TABLE IF NOT EXISTS crawl_task (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    start_url        TEXT    NOT NULL,
    search_term      TEXT    NOT NULL,
    max_depth        INTEGER NOT NULL CHECK (max_depth >= 0),
    max_pages        INTEGER NOT NULL CHECK (max_pages > 0),
    same_domain_only INTEGER NOT NULL DEFAULT 1,
    status           TEXT    NOT NULL,
    created_at       TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS page (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id      INTEGER NOT NULL REFERENCES crawl_task(id) ON DELETE CASCADE,
    url          TEXT    NOT NULL,
    parent_url   TEXT,
    title        TEXT,
    depth        INTEGER NOT NULL,
    http_status  INTEGER NOT NULL,
    size_bytes   INTEGER NOT NULL DEFAULT 0,
    load_time_ms INTEGER NOT NULL DEFAULT 0,
    match_count  INTEGER NOT NULL DEFAULT 0,
    clean_text   TEXT,
    source       TEXT    NOT NULL DEFAULT 'local',
    loaded_at    TEXT    NOT NULL,
    UNIQUE (task_id, url)
);

CREATE TABLE IF NOT EXISTS search_hit (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    page_id  INTEGER NOT NULL REFERENCES page(id) ON DELETE CASCADE,
    fragment TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS page_metadata (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    page_id INTEGER NOT NULL REFERENCES page(id) ON DELETE CASCADE,
    name    TEXT    NOT NULL,
    value   TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS crawl_snapshot (
    task_id    INTEGER PRIMARY KEY REFERENCES crawl_task(id) ON DELETE CASCADE,
    data       TEXT    NOT NULL,
    created_at TEXT    NOT NULL
);
"""


class Database:
    """Одне з'єднання з файлом бази даних на всю програму."""

    def __init__(self, path="crawler.db"):
        # check_same_thread=False, бо в БД пишуть і вікно, і потік сканера, і потік P2P;
        # щоб вони не заважали один одному, кожен запис робиться під замком lock
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)
        self.conn.commit()
        self.lock = threading.RLock()

    def close(self):
        self.conn.close()
