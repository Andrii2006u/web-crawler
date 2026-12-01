"""Точка входу: створює всі об'єкти і відкриває головне вікно."""
import os
import sys

from net.http_loader import HttpLoader
from net.loader_proxy import LoaderProxy
from storage.database import Database
from storage.repositories import PageRepository, SnapshotRepository, TaskRepository
from ui.main_window import MainWindow


def app_dir():
    """Тека, де лежить програма (для зібраного файлу — тека з .exe / .app)."""
    if getattr(sys, "frozen", False):
        path = os.path.dirname(sys.executable)
        if ".app/Contents/MacOS" in path:                 # macOS: виходимо з пакета .app
            path = path.split(".app/Contents/MacOS")[0]
            path = os.path.dirname(path)
        return path
    return os.path.dirname(os.path.abspath(__file__))


def main():
    base = app_dir()
    os.makedirs(os.path.join(base, "data"), exist_ok=True)
    os.makedirs(os.path.join(base, "results"), exist_ok=True)
    db = Database(os.path.join(base, "data", "crawler.db"))
    loader = LoaderProxy(HttpLoader(), delay=0.5)       # Proxy перед справжнім завантажувачем
    window = MainWindow(TaskRepository(db), PageRepository(db), SnapshotRepository(db),
                        loader, results_dir=os.path.join(base, "results"))
    window.mainloop()
    db.close()


if __name__ == "__main__":
    main()
