#!/usr/bin/env python3
"""open_maps.py — opens the web maps of docs/ in your browser, through a small server that only this computer can reach.

Usage (from the project root):
    python scripts/open_maps.py                    # the map by building; its button opens the one by neighborhood
    python scripts/open_maps.py --map neighborhoods
    Ctrl + C stops it.

Why: opened as files, Safari does not let one page go to another folder. This is the same as they will be on GitHub Pages. Nothing goes online.
"""
import argparse
import sys
import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAPS = {"buildings": "roses", "neighborhoods": "roses_neighborhoods"}
HOST = "127.0.0.1"                                   # this computer only


class Handler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")          # always the newest page, not one the browser kept
        super().end_headers()

    def log_message(self, *args):
        pass


def server(folder: Path, port: int) -> ThreadingHTTPServer:
    """On this port, or on the next free one."""
    ThreadingHTTPServer.allow_reuse_address = False
    for p in range(port, port + 20):
        try:
            return ThreadingHTTPServer((HOST, p), partial(Handler, directory=str(folder)))
        except OSError:
            continue
    sys.exit(f"no free port from {port} to {port + 19}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--map", choices=list(MAPS), default="buildings")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--no-browser", action="store_true", help="only start the server")
    a = ap.parse_args()
    docs = ROOT / "docs"
    if not (docs / MAPS[a.map] / "index.html").exists():
        sys.exit("that map is not here yet. Make both: python scripts/poster_roses.py --by both --web")
    with server(docs, a.port) as s:
        url = f"http://{HOST}:{s.server_address[1]}/{MAPS[a.map]}/"
        print(f"{url}\nOnly this computer can open it. Ctrl + C to stop.", flush=True)
        if not a.no_browser:
            webbrowser.open(url)
        try:
            s.serve_forever()
        except KeyboardInterrupt:
            print("\nstopped")


if __name__ == "__main__":
    main()
