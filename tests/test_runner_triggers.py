from pathlib import Path
import json
from riskbench.runner.setup import load_config
from riskbench.runner.match import run_match


def test_runner_decisions_every_five_seconds(tmp_path):
    root = Path(__file__).resolve().parents[1]
    cfg = load_config(root / "configs" / "base.yaml")
    cfg.update(experiment="trigger", model="mock", run_root=str(tmp_path))
    cfg["match"]["duration_s"] = 11
    p = run_match(cfg, 1)
    events = [
        json.loads(line) for line in (p / "events.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    times = [e["t"] for e in events if e.get("type") == "decision" and e.get("agent") == "A1"]
    assert times == [0, 5, 10]
