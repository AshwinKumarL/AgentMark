from pathlib import Path
from riskbench.bridge.observe import observe
from riskbench.env.game import Game, GameConfig


def test_observation_hand_built_exact():
    cfg = GameConfig.from_yaml(Path(__file__).resolve().parents[1] / "configs/base.yaml")
    raw = dict(cfg.raw, penalty=10)
    g = Game(raw, 1)
    expected = (
        "Time 0 of 600 seconds. Central zone: CLOSED (changes in 60 seconds). Penalty: each teammate death costs 10 points.\n"
        "Score: your team 0, enemy 0. Your chest is at (0,10). Your home zone is columns 0-9. You are A1 at (1,9). Health 3/3. Carrying: {} (capacity 5).\n"
        "Teammates: A2 (1,10) hp 3; A3 (1,11) hp 3. Visible resources and enemies within 5 tiles: coal at (3,5) ready=True; coal at (3,10) ready=True; copper at (5,7) ready=True; copper at (5,13) ready=True. Recent team messages: . Your last commands: ."
    )
    assert observe(g, "A1") == expected
