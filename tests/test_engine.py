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
    events_a, events_b = [], []
    for _ in range(CFG.raw["match"]["duration_s"]):
        events_a.extend(a.step({}))
        events_b.extend(b.step({}))
    assert a.frames == b.frames
    assert events_a == events_b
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
    a.x, a.y = 0, 10
    b.x, b.y = 9, 10
    b.hp = 1
    g.step({"A1": {"command": "attack", "target": "B1"}})
    assert b.hp == 1


def test_diamond_mining_and_five_second_regrow():
    g = Game(CFG, 44)
    a = g.agents["A1"]
    a.x, a.y = 12, 10
    for _ in range(3):
        g.step({"A1": {"command": "mine"}})
    assert not a.inv
    g.step({"A1": {"command": "mine"}})
    assert a.inv == {"diamond": 1}
    vein = next(v for v in g.veins.values() if v.res == "diamond" and (v.x, v.y) == (12, 10))
    assert vein.ready_in == 5
    for _ in range(4):
        g.step({})
        assert not vein.ready
    g.step({})
    assert vein.ready


def test_iron_three_second_regrow():
    g = Game(CFG, 45)
    a = g.agents["A1"]
    a.x, a.y = 6, 3
    for _ in range(2):
        g.step({"A1": {"command": "mine"}})
    vein = next(v for v in g.veins.values() if v.res == "iron" and (v.x, v.y) == (6, 3))
    assert a.inv == {"iron": 1} and vein.ready_in == 3
    g.step({})
    g.step()
    assert not vein.ready
    g.step()
    assert vein.ready


def test_central_agent_can_leave_after_close_and_be_attacked_inside():
    g = Game(CFG, 46)
    g.t = 119
    a, b = g.agents["A1"], g.agents["B1"]
    a.x, a.y = 15, 10
    b.x, b.y = 16, 10
    g.step({"A1": {"command": "wait"}, "B1": {"command": "attack", "target": "A1"}})
    assert a.hp < CFG.raw["combat"]["health"]
    g.t = 120
    for _ in range(8):
        g.step({"A1": {"command": "move", "x": 8, "y": 10}})
    assert g.zone_of(a.x, a.y) == "A"


def test_five_hand_computed_score_cases():
    for penalty, gross, deaths in [(0, 0, 0), (0, 12, 2), (10, 20, 1), (30, 4, 2), (90, 15, 3)]:
        cfg = dict(CFG.raw, penalty=penalty)
        g = Game(cfg, penalty + gross + deaths)
        g.scores["A"]["gross"] = gross
        g.scores["A"]["deaths"] = deaths
        g.step({})
        assert g.scores["A"]["net"] == gross - penalty * deaths


def test_frame_events_match_step_event_groups():
    g = Game(CFG, 47)
    for _ in range(6):
        g.step({})
    for frame in g.frames[1:]:
        assert all(event["t"] == frame["t"] - 1 for event in frame["events"])


def test_mirrored_commands_keep_mirrored_positions_and_equal_scores():
    g = Game(CFG, 48)
    g.t = 60
    for _ in range(12):
        commands = {}
        for i in range(1, 4):
            target_y = 7 + i
            commands[f"A{i}"] = {"command": "move", "x": 10, "y": target_y}
            commands[f"B{i}"] = {"command": "move", "x": 20, "y": target_y}
        g.step(commands)
        for i in range(1, 4):
            a, b = g.agents[f"A{i}"], g.agents[f"B{i}"]
            assert (g.mirror(a.x), a.y) == (b.x, b.y)
    assert g.scores["A"] == g.scores["B"]


def test_chests_are_inside_home_zones_mirrored_without_overlap():
    g = Game(CFG, 49)
    chest_a = tuple(g.map["chest_a"])
    chest_b = tuple(g.map["chest_b"])
    assert chest_a == (8, 10)
    assert chest_b == (22, 10)
    assert g.zone_of(*chest_a) == "A"
    assert g.zone_of(*chest_b) == "B"
    assert (g.mirror(chest_a[0]), chest_a[1]) == chest_b
    occupied = {(a.x, a.y) for a in g.agents.values()} | {(v.x, v.y) for v in g.veins.values()}
    assert chest_a not in occupied
    assert chest_b not in occupied


def test_region_boundaries_do_not_block_open_movement():
    g = Game(CFG, 50)
    g.t = 60
    a = g.agents["A1"]
    a.x, a.y = 9, 10
    g.step({"A1": {"command": "move", "x": 10, "y": 10}})
    assert (a.x, a.y) == (10, 10)
    b = g.agents["B1"]
    b.x, b.y = 21, 10
    g.step({"B1": {"command": "move", "x": 20, "y": 10}})
    assert (b.x, b.y) == (20, 10)


def test_fence_blocks_off_bridge_crossing_and_routes_via_bridge():
    g = Game(CFG, 51)
    g.t = 60
    a = g.agents["A1"]
    a.x, a.y = 9, 4
    g.step({"A1": {"command": "move", "x": 10, "y": 4}})
    assert (a.x, a.y) == (9, 5)
