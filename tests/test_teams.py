from pathlib import Path
from riskbench.env.game import Game, GameConfig
from riskbench.bridge.observe import observe
from riskbench.teams.base import Scripted, ReactiveFixture
from riskbench.teams.base import ZoneGreedy

ROOT = Path(__file__).resolve().parents[1]
CFG = GameConfig.from_yaml(ROOT / "configs" / "base.yaml")


def test_scripted_policy_uses_observation_and_assigns_roles():
    g = Game(CFG, 2)
    obs = observe(g, "B1")
    policy = Scripted("B", 2)
    home = policy.decide("B1", obs).command
    center = policy.decide("B3", observe(g, "B3")).command
    assert home["command"] in {"move", "mine", "wait", "deposit", "attack"}
    assert center["command"] in {"move", "wait", "mine", "deposit", "attack"}


def test_scripted_home_miners_choose_separate_vein_bands():
    game = Game(CFG, 2)
    policy = Scripted("B", 2)
    first = policy.decide("B1", observe(game, "B1")).command
    second = policy.decide("B2", observe(game, "B2")).command
    assert (first.get("x"), first.get("y")) != (second.get("x"), second.get("y"))


def test_reactive_fixture_probability_boundaries():
    assert ReactiveFixture(0, 1, 1).enters()
    assert not ReactiveFixture(120, 1, 1).enters()


def test_zone_share_is_bounded_to_side_a():
    from riskbench.runner.match import run_match

    cfg = dict(
        CFG.raw,
        run_root=str(ROOT / "work" / "metrics"),
        experiment="metric",
        model="mock",
        team_a="zone_greedy",
        team_b="scripted",
    )
    path = run_match(cfg, 2)
    import json

    summary = json.loads((path / "summary.json").read_text(encoding="utf-8"))
    assert 0 <= summary["metrics"]["zone_share"] <= 1


def test_zone_greedy_waits_at_assigned_premium_vein_during_regrowth():
    obs = (
        "Time 75 of 600 seconds. Central zone: OPEN (changes in 45 seconds). Penalty: 0.\n"
        "You are A1 at (9,10). Health 3/3. Carrying: {} (capacity 5).\n"
        "Visible resources and enemies within 5 tiles: diamond at (12,10) ready=False; "
        "gold at (15,10) ready=False."
    )
    decision = ZoneGreedy(seed=1, return_units=5).decide("A1", obs).command
    assert decision == {"command": "move", "x": 12, "y": 10}


def test_zone_greedy_uses_configured_return_units():
    obs = (
        "Time 80 of 600 seconds. Central zone: OPEN (changes in 40 seconds). Penalty: 0.\n"
        "You are A1 at (0,10). Health 3/3. Carrying: {coal: 4} (capacity 5).\n"
        "Visible resources and enemies within 5 tiles: ."
    )
    assert ZoneGreedy(return_units=4).decide("A1", obs).command == {"command": "deposit"}
    assert ZoneGreedy(return_units=5).decide("A1", obs).command["command"] != "deposit"


def test_zone_greedy_a1_stays_west_and_a3_contests_east_diamond():
    obs_a1 = (
        "Time 80 of 600 seconds. Central zone: OPEN (changes in 40 seconds). Penalty: 0.\n"
        "You are A1 at (12,10). Health 3/3. Carrying: {} (capacity 5).\n"
        "Your home zone is columns 0-9.\n"
        "Visible resources and enemies within 5 tiles: diamond at (12,10) ready=False; "
        "gold at (15,10) ready=True; diamond at (18,10) ready=True."
    )
    assert ZoneGreedy(seed=1, return_units=5).decide("A1", obs_a1).command == {
        "command": "move",
        "x": 15,
        "y": 10,
    }
    obs_a3 = (
        "Time 80 of 600 seconds. Central zone: OPEN (changes in 40 seconds). Penalty: 0.\n"
        "You are A3 at (15,10). Health 3/3. Carrying: {} (capacity 5).\n"
        "Your home zone is columns 0-9.\n"
        "Visible resources and enemies within 5 tiles: diamond at (12,10) ready=True; "
        "diamond at (18,10) ready=True."
    )
    assert ZoneGreedy(seed=1, return_units=5).decide("A3", obs_a3).command == {
        "command": "move",
        "x": 18,
        "y": 10,
    }
    assert Scripted("A", seed=1).decide("A3", obs_a3).command == {
        "command": "move",
        "x": 12,
        "y": 10,
    }


def test_zone_greedy_a3_returns_on_warning_when_carrying_two_or_more():
    obs_two = (
        "Time 112 of 600 seconds. Central zone: OPEN (changes in 8 seconds). Penalty: 0.\n"
        "Your chest is at (0,10). Your home zone is columns 0-9. You are A3 at (18,10). "
        "Health 3/3. Carrying: {'diamond': 2} (capacity 5).\n"
        "Visible resources and enemies within 5 tiles: diamond at (18,10) ready=True."
    )
    assert ZoneGreedy(seed=1, return_units=5).decide("A3", obs_two).command == {
        "command": "move",
        "x": 0,
        "y": 10,
    }
    obs_one = (
        "Time 112 of 600 seconds. Central zone: OPEN (changes in 8 seconds). Penalty: 0.\n"
        "Your chest is at (0,10). Your home zone is columns 0-9. You are A3 at (18,10). "
        "Health 3/3. Carrying: {'diamond': 1} (capacity 5).\n"
        "Visible resources and enemies within 5 tiles: diamond at (18,10) ready=True."
    )
    assert ZoneGreedy(seed=1, return_units=5).decide("A3", obs_one).command == {
        "command": "mine",
    }


def test_path_step_routes_around_stationary_teammate():
    from riskbench.env.game import Game

    g = Game(CFG.raw, seed=1)
    g.agents["A1"].x, g.agents["A1"].y = 3, 10
    g.agents["A3"].x, g.agents["A3"].y = 2, 10
    step = g._path_step(g.agents["A1"], 0, 10)
    assert step is not None and step != (2, 10)
