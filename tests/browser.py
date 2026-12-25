"""Runs a test page in a real browser and brings back what it reports."""

import json
import shutil
import subprocess
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from har_kitaab.pages import find_edge


class Server(SimpleHTTPRequestHandler):
    """Serves the site until the page asks it to act as if the network is gone."""

    def do_GET(self):
        if self.path == "/offline":
            self.server.offline = True
            self.send_response(204)
            self.end_headers()
        elif self.server.offline:
            self.close_connection = True
        elif self.path == "/harness":
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(self.server.harness.encode("utf-8"))
        else:
            super().do_GET()

    def do_POST(self):
        self.server.result = json.loads(
            self.rfile.read(int(self.headers["Content-Length"]))
        )
        self.send_response(204)
        self.end_headers()
        self.server.done.set()

    def end_headers(self):
        # Only the site's own offline copy may answer once the network is gone.
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *_):
        pass


def run_in_browser(folder: Path, harness: str, profile: Path) -> dict:
    """harness is a page that sends its result to /result as JSON."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Server, directory=folder))
    server.offline, server.result, server.done = False, None, threading.Event()
    server.harness = harness
    threading.Thread(target=server.serve_forever, daemon=True).start()
    browser = subprocess.Popen(
        [
            shutil.which("google-chrome") or find_edge(),
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            f"--user-data-dir={profile}",
            f"http://127.0.0.1:{server.server_port}/harness",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        assert server.done.wait(45), "the browser did not finish"
    finally:
        browser.kill()
        browser.wait()
        server.shutdown()
        server.server_close()
    assert "error" not in server.result, server.result
    return server.result
