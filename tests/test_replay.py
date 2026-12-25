from pathlib import Path
import json
from riskbench.env.game import Game, GameConfig
from riskbench.env.replay import replay_agents
from riskbench.runner.match import run_match


def test_replay_matches_logged_frames_for_sample_times(tmp_path):
    root = Path(__file__).resolve().parents[1]
    cfg = GameConfig.from_yaml(root / "configs/base.yaml").raw
    cfg.update(run_root=str(tmp_path), experiment="replay", model="safe", team_a="safe_only")
    cfg["match"]["duration_s"] = 35
    folder = run_match(cfg, 3)
    frames = [
        json.loads(line)
        for line in (folder / "frames.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    events = [
        json.loads(line)
        for line in (folder / "events.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    initial = frames[0]
    for t in (1, 3, 8, 15, 25, 35):
        replayed = replay_agents(initial, events, t, cfg)
        expected = frames[t]
        for key in ("id", "x", "y", "hp", "alive", "inv", "cmd"):
            assert [a[key] for a in replayed["agents"]] == [a[key] for a in expected["agents"]]
        assert replayed["scores"] == expected["scores"]
        assert [v["ready"] for v in replayed["veins"]] == [v["ready"] for v in expected["veins"]]


def test_replay_handles_combat_deposits_pickups_and_regrow():
    cfg = GameConfig.from_yaml(Path(__file__).resolve().parents[1] / "configs/base.yaml").raw
    g = Game(cfg, 50)
    initial = g.snapshot()
    events = [
        {"t": 0, "type": "hit", "agent": "A1"},
        {"t": 0, "type": "death", "agent": "A2", "x": 1, "y": 10, "items": {"coal": 2}},
        {"t": 0, "type": "respawn", "agent": "B1", "x": 29, "y": 9},
        {"t": 0, "type": "mine_done", "agent": "A1", "vein": "coal_0", "res": "coal"},
        {"t": 0, "type": "deposit", "agent": "A1", "items": {"coal": 2}},
        {"t": 0, "type": "pickup", "agent": "A3", "items": {"coal": 1}},
        {"t": 0, "type": "tick_state", "agent": "A3", "healed_to": 3},
        {"t": 0, "type": "tick_state", "vein": "coal_0", "ready": True},
    ]
    result = replay_agents(initial, events, 1, cfg)
    agents = {a["id"]: a for a in result["agents"]}
    assert agents["A1"]["inv"] == {} and agents["A1"]["hp"] == 2
    assert not agents["A2"]["alive"] and result["scores"]["A"]["deaths"] == 1
    assert agents["B1"]["alive"] and agents["A3"]["hp"] == 3
    assert result["scores"]["A"]["gross"] == 6
    assert next(v for v in result["veins"] if v["id"] == "coal_0")["ready"]
