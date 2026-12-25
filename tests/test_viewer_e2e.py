from pathlib import Path
import ast
from threading import Thread
from urllib.request import urlopen

from riskbench.viewer.serve import make_server

ROOT = Path(__file__).resolve().parents[1]


def test_run_dir_server_injects_base_and_serves_match_data():
    sample = ROOT / "viewer" / "sample_run"
    server = make_server(sample, port=0)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        with urlopen(base + "/") as response:
            html = response.read().decode("utf-8")
        assert 'window.RUN_BASE="/"' in html
        with urlopen(base + "/frames.jsonl") as response:
            first_frame = response.readline().decode("utf-8")
        with urlopen(base + "/config.yaml") as response:
            config = response.read().decode("utf-8")
        assert '"t": 0' in first_frame
        assert "duration_s: 600" in config
        with urlopen(base + "/llm_calls.jsonl") as response:
            assert response.status == 200
    finally:
        server.shutdown()
        thread.join(timeout=2)
        server.server_close()


def test_engine_and_runner_do_not_import_viewer():
    for package in (ROOT / "src" / "riskbench" / "env", ROOT / "src" / "riskbench" / "runner"):
        for path in package.rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom):
                    names = [node.module or ""]
                else:
                    continue
                assert not any(name == "riskbench.viewer" or name.startswith("riskbench.viewer.") for name in names), path


def test_viewer_uses_animation_frames_and_zone_open_markers():
    js = (ROOT / "viewer" / "app.js").read_text(encoding="utf-8")
    assert "requestAnimationFrame(playback)" in js
    assert "1000/30" in js
    assert "frames[k].zone_open&&!frames[k-1].zone_open" in js
