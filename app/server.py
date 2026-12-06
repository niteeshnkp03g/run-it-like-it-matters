"""A tiny HTTP service, standard library only.

GET /healthz            -> 200 {"status":"ok"}; 503 {"status":"draining"} while shutting down
GET /api/greet?name=Ada -> {"message":"Hello, Ada!"}   (name defaults to "world")

One JSON log line per request goes to stdout. SIGTERM/SIGINT stop the server gracefully:
new connections are refused, requests already in flight are allowed to finish.
"""
import json
import logging
import os
import signal
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

VERSION = os.environ.get("APP_VERSION", "dev")
STARTED = time.monotonic()
MAX_NAME_LEN = 50
MAX_DELAY_MS = 2000  # lets tests (and you) simulate a slow request

log = logging.getLogger("app")


class Handler(BaseHTTPRequestHandler):
    server_version = "tinysvc"

    def do_GET(self):
        started = time.monotonic()
        url = urlsplit(self.path)
        if url.path == "/healthz":
            status, body = self._health()
        elif url.path == "/api/greet":
            status, body = self._greet(parse_qs(url.query))
        else:
            status, body = 404, {"error": "not found"}
        self._send(status, body, started)

    def _not_allowed(self):
        self._send(405, {"error": "method not allowed"}, time.monotonic(), {"Allow": "GET"})

    do_POST = do_PUT = do_PATCH = do_DELETE = do_HEAD = _not_allowed

    def _health(self):
        if self.server.draining.is_set():
            return 503, {"status": "draining"}
        return 200, {"status": "ok", "version": VERSION,
                     "uptime_s": round(time.monotonic() - STARTED, 1)}

    def _greet(self, query):
        name = query.get("name", ["world"])[0].strip()
        if not name or len(name) > MAX_NAME_LEN or not name.isprintable():
            return 400, {"error": f"name must be 1-{MAX_NAME_LEN} printable characters"}
        delay = query.get("delay_ms", ["0"])[0]
        if not delay.isdigit() or int(delay) > MAX_DELAY_MS:
            return 400, {"error": f"delay_ms must be an integer 0-{MAX_DELAY_MS}"}
        if int(delay):
            time.sleep(int(delay) / 1000)
        return 200, {"message": f"Hello, {name}!"}

    def _send(self, status, body, started, headers=None):
        payload = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(payload)
        log.info(json.dumps({"method": self.command, "path": self.path, "status": status,
                             "ms": round((time.monotonic() - started) * 1000, 1)}))

    def log_message(self, *args):  # we write our own JSON access log in _send
        pass


class Server(ThreadingHTTPServer):
    daemon_threads = False      # server_close() waits for in-flight requests
    allow_reuse_address = True

    def __init__(self, address):
        super().__init__(address, Handler)
        self.draining = threading.Event()


def create_server(host="127.0.0.1", port=0):
    return Server((host, port))


def shutdown_gracefully(server):
    """Flip /healthz to 503, stop accepting connections, wait for in-flight requests."""
    server.draining.set()
    server.shutdown()
    server.server_close()


def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8080"))
    server = create_server(host, port)

    def on_signal(signum, _frame):
        log.info(json.dumps({"event": "shutdown", "signal": signal.Signals(signum).name}))
        server.draining.set()
        # shutdown() blocks until serve_forever() returns, so it cannot run on this thread
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)
    log.info(json.dumps({"event": "start", "host": host, "port": port, "version": VERSION}))
    server.serve_forever(poll_interval=0.1)
    server.server_close()  # joins request threads still running
    log.info(json.dumps({"event": "stopped"}))


if __name__ == "__main__":
    main()
