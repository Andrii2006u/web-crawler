"""Експорт результатів завдання у теку з HTML-файлами (ФВ-7)."""
import os

from core.site_tree import build_site_tree
from export.html_reports import IndexReport, PageReport, StatsReport


def export_task(task, page_repo, folder):
    """Створює folder/index.html, folder/stats.html і файли сторінок у теках за структурою сайту.

    Повертає шлях до index.html.
    """
    pages = page_repo.get_by_task(task.id)
    tree = build_site_tree(pages)              # Composite: дерево розділів сайту
    file_of_page = {}
    for rel_path, page in tree.files():
        depth = rel_path.count("/")
        report = PageReport(task, page, page_repo.get_hits(page.id),
                            page_repo.get_metadata(page.id), root_prefix="../" * depth)
        report.save(os.path.join(folder, rel_path))
        file_of_page[page.id] = rel_path

    StatsReport(task, page_repo.site_statistics()).save(os.path.join(folder, "stats.html"))
    index_path = os.path.join(folder, "index.html")
    IndexReport(task, tree, file_of_page).save(index_path)
    return index_path
