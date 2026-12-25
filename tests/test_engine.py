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
