"""Вікно «Мережа (P2P)»: приймання підключень, підключення до інших вузлів, журнал."""
import tkinter as tk
from tkinter import messagebox, ttk
from ui.look import TEXT_OPTIONS, light_window


class P2PWindow(tk.Toplevel):
    def __init__(self, parent, node, log_lines):
        super().__init__(parent)
        light_window(self)
        self.title("Мережа (P2P)")
        self.geometry("560x430")
        self.node = node
        self.log_lines = log_lines

        frame = ttk.Frame(self, padding=10)
        frame.pack(fill="both", expand=True)

        ttk.Label(frame, text="Ім'я цього вузла: %s" % node.name).grid(row=0, column=0, columnspan=4, sticky="w")

        ttk.Label(frame, text="Мій порт:").grid(row=1, column=0, sticky="w", pady=6)
        self.my_port = tk.StringVar(value=str(node.port or 9000))
        ttk.Entry(frame, textvariable=self.my_port, width=8).grid(row=1, column=1, sticky="w")
        self.listen_btn = ttk.Button(frame, command=self.toggle_listening)
        self.listen_btn.grid(row=1, column=2, columnspan=2, sticky="w", padx=5)

        ttk.Label(frame, text="Підключитися до:").grid(row=2, column=0, sticky="w", pady=6)
        self.host = tk.StringVar(value="127.0.0.1")
        self.port = tk.StringVar(value="9001")
        ttk.Entry(frame, textvariable=self.host, width=16).grid(row=2, column=1, sticky="w")
        ttk.Entry(frame, textvariable=self.port, width=7).grid(row=2, column=2, sticky="w", padx=5)
        ttk.Button(frame, text="Підключитися", command=self.connect).grid(row=2, column=3, sticky="w")

        ttk.Label(frame, text="Підключені вузли:").grid(row=3, column=0, columnspan=4, sticky="w", pady=(10, 2))
        self.peers_list = tk.Listbox(frame, height=4, **TEXT_OPTIONS)
        self.peers_list.grid(row=4, column=0, columnspan=4, sticky="nsew")

        ttk.Label(frame, text="Журнал:").grid(row=5, column=0, columnspan=4, sticky="w", pady=(10, 2))
        self.log_text = tk.Text(frame, height=9, **TEXT_OPTIONS)
        self.log_text.grid(row=6, column=0, columnspan=4, sticky="nsew")
        frame.columnconfigure(3, weight=1)
        frame.rowconfigure(6, weight=1)

        self._refresh()

    def toggle_listening(self):
        if self.node.server:
            self.node.stop_listening()
        else:
            try:
                self.node.start_listening(int(self.my_port.get()))
            except (ValueError, OSError) as e:
                messagebox.showerror("Мережа (P2P)", "Не вдалося відкрити порт: %s" % e, parent=self)

    def connect(self):
        try:
            self.node.connect(self.host.get().strip(), int(self.port.get()))
        except (ValueError, OSError) as e:
            messagebox.showerror("Мережа (P2P)", "Не вдалося підключитися: %s" % e, parent=self)

    def _refresh(self):
        """Раз на пів секунди оновлюємо кнопку, список вузлів і журнал."""
        if not self.winfo_exists():
            return
        self.listen_btn.config(text="Вимкнути приймання" if self.node.server else "Приймати підключення")
        names = ["%s  (%s)" % (p.name, p.address) for p in self.node.peers]
        if list(self.peers_list.get(0, "end")) != names:
            self.peers_list.delete(0, "end")
            for n in names:
                self.peers_list.insert("end", n)
        shown = int(self.log_text.index("end-1c").split(".")[0]) - 1
        for line in self.log_lines[shown:]:
            self.log_text.insert("end", line + "\n")
        self.after(500, self._refresh)
