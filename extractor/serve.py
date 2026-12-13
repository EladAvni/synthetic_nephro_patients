#!/usr/bin/env python3
"""Static file server for the extractor: serves this folder to the bookmarklet, nothing else. Standard library only.
   python3 extractor/serve.py [--port 8099]      then add the link printed at / as a bookmark."""
import argparse
import http.server
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
BOOKMARKLET = ("javascript:(()=>{var s=document.createElement('script');s.type='module';"
               "s.src='http://127.0.0.1:%d/librarian.mjs';document.documentElement.appendChild(s)})()")


class H(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".mjs": "text/javascript", ".js": "text/javascript", ".json": "application/json"}

    def __init__(self, *a, **k):
        super().__init__(*a, directory=ROOT, **k)

    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")       # the EMR page (another origin) loads these as modules
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            body = (f'<meta charset="utf-8"><body dir="rtl"><h2>ספרן: סימניה</h2><p>גררו את הקישור לסרגל הסימניות:</p>'
                    f'<p><a href="{BOOKMARKLET % self.server.server_port}">ספרן</a></p></body>').encode()
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
            return
        super().do_GET()

    def log_message(self, *a):
        pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8099)
    ap.add_argument("--host", default="127.0.0.1")
    a = ap.parse_args()
    srv = http.server.ThreadingHTTPServer((a.host, a.port), H)
    print(f"extractor files on http://{a.host}:{a.port}/", file=sys.stderr, flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
