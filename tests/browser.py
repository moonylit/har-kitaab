"""Runs a test page in a real browser and brings back what it reports."""

import json
import shutil
import subprocess
import threading
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path

from har_kitaab.pages import find_edge
from har_kitaab.questions import QuestionDesk, SiteWithQuestions


class Server(SiteWithQuestions):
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
        if self.path != "/result":
            super().do_POST()
            return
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


def run_in_browser(
    folder: Path, harness: str, profile: Path, desk: QuestionDesk | None = None
) -> dict:
    """harness is a page that sends its result to /result as JSON."""
    handler = partial(Server, directory=folder, desk=desk)
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    server.offline, server.result, server.done = False, None, threading.Event()
    server.harness = harness
    threading.Thread(target=server.serve_forever, daemon=True).start()
    browser = subprocess.Popen(
        [
            shutil.which("google-chrome") or find_edge(),
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            # A made-up microphone that beeps, allowed without asking.
            "--use-fake-device-for-media-stream",
            "--use-fake-ui-for-media-stream",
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
