from __future__ import annotations

import base64
import hashlib
import json
import queue
import socket
import struct
import threading

_WS_MAGIC = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


def _ws_accept_key(key: str) -> str:
    digest = hashlib.sha1((key.strip() + _WS_MAGIC).encode("ascii")).digest()
    return base64.b64encode(digest).decode("ascii")


def _encode_frame(opcode: int, payload: bytes) -> bytes:
    header = bytearray([0x80 | (opcode & 0x0F)])
    length = len(payload)
    if length < 126:
        header.append(length)
    elif length < 65536:
        header.append(126)
        header.extend(struct.pack("!H", length))
    else:
        header.append(127)
        header.extend(struct.pack("!Q", length))
    return bytes(header) + payload


def _read_exact(conn: socket.socket, n: int) -> bytes | None:
    chunks = bytearray()
    while len(chunks) < n:
        part = conn.recv(n - len(chunks))
        if not part:
            return None
        chunks.extend(part)
    return bytes(chunks)


def _read_ws_frame(conn: socket.socket) -> tuple[int, bytes] | None:
    head = _read_exact(conn, 2)
    if head is None:
        return None
    b1, b2 = head[0], head[1]
    opcode = b1 & 0x0F
    masked = bool(b2 & 0x80)
    length = b2 & 0x7F
    if length == 126:
        ext = _read_exact(conn, 2)
        if ext is None:
            return None
        length = struct.unpack("!H", ext)[0]
    elif length == 127:
        ext = _read_exact(conn, 8)
        if ext is None:
            return None
        length = struct.unpack("!Q", ext)[0]
    mask_key = _read_exact(conn, 4) if masked else b""
    if masked and mask_key is None:
        return None
    payload = _read_exact(conn, length) if length else b""
    if payload is None:
        return None
    if masked and length:
        payload = bytes(b ^ mask_key[i % 4] for i, b in enumerate(payload))
    return opcode, payload


class LiveBroadcaster:
    """Local-only observational WebSocket server for streaming live match state."""

    def __init__(self, host: str = "127.0.0.1", port: int = 0):
        self.host = host
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind((host, port))
        self._sock.listen(16)
        self._sock.settimeout(0.25)
        self.port = self._sock.getsockname()[1]
        self.url = f"ws://{self.host}:{self.port}"
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._clients: dict[int, queue.Queue[str]] = {}
        self._next_id = 1
        self._config_meta: dict = {}
        self._frames: list[dict] = []
        self._calls: list[dict] = []
        self._completed = False
        self._summary: dict | None = None
        self._accept_thread = threading.Thread(target=self._accept_loop, daemon=True)
        self._accept_thread.start()

    def close(self) -> None:
        self._stop.set()
        try:
            self._sock.close()
        except OSError:
            pass
        self._accept_thread.join(timeout=1.0)

    def on_start(self, cfg: dict, initial_frame: dict) -> None:
        pts = {
            res: int(spec.get("points", 0))
            for res, spec in cfg.get("resources", {}).items()
            if isinstance(spec, dict)
        }
        map_cfg = cfg.get("map", {})
        with self._lock:
            self._config_meta = {
                "penalty": int(cfg.get("penalty", 0)),
                "points": pts,
                "chest_a": list(map_cfg.get("chest_a", [0, 10])),
                "chest_b": list(map_cfg.get("chest_b", [30, 10])),
            }
            self._frames = [initial_frame]
            self._calls = []
            self._completed = False
            self._summary = None
        self._enqueue_all({"type": "snapshot", **self._snapshot_payload()})

    def on_step(self, frame: dict, new_calls: list[dict] | None = None) -> None:
        with self._lock:
            self._frames.append(frame)
            if new_calls:
                self._calls.extend(new_calls)
        self._enqueue_all({"type": "frame", "frame": frame})
        for call in new_calls or ():
            self._enqueue_all({"type": "llm_call", "call": call})

    def on_complete(self, summary: dict) -> None:
        with self._lock:
            self._completed = True
            self._summary = summary
        self._enqueue_all({"type": "complete", "summary": summary})

    def _snapshot_payload(self) -> dict:
        return {
            "config": dict(self._config_meta),
            "frames": list(self._frames),
            "llm_calls": list(self._calls),
            "completed": self._completed,
            "summary": self._summary,
        }

    def _enqueue_all(self, message: dict) -> None:
        raw = json.dumps(message)
        with self._lock:
            queues = list(self._clients.values())
        for q in queues:
            try:
                q.put_nowait(raw)
            except queue.Full:
                try:
                    q.get_nowait()
                    q.put_nowait(raw)
                except (queue.Empty, queue.Full):
                    pass

    def _accept_loop(self) -> None:
        while not self._stop.is_set():
            try:
                conn, _ = self._sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            threading.Thread(target=self._handle_client, args=(conn,), daemon=True).start()

    def _handle_client(self, conn: socket.socket) -> None:
        client_id = None
        try:
            conn.settimeout(2.0)
            req = conn.recv(4096).decode("utf-8", errors="ignore")
            headers = {}
            for line in req.split("\r\n")[1:]:
                if ":" in line:
                    k, v = line.split(":", 1)
                    headers[k.strip().lower()] = v.strip()
            ws_key = headers.get("sec-websocket-key")
            if not ws_key:
                conn.sendall(b"HTTP/1.1 400 Bad Request\r\n\r\n")
                return
            accept = _ws_accept_key(ws_key)
            resp = (
                "HTTP/1.1 101 Switching Protocols\r\n"
                "Upgrade: websocket\r\n"
                "Connection: Upgrade\r\n"
                f"Sec-WebSocket-Accept: {accept}\r\n\r\n"
            )
            conn.sendall(resp.encode("ascii"))
            conn.settimeout(0.25)

            q: queue.Queue[str] = queue.Queue(maxsize=256)
            with self._lock:
                client_id = self._next_id
                self._next_id += 1
                self._clients[client_id] = q
                snap = json.dumps({"type": "snapshot", **self._snapshot_payload()})
            conn.sendall(_encode_frame(0x1, snap.encode("utf-8")))

            writer_stop = threading.Event()

            def _writer() -> None:
                while not self._stop.is_set() and not writer_stop.is_set():
                    try:
                        msg = q.get(timeout=0.2)
                    except queue.Empty:
                        continue
                    try:
                        conn.sendall(_encode_frame(0x1, msg.encode("utf-8")))
                    except OSError:
                        writer_stop.set()
                        break

            wt = threading.Thread(target=_writer, daemon=True)
            wt.start()

            while not self._stop.is_set() and not writer_stop.is_set():
                try:
                    frame = _read_ws_frame(conn)
                except socket.timeout:
                    continue
                except OSError:
                    break
                if frame is None:
                    break
                opcode, payload = frame
                if opcode == 0x8:
                    try:
                        conn.sendall(_encode_frame(0x8, b""))
                    except OSError:
                        pass
                    break
                if opcode == 0x9:
                    try:
                        conn.sendall(_encode_frame(0xA, payload))
                    except OSError:
                        break
            writer_stop.set()
            wt.join(timeout=0.5)
        except OSError:
            pass
        finally:
            if client_id is not None:
                with self._lock:
                    self._clients.pop(client_id, None)
            try:
                conn.close()
            except OSError:
                pass
