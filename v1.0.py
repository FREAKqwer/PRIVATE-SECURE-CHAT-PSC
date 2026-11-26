from pathlib import Path
import threading
import websocket
import requests
import base64
import json
import sys
import os

from PySide6.QtCore import Qt, Signal, QObject
from PySide6.QtGui import QFont, QColor
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QTextEdit, QListWidget, QFileDialog,
    QMessageBox, QCheckBox, QFrame
)

CONFIG_FILE = Path(__file__).with_name("config.json")
DEFAULT_CONFIG = {"server_url": "http://127.0.0.1:8000"}

GREEN = "#35ff8a"
DIM_GREEN = "#83b99a"
BG = "#050907"
PANEL = "#0a120e"
BORDER = "#183b29"

def load_config():
    if not CONFIG_FILE.exists():
        CONFIG_FILE.write_text(json.dumps(DEFAULT_CONFIG, indent=2), encoding="utf-8")
    try:
        return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    except Exception:
        return DEFAULT_CONFIG.copy()

def ws_url(server_url, token):
    url = server_url.rstrip("/")
    if url.startswith("https://"):
        url = "wss://" + url[8:]
    elif url.startswith("http://"):
        url = "ws://" + url[7:]
    return f"{url}/ws?token={token}"

class SocketSignals(QObject):
    received = Signal(dict)
    status = Signal(str)

class SocketThread(threading.Thread):
    def __init__(self, url):
        super().__init__(daemon=True)
        self.url = url
        self.signals = SocketSignals()
        self.app = None
        self.ready = threading.Event()

    def run(self):
        def on_open(ws):
            self.ready.set()
            self.signals.status.emit("SECURE CHANNEL ESTABLISHED")

        def on_message(ws, message):
            try:
                self.signals.received.emit(json.loads(message))
            except Exception:
                pass

        def on_error(ws, error):
            self.signals.status.emit(f"CONNECTION ERROR: {error}")

        def on_close(ws, code, reason):
            self.ready.clear()
            self.signals.status.emit(
                f"CONNECTION CLOSED | Code: {code} | Reason: {reason}"
    )

        self.app = websocket.WebSocketApp(
            self.url, on_open=on_open, on_message=on_message,
            on_error=on_error, on_close=on_close
        )
        self.app.run_forever(ping_interval=25, ping_timeout=10)

    def send(self, payload):
        if self.app and self.ready.is_set():
            try:
                self.app.send(json.dumps(payload))
                return True
            except Exception:
                return False
        return False

    def close(self):
        if self.app:
            self.app.close()

class TerminalWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.cfg = load_config()
        self.username = ""
        self.setWindowTitle("UNKNOWN // ACCESS TERMINAL")
        self.resize(720, 520)
        self.setStyleSheet(f"""
            QMainWindow, QWidget {{ background:{BG}; color:{GREEN}; }}
            QLabel {{ color:{GREEN}; }}
            QLineEdit {{ background:#020503; color:#d8ffe5; border:1px solid {BORDER}; padding:11px; selection-background-color:#17683c; }}
            QPushButton {{ background:#0b1b12; color:{GREEN}; border:1px solid #23643e; padding:10px 16px; }}
            QPushButton:hover {{ background:#123321; }}
            QCheckBox {{ color:{DIM_GREEN}; spacing:8px; }}
        """)
        root = QWidget()
        layout = QVBoxLayout(root)
        title = QLabel("U N K N O W N   //   TERMINAL")
        title.setFont(QFont("Consolas", 17, QFont.Bold))
        subtitle = QLabel("PRIVATE COMMUNICATION NETWORK  •  AUTHORIZED ACCESS ONLY")
        subtitle.setStyleSheet(f"color:{DIM_GREEN};")
        self.output = QTextEdit()
        self.output.setReadOnly(True)
        self.output.setFont(QFont("Consolas", 11))
        self.output.setStyleSheet(f"background:#020503; color:{GREEN}; border:1px solid {BORDER}; padding:12px;")
        self.input = QLineEdit()
        self.input.setPlaceholderText("Enter username...")
        self.input.returnPressed.connect(self.submit_username)
        self.action_row = QHBoxLayout()
        self.create_btn = QPushButton(" [ CREATE ROOM ] ")
        self.join_btn = QPushButton(" [ JOIN ROOM ] ")
        self.create_btn.clicked.connect(self.create_room)
        self.join_btn.clicked.connect(self.join_room)
        self.action_row.addWidget(self.create_btn)
        self.action_row.addWidget(self.join_btn)
        self.create_btn.hide()
        self.join_btn.hide()
        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addWidget(self.output, 1)
        layout.addWidget(self.input)
        layout.addLayout(self.action_row)
        self.setCentralWidget(root)
        self.log("UNKNOWN NETWORK BOOT SEQUENCE")
        self.log("Initializing terminal interface...")
        self.log("Enter a username to continue.")
        self.input.setFocus()

    def log(self, text):
        self.output.append(text)

    def submit_username(self):
        name = self.input.text().strip()
        if not name:
            return
        if len(name) > 24:
            self.log("[!] Username must be 24 characters or fewer.")
            return
        self.username = name
        self.input.clear()
        self.input.hide()
        self.log(f"> IDENTITY SET: {name}")
        self.log("> Select an operation.")
        self.create_btn.show()
        self.join_btn.show()

    def create_room(self):
        password, ok = self.ask_password("Create room", "Set a room password (minimum 6 characters):")
        if not ok:
            return
        if len(password) < 6:
            self.log("[!] Password must contain at least 6 characters.")
            return
        save = QMessageBox.question(
            self, "MESSAGE HISTORY",
            "Save message history for this room?\n\nYes = saved for future visits\nNo = room and messages disappear when everyone leaves",
            QMessageBox.Yes | QMessageBox.No
        ) == QMessageBox.Yes
        try:
            response = requests.post(
                self.cfg["server_url"].rstrip("/") + "/rooms",
                json={"username": self.username, "password": password, "save_history": save},
                timeout=12
            )
            if response.status_code != 200:
                raise RuntimeError(response.json().get("detail", "Could not create room."))
            room_id = response.json()["room_id"]
            self.log(f"> ROOM CREATED: {room_id}")
            self.connect_room(room_id, password)
        except Exception as exc:
            self.show_error(str(exc))

    def join_room(self):
        room_id, ok = self.ask_text("Join room", "Enter Room ID:")
        if not ok or not room_id.strip():
            return
        password, ok = self.ask_password("Join room", "Enter Room Password:")
        if not ok:
            return
        self.connect_room(room_id.strip().upper(), password)

    def ask_text(self, title, prompt):
        from PySide6.QtWidgets import QInputDialog
        return QInputDialog.getText(self, title, prompt)

    def ask_password(self, title, prompt):
        from PySide6.QtWidgets import QInputDialog, QLineEdit as QLE
        return QInputDialog.getText(self, title, prompt, QLE.Password)

    def connect_room(self, room_id, password):
        try:
            response = requests.post(
                self.cfg["server_url"].rstrip("/") + "/auth",
                json={"room_id": room_id, "username": self.username, "password": password},
                timeout=12
            )
            if response.status_code != 200:
                raise RuntimeError(response.json().get("detail", "Authentication failed."))
            data = response.json()
            self.room_window = RoomWindow(
                self.cfg["server_url"], data["token"], room_id,
                self.username, data["owner"], data["save_history"]
            )
            self.room_window.show()
            self.close()
        except Exception as exc:
            self.show_error(str(exc))

    def show_error(self, message):
        QMessageBox.warning(self, "UNKNOWN // ERROR", message)

class RoomWindow(QMainWindow):
    def __init__(self, server_url, token, room_id, username, is_owner, save_history):
        super().__init__()
        self.room_id = room_id
        self.username = username
        self.is_owner = is_owner
        self.save_history = save_history
        self.setWindowTitle(f"UNKNOWN // ROOM {room_id}")
        self.resize(1050, 680)
        self.setStyleSheet(f"""
            QMainWindow, QWidget {{ background:{BG}; color:{GREEN}; }}
            QLabel {{ color:{GREEN}; }}
            QPushButton {{ background:#0b1b12; color:{GREEN}; border:1px solid #23643e; padding:9px 13px; }}
            QPushButton:hover {{ background:#123321; }}
            QLineEdit {{ background:#020503; color:#d8ffe5; border:1px solid {BORDER}; padding:10px; }}
            QListWidget {{ background:#020503; color:{DIM_GREEN}; border:1px solid {BORDER}; padding:7px; }}
            QTextEdit {{ background:#020503; color:#d8ffe5; border:1px solid {BORDER}; padding:10px; }}
        """)
        root = QWidget()
        main = QVBoxLayout(root)
        header = QHBoxLayout()
        brand = QLabel("UNKNOWN  //  SECURE CHANNEL")
        brand.setFont(QFont("Consolas", 16, QFont.Bold))
        room_label = QLabel(f"ROOM: {room_id}   •   {'OWNER' if is_owner else 'MEMBER'}")
        room_label.setStyleSheet(f"color:{DIM_GREEN};")
        header.addWidget(brand)
        header.addStretch()
        header.addWidget(room_label)
        body = QHBoxLayout()
        self.chat = QTextEdit()
        self.chat.setReadOnly(True)
        self.chat.setFont(QFont("Consolas", 10))
        self.users = QListWidget()
        self.users.setFixedWidth(210)
        side = QVBoxLayout()
        side.addWidget(QLabel("CONNECTED IDENTITIES"))
        side.addWidget(self.users, 1)
        self.status = QLabel("CONNECTING...")
        self.status.setStyleSheet(f"color:{DIM_GREEN};")
        side.addWidget(self.status)
        body.addWidget(self.chat, 1)
        body.addLayout(side)
        compose = QHBoxLayout()
        self.message = QLineEdit()
        self.message.setPlaceholderText("Transmit message... (Enter to send)")
        self.message.returnPressed.connect(self.send_message)
        send_btn = QPushButton("TRANSMIT")
        send_btn.clicked.connect(self.send_message)
        file_btn = QPushButton("SEND FILE")
        file_btn.clicked.connect(self.send_file)
        compose.addWidget(self.message, 1)
        compose.addWidget(file_btn)
        compose.addWidget(send_btn)
        main.addLayout(header)
        main.addLayout(body, 1)
        main.addLayout(compose)
        self.setCentralWidget(root)

        self.socket = SocketThread(ws_url(server_url, token))
        self.socket.signals.received.connect(self.handle_event)
        self.socket.signals.status.connect(self.status.setText)
        self.socket.start()

    def append_line(self, text, color=GREEN):
        safe = (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
        self.chat.append(f'<span style="color:{color};">{safe}</span>')

    def send_message(self):
        text = self.message.text().strip()
        if not text:
            return
        if self.socket.send({"type": "chat", "content": text}):
            self.message.clear()
        else:
            self.status.setText("WAITING FOR SECURE CONNECTION — MESSAGE NOT SENT")

    def send_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select file to transmit")
        if not path:
            return
        size = os.path.getsize(path)
        if size > 8 * 1024 * 1024:
            QMessageBox.warning(self, "FILE TOO LARGE", "Maximum file size is 8 MB.")
            return
        try:
            with open(path, "rb") as file:
                encoded = base64.b64encode(file.read()).decode("ascii")
            ok = self.socket.send({
                "type": "file",
                "filename": os.path.basename(path),
                "data": encoded
            })
            if not ok:
                QMessageBox.warning(self, "TRANSMISSION FAILED", "The connection is not ready.")
        except Exception as exc:
            QMessageBox.warning(self, "FILE ERROR", str(exc))

    def handle_event(self, data):
        kind = data.get("type")
        if kind in ("chat", "history"):
            username = data.get("username", "UNKNOWN")
            content = data.get("content", "")
            self.append_line(f"[{username}] {content}", GREEN if username == self.username else "#b8e6c8")
        elif kind == "system":
            self.append_line(f"[*] {data.get('content', '')}", "#76a98a")
        elif kind == "users":
            self.users.clear()
            for name in data.get("users", []):
                self.users.addItem("●  " + name)
        elif kind == "file":
            self.append_line(
                f"[FILE] {data.get('username')} transmitted {data.get('filename')} ({data.get('size')} bytes)",
                "#75d7ff"
            )
            if data.get("username") != self.username:
                answer = QMessageBox.question(
                    self, "INCOMING FILE",
                    f"{data.get('username')} sent:\n{data.get('filename')}\n\nSave this file?",
                    QMessageBox.Yes | QMessageBox.No
                )
                if answer == QMessageBox.Yes:
                    path, _ = QFileDialog.getSaveFileName(self, "Save incoming file", data.get("filename", "received_file"))
                    if path:
                        try:
                            raw = base64.b64decode(data["data"])
                            with open(path, "wb") as file:
                                file.write(raw)
                            self.append_line(f"[SYSTEM] File saved: {path}", "#76a98a")
                        except Exception as exc:
                            QMessageBox.warning(self, "SAVE FAILED", str(exc))

    def closeEvent(self, event):
        self.socket.close()
        event.accept()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setFont(QFont("Consolas", 10))
    window = TerminalWindow()
    window.show()
    sys.exit(app.exec())
