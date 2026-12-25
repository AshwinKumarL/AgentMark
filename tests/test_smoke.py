import pytest
from riskbench.runner.setup import load_config


def test_smoke():
    assert 1 + 1 == 2


def test_fractional_duration_rejected(tmp_path):
    cfg = tmp_path / "bad.yaml"
    cfg.write_text("resources:\n  iron: {regrow_s: 2.5}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="whole number of seconds"):
        load_config(cfg)
