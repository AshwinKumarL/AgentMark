from __future__ import annotations
import argparse
import http.server
from pathlib import Path
import threading
import webbrowser


def make_server(run_dir=None, port=8765):
    repo = Path(__file__).resolve().parents[3]
    viewer = repo / "viewer"
    run_path = Path(run_dir).resolve() if run_dir else None

    class Handler(http.server.SimpleHTTPRequestHandler):
        def translate_path(self, path):
            rel = path.split("?", 1)[0].lstrip("/")
            if rel in ("", "index.html", "style.css", "app.js"):
                return str(viewer / (rel or "index.html"))
            if run_path:
                candidate = run_path / rel
                if candidate.is_file():
                    return str(candidate)
            return str(viewer / "index.html")

        def do_GET(self):
            rel = self.path.split("?", 1)[0].lstrip("/")
            if rel in ("", "index.html") and run_path:
                html = (viewer / "index.html").read_text(encoding="utf-8")
                html = html.replace(
                    '<script src="app.js"></script>',
                    '<script>window.RUN_BASE="/";</script>\n<script src="app.js"></script>',
                )
                body = html.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            super().do_GET()

    return http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)


def serve(run_dir=None, port=8765):
    server = make_server(run_dir, port)
    threading.Thread(
        target=lambda: webbrowser.open(f"http://127.0.0.1:{port}/"), daemon=True
    ).start()
    print(f"Replay viewer: http://127.0.0.1:{port}/")
    server.serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run_dir", nargs="?")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    serve(args.run_dir, args.port)
