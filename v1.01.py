
from pathlib import Path
import threading
import websocket
import requests
import base64
import json
import sys
import os

from PySide6.QtCore import Qt, Signal, QObject, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QTextEdit, QListWidget,
    QFileDialog, QMessageBox
)

if getattr(sys, "frozen", False):
    CONFIG_FILE = Path(sys.executable).resolve().with_name("config.json")
else:
    CONFIG_FILE = Path(__file__).resolve().with_name("config.json")

DEFAULT_CONFIG = {
    "server_url": "http://127.0.0.1:8000"
}

GREEN = "#35ff8a"
DIM_GREEN = "#83b99a"
BG = "#050907"
PANEL = "#0a120e"
BORDER = "#183b29"


def load_config():
    if not CONFIG_FILE.exists():
        CONFIG_FILE.write_text(
            json.dumps(DEFAULT_CONFIG, indent=2),
            encoding="utf-8"
        )

    try:
        config = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))

        if not isinstance(config, dict):
            raise ValueError("Invalid config format.")

        server_url = str(config.get("server_url", "")).strip()

        if not server_url.startswith(("http://", "https://")):
            raise ValueError("Invalid server_url in config.json.")

        return {"server_url": server_url.rstrip("/")}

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
            self.signals.status.emit(
                "SECURE CHANNEL ESTABLISHED"
            )

        def on_message(ws, message):
            try:
                self.signals.received.emit(
                    json.loads(message)
                )
            except Exception:
                pass

        def on_error(ws, error):
            self.signals.status.emit(
                f"CONNECTION ERROR: {error}"
            )

        def on_close(ws, code, reason):
            self.ready.clear()
            self.signals.status.emit(
                f"CONNECTION CLOSED | Code: {code} | Reason: {reason}"
            )

        self.app = websocket.WebSocketApp(
            self.url,
            on_open=on_open,
            on_message=on_message,
            on_error=on_error,
            on_close=on_close
        )

        self.app.run_forever(
            ping_interval=25,
            ping_timeout=10
        )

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
        self.room_window = None

        self.setWindowTitle(
            "UNKNOWN // ACCESS TERMINAL"
        )

        self.resize(720, 520)

        self.setStyleSheet(f"""
            QMainWindow, QWidget {{
                background:{BG};
                color:{GREEN};
            }}

            QLabel {{
                color:{GREEN};
            }}

            QLineEdit {{
                background:#020503;
                color:#d8ffe5;
                border:1px solid {BORDER};
                padding:11px;
                selection-background-color:#17683c;
            }}

            QPushButton {{
                background:#0b1b12;
                color:{GREEN};
                border:1px solid #23643e;
                padding:10px 16px;
            }}

            QPushButton:hover {{
                background:#123321;
            }}
        """)

        root = QWidget()
        layout = QVBoxLayout(root)

        title = QLabel(
            "U N K N O W N   //   TERMINAL"
        )

        title.setFont(
            QFont("Consolas", 17, QFont.Bold)
        )

        subtitle = QLabel(
            "PRIVATE COMMUNICATION NETWORK  •  AUTHORIZED ACCESS ONLY"
        )

        subtitle.setStyleSheet(
            f"color:{DIM_GREEN};"
        )

        self.output = QTextEdit()
        self.output.setReadOnly(True)
        self.output.setFont(QFont("Consolas", 11))

        self.output.setStyleSheet(
            f"background:#020503; color:{GREEN}; "
            f"border:1px solid {BORDER}; padding:12px;"
        )

        self.input = QLineEdit()
        self.input.setPlaceholderText(
            "Enter username..."
        )

        self.input.returnPressed.connect(
            self.submit_username
        )

        self.action_row = QHBoxLayout()

        self.create_btn = QPushButton(
            "[ CREATE ROOM ]"
        )

        self.join_btn = QPushButton(
            "[ JOIN ROOM ]"
        )

        self.create_btn.clicked.connect(
            self.create_room
        )

        self.join_btn.clicked.connect(
            self.join_room
        )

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
            self.log(
                "[!] Username must be 24 characters or fewer."
            )
            return

        self.username = name

        self.input.clear()
        self.input.hide()

        self.log(f"> IDENTITY SET: {name}")
        self.log("> Select an operation.")

        self.create_btn.show()
        self.join_btn.show()

    def create_room(self):

        password, ok = self.ask_password(
            "Create room",
            "Set a room password (minimum 6 characters):"
        )

        if not ok:
            return

        if len(password) < 6:
            self.log(
                "[!] Password must contain at least 6 characters."
            )
            return

        save = QMessageBox.question(
            self,
            "MESSAGE HISTORY",
            "Save message history for this room?\n\n"
            "Yes = saved for future visits\n"
            "No = room and messages disappear when everyone leaves",
            QMessageBox.Yes | QMessageBox.No
        ) == QMessageBox.Yes

        try:
            response = requests.post(
                self.cfg["server_url"] + "/rooms",
                json={
                    "username": self.username,
                    "password": password,
                    "save_history": save
                },
                timeout=12
            )

            if response.status_code != 200:
                raise RuntimeError(
                    response.json().get(
                        "detail",
                        "Could not create room."
                    )
                )

            room_id = response.json()["room_id"]

            self.log(
                f"> ROOM CREATED: {room_id}"
            )

            self.connect_room(room_id, password)

        except Exception as exc:
            self.show_error(str(exc))

    def join_room(self):

        room_id, ok = self.ask_text(
            "Join room",
            "Enter Room ID:"
        )

        if not ok or not room_id.strip():
            return

        password, ok = self.ask_password(
            "Join room",
            "Enter Room Password:"
        )

        if not ok:
            return

        self.connect_room(
            room_id.strip().upper(),
            password
        )

    def ask_text(self, title, prompt):
        from PySide6.QtWidgets import QInputDialog

        return QInputDialog.getText(
            self,
            title,
            prompt
        )

    def ask_password(self, title, prompt):
        from PySide6.QtWidgets import QInputDialog
        from PySide6.QtWidgets import QLineEdit as QLE

        return QInputDialog.getText(
            self,
            title,
            prompt,
            QLE.Password
        )

    def connect_room(self, room_id, password):

        try:
            response = requests.post(
                self.cfg["server_url"] + "/auth",
                json={
                    "room_id": room_id,
                    "username": self.username,
                    "password": password
                },
                timeout=12
            )

            if response.status_code != 200:
                raise RuntimeError(
                    response.json().get(
                        "detail",
                        "Authentication failed."
                    )
                )

            data = response.json()

            self.room_window = RoomWindow(
                self.cfg["server_url"],
                data["token"],
                room_id,
                self.username,
                data["owner"],
                data["save_history"],
                on_leave=self.show
            )

            self.hide()
            self.room_window.show()

        except Exception as exc:
            self.show_error(str(exc))

    def show_error(self, message):
        QMessageBox.warning(
            self,
            "UNKNOWN // ERROR",
            message
        )


class RoomWindow(QMainWindow):

    def __init__(
        self,
        server_url,
        token,
        room_id,
        username,
        is_owner,
        save_history,
        on_leave=None
    ):

        super().__init__()

        self.room_id = room_id
        self.username = username
        self.is_owner = is_owner
        self.save_history = save_history
        self.on_leave = on_leave

        self.leaving = False
        self.leave_notified = False
        self.remote_typers = set()
        self.typing_dots = 0

        self.setWindowTitle(
            f"UNKNOWN // ROOM {room_id}"
        )

        self.resize(1050, 680)

        self.setStyleSheet(f"""
            QMainWindow, QWidget {{
                background:{BG};
                color:{GREEN};
            }}

            QLabel {{
                color:{GREEN};
            }}

            QPushButton {{
                background:#0b1b12;
                color:{GREEN};
                border:1px solid #23643e;
                padding:9px 13px;
            }}

            QPushButton:hover {{
                background:#123321;
            }}

            QLineEdit {{
                background:#020503;
                color:#d8ffe5;
                border:1px solid {BORDER};
                padding:10px;
            }}

            QListWidget {{
                background:#020503;
                color:{DIM_GREEN};
                border:1px solid {BORDER};
                padding:7px;
            }}

            QTextEdit {{
                background:#020503;
                color:#d8ffe5;
                border:1px solid {BORDER};
                padding:10px;
            }}
        """)

        root = QWidget()
        main = QVBoxLayout(root)

        header = QHBoxLayout()

        brand = QLabel(
            "UNKNOWN  //  SECURE CHANNEL"
        )

        brand.setFont(
            QFont("Consolas", 16, QFont.Bold)
        )

        room_label = QLabel(
            f"ROOM: {room_id}   •   "
            f"{'OWNER' if is_owner else 'MEMBER'}"
        )

        room_label.setStyleSheet(
            f"color:{DIM_GREEN};"
        )

        header.addWidget(brand)
        header.addStretch()
        header.addWidget(room_label)

        body = QHBoxLayout()

        self.chat = QTextEdit()
        self.chat.setReadOnly(True)
        self.chat.setFont(
            QFont("Consolas", 10)
        )

        self.users = QListWidget()
        self.users.setFixedWidth(210)

        side = QVBoxLayout()

        side.addWidget(
            QLabel("CONNECTED IDENTITIES")
        )

        side.addWidget(self.users, 1)

        self.status = QLabel("CONNECTING...")

        self.status.setStyleSheet(
            f"color:{DIM_GREEN};"
        )

        side.addWidget(self.status)

        body.addWidget(self.chat, 1)
        body.addLayout(side)

        self.typing_label = QLabel("")
        self.typing_label.setStyleSheet(
            f"color:{DIM_GREEN};"
        )
        self.typing_label.hide()

        self.typing_animation = QTimer(self)
        self.typing_animation.timeout.connect(
            self.animate_typing
        )
        self.typing_animation.start(400)

        self.typing_timeout = QTimer(self)
        self.typing_timeout.setSingleShot(True)
        self.typing_timeout.setInterval(1400)
        self.typing_timeout.timeout.connect(
            self.stop_typing
        )

        compose = QHBoxLayout()

        self.message = QLineEdit()

        self.message.setPlaceholderText(
            "Transmit message... (Enter to send)"
        )

        self.message.returnPressed.connect(
            self.send_message
        )

        self.message.textChanged.connect(
            self.on_message_changed
        )

        send_btn = QPushButton("TRANSMIT")
        send_btn.clicked.connect(
            self.send_message
        )

        file_btn = QPushButton("SEND FILE")
        file_btn.clicked.connect(
            self.send_file
        )

        leave_btn = QPushButton("LEAVE ROOM")

        leave_btn.setStyleSheet("""
            QPushButton {
                background: #301010;
                color: #ff7777;
                border: 1px solid #a33;
                padding: 9px 13px;
            }

            QPushButton:hover {
                background: #501818;
            }
        """)

        leave_btn.clicked.connect(
            self.leave_room
        )

        compose.addWidget(self.message, 1)
        compose.addWidget(file_btn)
        compose.addWidget(send_btn)
        compose.addWidget(leave_btn)

        main.addLayout(header)
        main.addLayout(body, 1)
        main.addWidget(self.typing_label)
        main.addLayout(compose)

        self.setCentralWidget(root)

        self.socket = SocketThread(
            ws_url(server_url, token)
        )

        self.socket.signals.received.connect(
            self.handle_event
        )

        self.socket.signals.status.connect(
            self.status.setText
        )

        self.socket.start()

    def append_line(self, text, color=GREEN):

        safe = (
            text.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )

        self.chat.append(
            f'<span style="color:{color};">{safe}</span>'
        )

    def on_message_changed(self, text):

        if self.leaving:
            return

        if text.strip():

            if not self.typing_timeout.isActive():
                self.socket.send({
                    "type": "typing",
                    "typing": True
                })

            self.typing_timeout.start()

        else:
            self.stop_typing()

    def stop_typing(self):

        self.typing_timeout.stop()

        if hasattr(self, "socket"):
            self.socket.send({
                "type": "typing",
                "typing": False
            })

    def animate_typing(self):

        if not self.remote_typers:
            self.typing_label.hide()
            return

        self.typing_dots = (
            self.typing_dots % 3
        ) + 1

        dots = "." * self.typing_dots

        names = ", ".join(
            sorted(self.remote_typers)
        )

        self.typing_label.setText(
            f"{names} is typing {dots}"
        )

        self.typing_label.show()

    def send_message(self):

        if self.leaving:
            return

        text = self.message.text().strip()

        if not text:
            return

        self.stop_typing()

        if self.socket.send({
            "type": "chat",
            "content": text
        }):
            self.message.clear()

        else:
            self.status.setText(
                "WAITING FOR SECURE CONNECTION — MESSAGE NOT SENT"
            )

    def send_file(self):

        if self.leaving:
            return

        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select file to transmit"
        )

        if not path:
            return

        size = os.path.getsize(path)

        if size > 8 * 1024 * 1024:
            QMessageBox.warning(
                self,
                "FILE TOO LARGE",
                "Maximum file size is 8 MB."
            )
            return

        try:

            with open(path, "rb") as file:
                encoded = base64.b64encode(
                    file.read()
                ).decode("ascii")

            ok = self.socket.send({
                "type": "file",
                "filename": os.path.basename(path),
                "data": encoded
            })

            if not ok:
                QMessageBox.warning(
                    self,
                    "TRANSMISSION FAILED",
                    "The connection is not ready."
                )

        except Exception as exc:
            QMessageBox.warning(
                self,
                "FILE ERROR",
                str(exc)
            )

    def leave_room(self):

        if self.leaving:
            return

        answer = QMessageBox.question(
            self,
            "UNKNOWN // LEAVE ROOM",
            "Are you sure you want to leave this room?",
            QMessageBox.Yes | QMessageBox.No
        )

        if answer != QMessageBox.Yes:
            return

        self.leaving = True
        self.message.setEnabled(False)

        self.stop_typing()

        if self.socket.ready.is_set():
            self.socket.send({
                "type": "leave"
            })

            self.leave_notified = True

        self.socket.close()
        self.close()

    def handle_event(self, data):

        kind = data.get("type")

        if kind in ("chat", "history"):

            username = data.get(
                "username",
                "UNKNOWN"
            )

            content = data.get("content", "")

            self.append_line(
                f"[{username}] {content}",
                GREEN if username == self.username
                else "#b8e6c8"
            )

        elif kind == "system":

            self.append_line(
                f"[*] {data.get('content', '')}",
                "#76a98a"
            )

        elif kind == "typing":

            name = data.get("username", "UNKNOWN")

            if name != self.username:

                if data.get("typing", False):
                    self.remote_typers.add(name)
                else:
                    self.remote_typers.discard(name)

                if not self.remote_typers:
                    self.typing_label.hide()

        elif kind in ("kick", "kicked"):

            reason = (
                data.get("reason")
                or data.get("content")
                or "You were kicked from this room."
            )

            self.append_line(
                f"[KICKED] {reason}",
                "#ff7777"
            )

            QMessageBox.warning(
                self,
                "ROOM KICKED",
                reason
            )

            self.leaving = True
            self.leave_notified = True
            self.socket.close()
            self.close()

        elif kind in ("ban", "banned"):

            reason = (
                data.get("reason")
                or data.get("content")
                or "You were banned from this room."
            )

            self.append_line(
                f"[BANNED] {reason}",
                "#ff5555"
            )

            QMessageBox.critical(
                self,
                "ROOM BAN",
                reason
            )

            self.leaving = True
            self.leave_notified = True
            self.socket.close()
            self.close()

        elif kind == "users":

            self.users.clear()

            for name in data.get("users", []):
                self.users.addItem("●  " + name)

        elif kind == "file":

            self.append_line(
                f"[FILE] {data.get('username')} transmitted "
                f"{data.get('filename')} "
                f"({data.get('size')} bytes)",
                "#75d7ff"
            )

            if data.get("username") != self.username:

                answer = QMessageBox.question(
                    self,
                    "INCOMING FILE",
                    f"{data.get('username')} sent:\n"
                    f"{data.get('filename')}\n\n"
                    "Save this file?",
                    QMessageBox.Yes | QMessageBox.No
                )

                if answer == QMessageBox.Yes:

                    path, _ = QFileDialog.getSaveFileName(
                        self,
                        "Save incoming file",
                        data.get(
                            "filename",
                            "received_file"
                        )
                    )

                    if path:

                        try:
                            raw = base64.b64decode(
                                data["data"],
                                validate=True
                            )

                            with open(path, "wb") as file:
                                file.write(raw)

                            self.append_line(
                                f"[SYSTEM] File saved: {path}",
                                "#76a98a"
                            )

                        except Exception as exc:

                            QMessageBox.warning(
                                self,
                                "SAVE FAILED",
                                str(exc)
                            )

    def closeEvent(self, event):

        if not self.leave_notified:

            self.stop_typing()

            if self.socket.ready.is_set():
                self.socket.send({
                    "type": "leave"
                })

            self.leave_notified = True

        self.leaving = True

        self.typing_timeout.stop()
        self.typing_animation.stop()

        self.socket.close()

        if self.on_leave:
            self.on_leave()

        event.accept()


if __name__ == "__main__":

    app = QApplication(sys.argv)

    app.setFont(
        QFont("Consolas", 10)
    )

    window = TerminalWindow()
    window.show()

    sys.exit(app.exec())
