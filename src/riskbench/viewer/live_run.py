from __future__ import annotations

import argparse
from pathlib import Path
import threading
import time
import webbrowser
import yaml

from riskbench.llm.team import BudgetExceeded, ProviderUnavailable
from riskbench.runner.match import run_match
from riskbench.runner.setup import match_dir
from riskbench.viewer.live import LiveBroadcaster
from riskbench.viewer.serve import make_server


class _PacedObserver:
    def __init__(self, broadcaster: LiveBroadcaster, tick_delay: float = 0.0):
        self._inner = broadcaster
        self._delay = max(0.0, float(tick_delay))

    def on_start(self, cfg: dict, initial_frame: dict) -> None:
        self._inner.on_start(cfg, initial_frame)

    def on_step(self, frame: dict, new_calls: list[dict] | None = None) -> None:
        self._inner.on_step(frame, new_calls)
        if self._delay > 0:
            time.sleep(self._delay)

    def on_complete(self, summary: dict) -> None:
        self._inner.on_complete(summary)


def main(argv=None):
    repo = Path(__file__).resolve().parents[3]
    parser = argparse.ArgumentParser(description="Run a match with Live WebSocket monitoring.")
    parser.add_argument("--config", default=str(repo / "configs" / "base.yaml"))
    parser.add_argument("--team-a", default="zone_greedy")
    parser.add_argument("--team-b", default="scripted")
    parser.add_argument("--provider", help="LLM provider, required with --team-a llm")
    parser.add_argument("--duration", type=int, help="Override match length in seconds")
    parser.add_argument("--penalty", type=int, default=0)
    parser.add_argument(
        "--no-communication", action="store_true", help="Turn off messages between team A agents"
    )
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--experiment", default="live_demo")
    parser.add_argument("--run-root", default=str(repo / "work"))
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--ws-port", type=int, default=0)
    parser.add_argument("--tick-delay", type=float, default=0.15)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args(argv)

    cfg = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    cfg.update(
        run_root=args.run_root,
        experiment=args.experiment,
        model=args.team_a,
        team_a=args.team_a,
        team_b=args.team_b,
        penalty=args.penalty,
        communication=not args.no_communication,
        log_frames=True,
    )
    if args.team_a in {"llm", "llm_mock"}:
        if not args.provider:
            parser.error("--provider is required with --team-a llm")
        cfg["provider"] = args.provider
    if args.duration:
        cfg["match"]["duration_s"] = args.duration

    broadcaster = LiveBroadcaster(host="127.0.0.1", port=args.ws_port)
    server = make_server(run_dir=None, port=args.port, live_ws_url=broadcaster.url)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{args.port}/"
    print(f"Live viewer: {url} (WebSocket: {broadcaster.url})")
    if not args.no_browser:
        webbrowser.open(url)
    time.sleep(0.6)
    try:
        out = run_match(cfg, args.seed, observer=_PacedObserver(broadcaster, args.tick_delay))
        print(f"Match complete: {out}")
    except (BudgetExceeded, ProviderUnavailable) as exc:
        print(f"Match stopped early, not valid as data: {exc}. Logs so far: {match_dir(cfg, args.seed)}")
    try:
        while True:
            time.sleep(1.0)
    except KeyboardInterrupt:
        pass
    finally:
        broadcaster.close()
        server.shutdown()


if __name__ == "__main__":
    main()
