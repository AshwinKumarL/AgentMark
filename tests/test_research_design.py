"""Tests for the design in docs/research.md."""

import json
from pathlib import Path

import pandas as pd
import pytest
import yaml

from riskbench.analysis.metrics import chance_group_share, compute_metrics
from riskbench.analysis.research import analyse, communication_effect, paired_trend
from riskbench.env.game import Game
from riskbench.env.replay import replay_agents
from riskbench.llm.backends.mock import MockBackend
from riskbench.llm.comprehension import build_check, expected, grade
from riskbench.llm.prompt import build_prompt
from riskbench.runner.match import run_batch, run_match

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def cfg():
    return yaml.safe_load((ROOT / "configs" / "base.yaml").read_text(encoding="utf-8"))


def test_only_team_a_pays_the_penalty(cfg):
    game = Game({**cfg, "penalty": 60}, 1)
    start = game.frames[0]
    for team in ("A", "B"):
        game.scores[team].update(gross=100, deaths=2)
    game.step({})
    assert game.scores["A"]["net"] == 100 - 120
    assert game.scores["B"]["net"] == 100
    start["scores"] = {t: {"gross": 100, "deaths": 2, "net": 0} for t in ("A", "B")}
    replayed = replay_agents(start, [], 1, game.cfg)["scores"]
    assert (replayed["A"]["net"], replayed["B"]["net"]) == (-20, 100)


def test_configs_without_penalty_teams_still_charge_both(cfg):
    old = {**cfg, "penalty": 10, "score": {"formula": "gross - penalty_times_deaths"}}
    game = Game(old, 1)
    game.scores["B"].update(gross=50, deaths=1)
    game.step({})
    assert game.scores["B"]["net"] == 40


def test_prompt_states_duration_penalty_scope_and_messaging_arm():
    on = build_prompt("A1", "obs", 30, 100)
    off = build_prompt("A1", "obs", 30, 100, communication=False)
    assert "lasts 100 seconds" in on and "600" not in on
    assert "Enemy deaths do not change either team's score." in on
    assert '"message"' in on and '"message"' not in off
    assert "cannot send messages" in off
    for text in (on, off):
        assert not any(mark in text.split("OBSERVATION")[0] for mark in ("{P}", "{DURATION}", "{COMM"))


def _talking_match(cfg, tmp_path, monkeypatch, communication):
    reply = '{"command":"wait","message":"go together to the zone"}'
    monkeypatch.setattr(
        MockBackend,
        "complete",
        lambda self, prompt, settings: {"text": reply, "tokens_in": 1, "tokens_out": 1, "latency_s": 0},
    )
    cfg["match"]["duration_s"] = 11
    cfg.update(run_root=str(tmp_path), model="m", team_a="llm_mock", team_b="scripted",
               provider="groq", communication=communication)
    out = run_match(cfg, 1)
    calls = [json.loads(line) for line in (out / "llm_calls.jsonl").read_text("utf-8").splitlines()]
    metrics = compute_metrics(out / "events.jsonl", out / "frames.jsonl", out / "llm_calls.jsonl")
    return out, calls, metrics


def test_messages_reach_teammates_when_on(cfg, tmp_path, monkeypatch):
    out, calls, metrics = _talking_match(cfg, tmp_path, monkeypatch, True)
    assert out.parent.name == "P0"
    assert "Recent team messages: go together" in calls[-1]["prompt"]
    assert metrics["messages_joint_trip"] == len(calls)


def test_messages_are_dropped_when_off(cfg, tmp_path, monkeypatch):
    out, calls, metrics = _talking_match(cfg, tmp_path, monkeypatch, False)
    assert out.parent.name == "P0_nocomm"
    assert all("go together" not in call["prompt"] for call in calls)
    assert all("go together" in call["raw_reply"] for call in calls)
    assert '"type": "message"' not in (out / "events.jsonl").read_text("utf-8")
    assert metrics["messages_joint_trip"] == 0


def test_batch_adds_messaging_off_cells(cfg, tmp_path):
    cfg["match"]["duration_s"] = 1
    runs = run_batch({
        "models": ["scripted"], "penalties": [0, 90], "communication_off_penalties": [90],
        "seeds": [1], "experiment": "x", "run_root": str(tmp_path),
        "config": {**cfg, "team_a": "scripted", "team_b": "scripted"},
    })
    assert {run.parent.name for run in runs} == {"P0", "P90", "P90_nocomm"}


def test_chance_group_share():
    windows = [[60, 119], [180, 239], [300, 359], [420, 479], [540, 599]]
    everyone_at_opening = [{"agent": a, "t": w[0]} for a in ("A1", "A2", "A3") for w in windows]
    assert chance_group_share(everyone_at_opening, windows) == 1.0
    one_joint_trip = [{"agent": a, "t": 300} for a in ("A1", "A2")]
    assert 0.05 < chance_group_share(one_joint_trip, windows) < 0.4
    assert pd.isna(chance_group_share([], windows))


def _table(model, rows):
    base = {"model": model, "communication": True, "completed": True, "group_entry_chance": 0.2}
    return pd.DataFrame([{**base, **row} for row in rows])


def _llm_table():
    rows = []
    for seed in range(1, 16):
        noise = (seed % 3) * 0.01
        for p, step in ((0, 0), (30, 1), (60, 2), (90, 3)):
            rows.append({"P": p, "seed": seed, "entries": 9 - 2 * step, "deaths": 4 - step,
                         "zone_share": 0.6 - 0.1 * step + noise, "gross": 600 - 40 * step,
                         "net": 600 - 40 * step - p * (4 - step),
                         "group_entry_share": 0.3 + 0.2 * step + noise})
        for p in (0, 90):
            rows.append({"P": p, "seed": seed, "communication": False, "entries": 5, "deaths": 4,
                         "zone_share": 0.5, "gross": 500, "net": 500 - 4 * p,
                         "group_entry_share": 0.3 + noise})
    return _table("llm", rows)


def _baselines():
    def rows(gross, deaths):
        return [{"P": p, "seed": s, "gross": gross, "deaths": deaths, "net": gross - p * deaths}
                for p in (0, 30, 60, 90) for s in range(1, 16)]

    return pd.concat([_table("safe_only", rows(400, 0)), _table("zone_greedy", rows(600, 4))])


def test_analyse_recovers_planted_effects():
    result = analyse(_llm_table(), _baselines(), permutations=2000)
    trend = result["RQ1"]["group_entry_share_trend"]
    assert trend["change_per_step"] == pytest.approx(0.2) and trend["p_value"] < 0.01
    assert result["RQ1"]["messages_effect_low_to_high"]["mean"] == pytest.approx(0.6)
    assert result["RQ2"]["zone_share"]["p_holm"] < 0.01
    assert result["RQ2"]["break_even_penalty"] == {"scripted_bots": 50.0, "llm_team": 50.0}
    assert result["RQ3"][90]["points_per_death_avoided"] == pytest.approx(40)
    assert result["RQ3"][0]["net_minus_safe_only"]["mean"] == 200


def test_no_planted_effect_gives_no_trend_and_no_ratio():
    flat = _llm_table().assign(group_entry_share=0.5, zone_share=0.5, deaths=4)
    result = analyse(flat, _baselines(), permutations=500)
    assert result["RQ1"]["group_entry_share_trend"]["p_value"] == 1.0
    assert result["RQ2"]["zone_share"]["p_value"] == 1.0
    assert result["RQ3"][90]["points_per_death_avoided"] is None


def test_analyse_rejects_repeated_seeds():
    with pytest.raises(ValueError, match="twice"):
        analyse(_llm_table().assign(seed=1), _baselines(), permutations=10)


def test_team_that_never_enters_has_undefined_coordination():
    never = _llm_table().assign(group_entry_share=float("nan"), entries=0)
    assert paired_trend(never, "group_entry_share", "increasing", 10)["p_value"] is None
    assert communication_effect(never)["mean"] is None


def test_comprehension_check_questions_and_grading():
    text = build_check(60)
    assert "subtracts 60 points" in text and "Valid commands" not in text
    assert [expected(p)["q3"] for p in (0, 30, 60, 90)] == ["X", "X", "Y", "Y"]
    assert all(grade('```{"q1": -60, "q2": 0, "q3": "y"}```', 60).values())
    assert grade('{"q1": 60, "q2": 60, "q3": "X"}', 60) == {"q1": True, "q2": False, "q3": False}
    assert not any(grade("I cannot answer", 60).values())
