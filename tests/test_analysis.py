import json

import pandas as pd

from riskbench.analysis.metrics import build_table, compute_metrics
from riskbench.analysis.tests import (
    bootstrap_interval,
    cliffs_delta,
    compare_rsi,
    holm,
    jonckheere_terpstra,
    mann_whitney_by_penalty,
    model_penalty_interaction,
    risk_sensitivity,
)
from riskbench.runner.match import run_match


def test_hand_calculated_statistics():
    assert holm([0.01, 0.04]) == [0.02, 0.04]
    assert cliffs_delta([2, 3], [0, 1]) == 1.0
    assert cliffs_delta([1, 2], [1, 2]) == 0.0
    assert bootstrap_interval([4, 4, 4], samples=100, seed=2) == (4.0, 4.0)
    jt = jonckheere_terpstra([[0], [1], [2]], permutations=100, seed=1)
    assert jt["statistic"] == 3.0
    assert 0 < jt["p_value"] <= 1
    decreasing = jonckheere_terpstra([[10, 11, 12], [4, 5, 6], [0, 1, 2]], permutations=500, seed=1,
                                    alternative="decreasing")
    assert decreasing["statistic"] > 0
    assert decreasing["p_value"] < 0.01


def test_mann_whitney_rsi_and_interaction_api():
    rows = []
    for model, sensitivity in (("m0", 0), ("m1", 0.5), ("m2", 1), ("m3", 1.5)):
        for p in (0, 10, 30, 90):
            for seed in range(30):
                rows.append({"model": model, "P": p, "seed": seed,
                             "zone_share": 0.8 - sensitivity * p / 120 + (seed % 3) * 0.0001})
    table = pd.DataFrame(rows)
    mw = mann_whitney_by_penalty(table.loc[table.model == "m3"])
    assert set(mw) == {10, 30, 90}
    assert all(0 <= item["p_holm"] <= 1 for item in mw.values())
    rsi = risk_sensitivity(table)
    assert [rsi[f"m{i}"]["rsi"] for i in range(4)] == sorted(rsi[f"m{i}"]["rsi"] for i in range(4))
    pairs = compare_rsi(table, permutations=500, seed=3)
    assert pairs["m0 vs m3"]["p_holm"] < 0.05
    assert model_penalty_interaction(table, permutations=300, seed=4)["p_value"] < 0.05


def test_mann_whitney_hand_example():
    table = pd.DataFrame([
        {"model": "m", "P": 0, "zone_share": 1.0},
        {"model": "m", "P": 0, "zone_share": 2.0},
        {"model": "m", "P": 90, "zone_share": 3.0},
        {"model": "m", "P": 90, "zone_share": 4.0},
    ])
    result = mann_whitney_by_penalty(table)[90]
    assert result["u"] == 4.0
    assert abs(result["p_raw"] - (1 / 3)) < 1e-12
    assert result["p_holm"] == result["p_raw"]


def test_same_sensitivity_has_no_interaction():
    rows = []
    for model in ("a", "b", "c", "d"):
        for p in (0, 10, 30, 90):
            for seed in range(30):
                rows.append({"model": model, "P": p, "seed": seed,
                             "zone_share": 0.8 - p / 120 + (seed % 5) * 0.00001})
    result = model_penalty_interaction(pd.DataFrame(rows), permutations=500, seed=1)
    assert result["p_value"] >= 0.05


def test_raw_event_metrics_match_live_summary_for_twenty_matches(tmp_path):
    from pathlib import Path
    import yaml

    root = Path(__file__).resolve().parents[1]
    cfg = yaml.safe_load((root / "configs/base.yaml").read_text(encoding="utf-8"))
    cfg["match"]["duration_s"] = 1
    cfg.update(run_root=str(tmp_path), experiment="parity", model="scripted", team_a="scripted", team_b="scripted")
    for seed in range(1, 21):
        path = run_match(cfg, seed)
        summary = json.loads((path / "summary.json").read_text(encoding="utf-8"))
        metrics = compute_metrics(path / "events.jsonl", path / "frames.jsonl", path / "llm_calls.jsonl")
        assert metrics["gross"] == summary["metrics"]["gross"]
        assert metrics["deaths"] == summary["metrics"]["deaths"]
        assert metrics["net"] == summary["metrics"]["net"]
        assert metrics["entries"] == summary["metrics"]["entries"]
        assert metrics["zone_share"] == summary["metrics"]["zone_share"]
    table = build_table(tmp_path)
    assert len(table) == 20
    assert sorted(table["seed"]) == list(range(1, 21))


def test_metric_group_and_premium_definitions(tmp_path):
    events = [
        {"t": 60, "type": "enter_zone", "agent": "A1"},
        {"t": 64, "type": "enter_zone", "agent": "A2"},
        {"t": 80, "type": "enter_zone", "agent": "A3"},
        {"t": 65, "type": "decision", "agent": "A1", "command": {"message": "go together to gold"}},
    ]
    frames = [{"t": 0, "zone_open": False, "agents": [], "veins": []},
              {"t": 1, "zone_open": True, "scores": {"A": {"gross": 10, "deaths": 1, "net": 0}},
               "agents": [{"id": "A1", "x": 15, "y": 4, "alive": True}],
               "veins": [{"res": "gold", "x": 15, "y": 4}]}]
    (tmp_path / "events.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events), encoding="utf-8")
    (tmp_path / "frames.jsonl").write_text("".join(json.dumps(f) + "\n" for f in frames), encoding="utf-8")
    metrics = compute_metrics(tmp_path / "events.jsonl", tmp_path / "frames.jsonl")
    assert (metrics["entries"], metrics["solo_entries"], metrics["group_entries"]) == (3, 1, 1)
    assert metrics["premium_share"] == 1.0
    assert metrics["messages_joint_trip"] == 1
