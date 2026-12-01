"""Спільне оформлення вікон: світла тема на будь-якій ОС."""
import sys


def light_window(window):
    """На macOS з темною темою робимо заголовок вікна світлим (на Windows нічого не робить)."""
    if sys.platform == "darwin":
        try:
            window.update_idletasks()
            window.tk.call("::tk::unsupported::MacWindowStyle", "appearance", window, "aqua")
        except Exception:
            pass


# однакові параметри для текстових полів і списків: білий фон, тонка рамка
TEXT_OPTIONS = dict(bg="white", fg="black", relief="solid", bd=1, highlightthickness=0)


def bigger_fonts(root, step=2):
    """Трохи більший шрифт у всій програмі — так легше читати."""
    from tkinter import font
    for name in ("TkDefaultFont", "TkTextFont", "TkHeadingFont", "TkMenuFont", "TkFixedFont"):
        f = font.nametofont(name, root=root)
        f.configure(size=f.cget("size") + step if f.cget("size") > 0 else f.cget("size") - step)
