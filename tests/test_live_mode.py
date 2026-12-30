import base64
import json
import os
from pathlib import Path
import socket
import struct
from threading import Thread
from urllib.request import urlopen
import yaml

from riskbench.runner.match import run_match
from riskbench.viewer.live import LiveBroadcaster, _read_ws_frame
from riskbench.viewer.serve import make_server

ROOT = Path(__file__).resolve().parents[1]


def _ws_connect(host: str, port: int) -> socket.socket:
    sock = socket.create_connection((host, port), timeout=5.0)
    key = base64.b64encode(os.urandom(16)).decode("ascii")
    req = (
        f"GET / HTTP/1.1\r\n"
        f"Host: {host}:{port}\r\n"
        f"Upgrade: websocket\r\n"
        f"Connection: Upgrade\r\n"
        f"Sec-WebSocket-Key: {key}\r\n"
        f"Sec-WebSocket-Version: 13\r\n\r\n"
    )
    sock.sendall(req.encode("ascii"))
    buf = b""
    while not buf.endswith(b"\r\n\r\n"):
        chunk = sock.recv(1)
        assert chunk
        buf += chunk
    assert b"101 Switching Protocols" in buf
    return sock


def _ws_send_text(sock: socket.socket, text: str) -> None:
    payload = text.encode("utf-8")
    mask = os.urandom(4)
    header = bytearray([0x81])
    n = len(payload)
    if n < 126:
        header.append(0x80 | n)
    else:
        header.append(0x80 | 126)
        header.extend(struct.pack("!H", n))
    header.extend(mask)
    masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
    sock.sendall(bytes(header) + masked)


def _ws_recv_json(sock: socket.socket) -> dict:
    frame = _read_ws_frame(sock)
    assert frame is not None
    opcode, payload = frame
    assert opcode == 0x1
    return json.loads(payload.decode("utf-8"))


def test_live_stream_matches_saved_logs_and_supports_reconnect(tmp_path):
    cfg = yaml.safe_load((ROOT / "configs" / "base.yaml").read_text(encoding="utf-8"))
    cfg.update(
        run_root=str(tmp_path),
        experiment="live_test",
        model="mock",
        team_a="llm_mock",
        team_b="scripted",
        provider="openai",
        mock_scenario="valid",
        log_frames=True,
    )
    cfg["match"]["duration_s"] = 12

    broadcaster = LiveBroadcaster()
    client = _ws_connect(broadcaster.host, broadcaster.port)
    try:
        initial_snap = _ws_recv_json(client)
        assert initial_snap["type"] == "snapshot"

        # Send unsolicited client payload to verify observational-only safety
        _ws_send_text(client, json.dumps({"command": "cheat", "score": 9999}))

        out_dir = run_match(cfg, 1, observer=broadcaster)

        received_frames = []
        received_calls = []
        completed_summary = None
        while completed_summary is None:
            msg = _ws_recv_json(client)
            if msg["type"] == "snapshot":
                received_frames = list(msg["frames"])
            elif msg["type"] == "frame":
                received_frames.append(msg["frame"])
            elif msg["type"] == "llm_call":
                received_calls.append(msg["call"])
            elif msg["type"] == "complete":
                completed_summary = msg["summary"]

        disk_frames = [
            json.loads(line)
            for line in (out_dir / "frames.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        disk_calls = [
            json.loads(line)
            for line in (out_dir / "llm_calls.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        disk_summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))

        assert received_frames == disk_frames
        assert received_calls == disk_calls
        assert completed_summary == disk_summary

        # Reconnect mid/post-match and verify full catch-up snapshot
        client.close()
        reconnected = _ws_connect(broadcaster.host, broadcaster.port)
        try:
            snap2 = _ws_recv_json(reconnected)
            assert snap2["type"] == "snapshot"
            assert snap2["completed"] is True
            assert snap2["frames"] == disk_frames
            assert snap2["llm_calls"] == disk_calls
        finally:
            reconnected.close()
    finally:
        broadcaster.close()


def test_failing_observer_does_not_alter_or_block_simulation(tmp_path):
    class FailingObserver:
        def on_start(self, cfg, initial_frame):
            raise RuntimeError("boom")

        def on_step(self, frame, new_calls=None):
            raise RuntimeError("boom")

        def on_complete(self, summary):
            raise RuntimeError("boom")

    cfg = yaml.safe_load((ROOT / "configs" / "base.yaml").read_text(encoding="utf-8"))
    cfg["match"]["duration_s"] = 10
    base_dir = run_match(
        dict(cfg, run_root=str(tmp_path / "a"), experiment="e", model="zg", team_a="zone_greedy", team_b="scripted"),
        7,
    )
    obs_dir = run_match(
        dict(cfg, run_root=str(tmp_path / "b"), experiment="e", model="zg", team_a="zone_greedy", team_b="scripted"),
        7,
        observer=FailingObserver(),
    )
    assert (base_dir / "frames.jsonl").read_text() == (obs_dir / "frames.jsonl").read_text()
    assert (base_dir / "summary.json").read_text() == (obs_dir / "summary.json").read_text()


def test_server_injects_live_ws_url_and_preserves_replay():
    sample = ROOT / "viewer" / "sample_run"
    server = make_server(sample, port=0, live_ws_url="ws://127.0.0.1:9999")
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        with urlopen(base + "/") as resp:
            html = resp.read().decode("utf-8")
        assert 'window.RUN_BASE="/"' in html
        assert 'window.LIVE_WS_URL="ws://127.0.0.1:9999"' in html
    finally:
        server.shutdown()
        thread.join(timeout=2)
        server.server_close()
