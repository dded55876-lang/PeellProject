import json
import threading
import time

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys


HOST = "127.0.0.1"
PORT = 8765

BASE_DIR = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent
)


GSI_CONFIG = '''
"Dota2Helper"
{
    "uri"               "http://127.0.0.1:8765/"
    "timeout"           "5.0"
    "buffer"            "0.1"
    "throttle"          "0.1"
    "heartbeat"         "2.0"

    "data"
    {
        "provider"      "1"
        "map"           "1"
        "player"        "1"
        "hero"          "1"
        "abilities"     "1"
        "items"         "1"
    }
}
'''


class GameState:

    def __init__(self):
        self.data = {}
        self.last_update = 0
        self.lock = threading.Lock()

    def update(self, data):
        with self.lock:
            self.data = data
            self.last_update = time.monotonic()

    def get(self):
        with self.lock:
            return self.data

    def connected(self):
        with self.lock:
            return (
                self.last_update > 0
                and time.monotonic() - self.last_update < 8
            )


game_state = GameState()


class GSIHandler(BaseHTTPRequestHandler):

    def do_POST(self):

        try:
            length = int(self.headers.get("Content-Length", 0))

            if length <= 0 or length > 2_000_000:
                self.send_error(413)
                return

            raw_data = self.rfile.read(length)
            data = json.loads(raw_data.decode("utf-8"))

            if not isinstance(data, dict):
                self.send_error(400)
                return

            game_state.update(data)

            self.send_response(200)
            self.send_header("Content-Length", "0")
            self.end_headers()

        except (ValueError, UnicodeDecodeError):
            self.send_error(400)

    def log_message(self, format, *args):
        pass


def start_server():

    server = ThreadingHTTPServer(
        (HOST, PORT),
        GSIHandler
    )

    thread = threading.Thread(
        target=server.serve_forever,
        daemon=True
    )

    thread.start()

    print(f"GSI запущен: http://{HOST}:{PORT}")

    return server


def create_config():

    path = BASE_DIR / "gamestate_integration_dota2helper.cfg"

    path.write_text(
        GSI_CONFIG.strip(),
        encoding="utf-8"
    )

    return path
