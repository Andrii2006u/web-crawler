"""Репозиторії: усі SQL-запити зібрані тут, щоб решта програми не знала про SQL."""
from core.models import CrawlTask, Page, now_text
from core.snapshot import CrawlSnapshot


class TaskRepository:
    def __init__(self, db):
        self.db = db

    def add(self, task):
        with self.db.lock:
            cur = self.db.conn.execute(
                "INSERT INTO crawl_task (start_url, search_term, max_depth, max_pages,"
                " same_domain_only, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (task.start_url, task.search_term, task.max_depth, task.max_pages,
                 int(task.same_domain_only), task.status, task.created_at))
            self.db.conn.commit()
        task.id = cur.lastrowid
        return task

    def set_status(self, task_id, status):
        with self.db.lock:
            self.db.conn.execute("UPDATE crawl_task SET status = ? WHERE id = ?", (status, task_id))
            self.db.conn.commit()

    def get_all(self):
        rows = self.db.conn.execute("SELECT * FROM crawl_task ORDER BY id DESC").fetchall()
        return [self._to_task(r) for r in rows]

    def get(self, task_id):
        row = self.db.conn.execute("SELECT * FROM crawl_task WHERE id = ?", (task_id,)).fetchone()
        return self._to_task(row) if row else None

    def delete(self, task_id):
        with self.db.lock:
            self.db.conn.execute("DELETE FROM crawl_task WHERE id = ?", (task_id,))
            self.db.conn.commit()

    @staticmethod
    def _to_task(r):
        return CrawlTask(start_url=r["start_url"], search_term=r["search_term"],
                         max_depth=r["max_depth"], max_pages=r["max_pages"],
                         same_domain_only=bool(r["same_domain_only"]), status=r["status"],
                         created_at=r["created_at"], id=r["id"])


class PageRepository:
    def __init__(self, db):
        self.db = db

    def add(self, page, hits, metadata):
        """Зберігає сторінку разом зі знайденими фрагментами та метаданими (одна транзакція)."""
        with self.db.lock:
            cur = self.db.conn.execute(
                "INSERT OR IGNORE INTO page (task_id, url, parent_url, title, depth, http_status,"
                " size_bytes, load_time_ms, match_count, clean_text, source, loaded_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (page.task_id, page.url, page.parent_url, page.title, page.depth,
                 page.http_status, page.size_bytes, page.load_time_ms, page.match_count,
                 page.clean_text, page.source, page.loaded_at))
            if cur.rowcount == 0:          # така сторінка вже є (наприклад, після перезапуску)
                self.db.conn.commit()
                return None
            page.id = cur.lastrowid
            for fragment in hits:
                self.db.conn.execute("INSERT INTO search_hit (page_id, fragment) VALUES (?, ?)",
                                     (page.id, fragment))
            for name, value in metadata.items():
                self.db.conn.execute(
                    "INSERT INTO page_metadata (page_id, name, value) VALUES (?, ?, ?)",
                    (page.id, name, value))
            self.db.conn.commit()
        return page

    def get_by_task(self, task_id):
        rows = self.db.conn.execute("SELECT * FROM page WHERE task_id = ? ORDER BY id",
                                    (task_id,)).fetchall()
        return [self._to_page(r) for r in rows]

    def get(self, page_id):
        row = self.db.conn.execute("SELECT * FROM page WHERE id = ?", (page_id,)).fetchone()
        return self._to_page(row) if row else None

    def get_hits(self, page_id):
        rows = self.db.conn.execute("SELECT fragment FROM search_hit WHERE page_id = ?",
                                    (page_id,)).fetchall()
        return [r["fragment"] for r in rows]

    def get_metadata(self, page_id):
        rows = self.db.conn.execute("SELECT name, value FROM page_metadata WHERE page_id = ?",
                                    (page_id,)).fetchall()
        return {r["name"]: r["value"] for r in rows}

    def site_statistics(self):
        """Статистика відвіданих сайтів: сторінок, помилок, збігів, середній час (ФВ-8)."""
        sql = """
            SELECT substr(url, 1, instr(substr(url, 9) || '/', '/') + 8) AS site,
                   COUNT(*) AS pages,
                   SUM(CASE WHEN http_status >= 400 OR http_status = 0 THEN 1 ELSE 0 END) AS errors,
                   SUM(match_count) AS matches,
                   CAST(AVG(load_time_ms) AS INTEGER) AS avg_ms,
                   MAX(loaded_at) AS last_visit
            FROM page GROUP BY site ORDER BY pages DESC"""
        return [dict(r) for r in self.db.conn.execute(sql).fetchall()]

    @staticmethod
    def _to_page(r):
        return Page(task_id=r["task_id"], url=r["url"], depth=r["depth"],
                    http_status=r["http_status"], title=r["title"] or "",
                    size_bytes=r["size_bytes"], load_time_ms=r["load_time_ms"],
                    match_count=r["match_count"], parent_url=r["parent_url"],
                    clean_text=r["clean_text"] or "", source=r["source"],
                    loaded_at=r["loaded_at"], id=r["id"])


class SnapshotRepository:
    """Caretaker для шаблону Memento: зберігає знімок як текст, не заглядаючи всередину."""

    def __init__(self, db):
        self.db = db

    def save(self, task_id, snapshot):
        with self.db.lock:
            self.db.conn.execute(
                "INSERT OR REPLACE INTO crawl_snapshot (task_id, data, created_at) VALUES (?, ?, ?)",
                (task_id, snapshot.to_text(), now_text()))
            self.db.conn.commit()

    def load(self, task_id):
        row = self.db.conn.execute("SELECT data FROM crawl_snapshot WHERE task_id = ?",
                                   (task_id,)).fetchone()
        return CrawlSnapshot.from_text(row["data"]) if row else None

    def delete(self, task_id):
        with self.db.lock:
            self.db.conn.execute("DELETE FROM crawl_snapshot WHERE task_id = ?", (task_id,))
            self.db.conn.commit()
