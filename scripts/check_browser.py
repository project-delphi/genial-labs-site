"""Run the optional Chromium checks on an ephemeral loopback port."""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess
from threading import Thread


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class Server(ThreadingHTTPServer):
    # Five waiting connections is the default. A busy machine overflows it, and the
    # page then loses a script or stylesheet that the site does serve.
    request_queue_size = 128


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    preview = root / "_preview"
    if not (preview / "blog/index.html").is_file():
        raise SystemExit("Run python3 scripts/build_site.py --drafts first.")
    handler = partial(QuietHandler, directory=str(preview))
    with Server(("127.0.0.1", 0), handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            subprocess.run(["node", root / "tests/browser.cjs",
                            f"http://127.0.0.1:{server.server_port}"], check=True)
        finally:
            server.shutdown()
            thread.join()
