"""Вузол P2P-мережі: приймає підключення і сам підключається до інших копій програми.

Центрального сервера немає: кожен вузол одночасно і «сервер» (слухає порт),
і «клієнт» (підключається до інших). Повідомлення — це один рядок JSON,
який закінчується символом нового рядка. Типи повідомлень:
  HELLO   — знайомство: ім'я вузла і його порт;
  VISITED — сторінку оброблено: адреса, глибина, знайдені на ній посилання;
  RESULT  — результат обробки сторінки: заголовок, код, кількість збігів, фрагменти;
  BYE     — вузол завершує роботу.
"""
import json
import socket
import threading


class PeerConnection:
    """Одне TCP-з'єднання з іншим вузлом. Читає повідомлення в окремому потоці."""

    def __init__(self, node, sock, address):
        self.node = node
        self.sock = sock
        self.address = "%s:%d" % address
        self.name = self.address            # справжнє ім'я прийде в HELLO
        self.send_lock = threading.Lock()
        threading.Thread(target=self._read_loop, daemon=True).start()

    def send(self, message):
        data = (json.dumps(message, ensure_ascii=False) + "\n").encode("utf-8")
        try:
            with self.send_lock:
                self.sock.sendall(data)
        except OSError:
            self.node.remove(self)

    def _read_loop(self):
        reader = self.sock.makefile("r", encoding="utf-8")
        try:
            for line in reader:
                try:
                    message = json.loads(line)
                except ValueError:
                    continue                 # некоректний рядок просто пропускаємо
                if not isinstance(message, dict):
                    continue
                if message.get("type") == "HELLO":
                    self.name = str(message.get("name", self.address))
                    self.node.log("Підключено вузол %s (%s)" % (self.name, self.address))
                elif message.get("type") == "BYE":
                    break
                else:
                    self.node.on_message(self, message)
        except OSError:
            pass
        self.node.remove(self)

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass


class PeerNode:
    def __init__(self, name, on_message, on_log=None):
        self.name = name
        self.port = None
        self.on_message = on_message          # функція (peer, message)
        self.log = on_log or (lambda text: None)
        self.peers = []
        self.lock = threading.Lock()
        self.server = None

    # ---------- роль «сервера» ----------
    def start_listening(self, port):
        self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server.bind(("0.0.0.0", port))
        self.server.listen()
        self.port = port
        threading.Thread(target=self._accept_loop, daemon=True).start()
        self.log("Очікую підключень на порту %d" % port)

    def _accept_loop(self):
        while self.server:
            try:
                sock, address = self.server.accept()
            except OSError:
                break                         # сервер закрили
            peer = self._add(sock, address)
            peer.send(self._hello())

    def stop_listening(self):
        if self.server:
            self.server.close()
            self.server = None
            self.log("Приймання підключень вимкнено")

    # ---------- роль «клієнта» ----------
    def connect(self, host, port):
        sock = socket.create_connection((host, port), timeout=5)
        sock.settimeout(None)
        peer = self._add(sock, (host, port))
        peer.send(self._hello())
        return peer

    # ---------- спільне ----------
    def send_to_all(self, message):
        for peer in list(self.peers):
            peer.send(message)

    def remove(self, peer):
        with self.lock:
            if peer not in self.peers:
                return
            self.peers.remove(peer)
        peer.close()
        self.log("Вузол %s відключився" % peer.name)

    def close(self):
        self.send_to_all({"type": "BYE"})
        self.stop_listening()
        for peer in list(self.peers):
            peer.close()

    def _add(self, sock, address):
        peer = PeerConnection(self, sock, address)
        with self.lock:
            self.peers.append(peer)
        return peer

    def _hello(self):
        return {"type": "HELLO", "name": self.name, "port": self.port}
