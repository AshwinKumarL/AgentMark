from pathlib import Path


def test_viewer_is_local_and_has_controls():
    root = Path(__file__).resolve().parents[1] / "viewer"
    html = (root / "index.html").read_text(encoding="utf-8")
    js = (root / "app.js").read_text(encoding="utf-8")
    assert "https://" not in html and "http://" not in html
    for control in ("play", "back", "forward", "speed", "time", "trails", "heat", "shot", "link"):
        assert f'id="{control}"' in html
    assert "canvas.toDataURL" in js
    assert "drawFenceBoundary" in js
    assert "parseChest" in js
    assert (root / "sample_run" / "frames.jsonl").exists()
