"""Вікно статистики відвіданих сайтів."""
import tkinter as tk
from tkinter import ttk
from ui.look import light_window


class StatsWindow(tk.Toplevel):
    def __init__(self, parent, rows):
        super().__init__(parent)
        light_window(self)
        self.title("Статистика відвіданих сайтів")
        self.geometry("760x300")
        cols = (("site", "Сайт", 260), ("pages", "Сторінок", 80), ("errors", "Помилок", 80),
                ("matches", "Збігів", 70), ("avg_ms", "Сер. час, мс", 90), ("last_visit", "Останній візит", 150))
        view = ttk.Treeview(self, columns=[c[0] for c in cols], show="headings")
        for col, text, width in cols:
            view.heading(col, text=text)
            view.column(col, width=width)
        for r in rows:
            view.insert("", "end", values=[r[c[0]] for c in cols])
        view.pack(fill="both", expand=True, padx=8, pady=8)
