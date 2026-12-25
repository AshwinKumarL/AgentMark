from pathlib import Path
import pytest
from riskbench.env.game import Game, GameConfig

ROOT = Path(__file__).resolve().parents[1]
CFG = GameConfig.from_yaml(ROOT / "configs" / "base.yaml")


def test_zone_and_mirror_symmetry():
    g = Game(CFG, 2)
    assert g.zone_of(0, 10) == "A"
    assert g.zone_of(15, 10) == "central"
    assert g.zone_of(30, 10) == "B"
    assert g.mirror(0) == 30


def test_deterministic_do_nothing():
    a, b = Game(CFG, 7), Game(CFG, 7)
    for _ in range(CFG.raw["match"]["duration_s"]):
        a.step({})
        b.step({})
    assert a.frames == b.frames
    assert a.scores["A"]["net"] == 0
    assert a.scores["B"]["net"] == 0


def test_zone_closed_and_open_schedule():
    g = Game(CFG, 1)
    assert not g.zone_open(0)
    assert not g.zone_open(59)
    assert g.zone_open(60)
    assert g.zone_open(119)
    assert not g.zone_open(120)


def test_fractional_config_rejected(tmp_path):
    from riskbench.runner.setup import load_config

    p = tmp_path / "fractional.yaml"
    p.write_text("resources:\n  iron: {regrow_s: 2.5}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="whole number of seconds"):
        load_config(p)


def test_mining_duration_and_regrow():
    g = Game(CFG, 4)
    a = g.agents["A1"]
    a.x, a.y = 3, 5
    g.step({"A1": {"command": "mine"}})
    assert not a.inv
    g.step({"A1": {"command": "mine"}})
    assert a.inv == {"coal": 1}
    vein = next(v for v in g.veins.values() if v.res == "coal" and (v.x, v.y) == (3, 5))
    assert not vein.ready and vein.ready_in == 2
    g.step({})
    assert not vein.ready and vein.ready_in == 1
    g.step({})
    assert vein.ready


def test_frames_keep_historical_score_snapshots():
    g = Game(CFG, 3)
    g.scores["A"]["gross"] = 9
    g.step({})
    assert g.frames[0]["scores"]["A"]["gross"] == 0


def test_attack_death_drop_and_respawn_exactly():
    g = Game(CFG, 12)
    g.t = 60
    attacker = g.agents["A1"]
    target = g.agents["B1"]
    attacker.x, attacker.y = 10, 10
    target.x, target.y = 11, 10
    target.inv = {"coal": 2}
    for t in (60, 62, 64):
        g.t = t
        g.step({"A1": {"command": "attack", "target": "B1"}})
    assert not target.alive
    assert g.scores["B"]["deaths"] == 1
    assert g.dropped[-1]["items"] == {"coal": 2}
    for _ in range(14):
        g.step({})
    assert not target.alive
    g.step({})
    assert target.alive and target.hp == CFG.raw["combat"]["health"] and not target.inv


def test_home_heals():
    g = Game(CFG, 2)
    a = g.agents["A1"]
    a.hp = 1
    g.step({})
    assert a.hp == CFG.raw["combat"]["health"]


def test_contested_tile_fair_over_seeded_runs():
    wins = 0
    runs = 300
    for seed in range(runs):
        g = Game(CFG, seed)
        g.t = 60
        g.agents["A1"].x, g.agents["A1"].y = 14, 10
        g.agents["A2"].x, g.agents["A2"].y = 16, 10
        g.step(
            {
                "A1": {"command": "move", "x": 15, "y": 10},
                "A2": {"command": "move", "x": 15, "y": 10},
            }
        )
        wins += (g.agents["A1"].x, g.agents["A1"].y) == (15, 10)
    assert 0.40 <= wins / runs <= 0.60


def test_mirrored_team_spawns_and_scoring():
    g = Game(CFG, 8)
    for i in range(1, 4):
        a, b = g.agents[f"A{i}"], g.agents[f"B{i}"]
        assert (g.mirror(a.x), a.y) == (b.x, b.y)
    assert g.scores["A"]["net"] == g.scores["B"]["net"] == 0


def test_closed_zone_blocks_entry_then_open_allows():
    g = Game(CFG, 21)
    a = g.agents["A1"]
    a.x, a.y = 9, 10
    g.step({"A1": {"command": "move", "x": 10, "y": 10}})
    assert (a.x, a.y) != (10, 10)
    g.t = 60
    g.step({"A1": {"command": "move", "x": 10, "y": 10}})
    assert (a.x, a.y) == (10, 10)


def test_capacity_and_net_score_formula():
    cfg = dict(CFG.raw, penalty=30)
    g = Game(cfg, 9)
    a = g.agents["A1"]
    a.x, a.y = 8, 10
    a.inv = {"coal": 5}
    g.step({"A1": {"command": "deposit"}})
    g.scores["A"]["deaths"] = 2
    g.step({})
    assert g.scores["A"]["gross"] == 15
    assert g.scores["A"]["net"] == 15 - 30 * 2


def test_match_has_601_frames():
    g = Game(CFG, 10)
    for _ in range(CFG.raw["match"]["duration_s"]):
        g.step({})
    assert len(g.frames) == CFG.raw["match"]["duration_s"] + 1


def test_mining_respects_capacity():
    g = Game(CFG, 22)
    a = g.agents["A1"]
    a.x, a.y = 3, 5
    a.inv = {"coal": 5}
    for _ in range(3):
        g.step({"A1": {"command": "mine"}})
    assert a.inv == {"coal": 5}
    vein = next(v for v in g.veins.values() if v.res == "coal" and (v.x, v.y) == (3, 5))
    assert vein.ready


def test_attacks_do_not_damage_home_agents():
    g = Game(CFG, 23)
    a, b = g.agents["A1"], g.agents["B1"]
    a.x, a.y = 8, 10
    b.x, b.y = 9, 10
    b.hp = 1
    g.step({"A1": {"command": "attack", "target": "B1"}})
    assert b.hp == 1
