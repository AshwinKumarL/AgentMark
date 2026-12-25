from __future__ import annotations
import argparse
import http.server
from pathlib import Path
import threading
import webbrowser


def serve(run_dir=None, port=8765):
    repo = Path(__file__).resolve().parents[3]
    viewer = repo / "viewer"

    class Handler(http.server.SimpleHTTPRequestHandler):
        def translate_path(self, path):
            rel = path.split("?", 1)[0].lstrip("/")
            if rel in ("", "index.html", "style.css", "app.js"):
                return str(viewer / (rel or "index.html"))
            if run_dir:
                candidate = Path(run_dir) / rel
                if candidate.is_file():
                    return str(candidate)
            return str(viewer / "index.html")

    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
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
