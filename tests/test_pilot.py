from pathlib import Path
import pytest
import yaml

from experiment.pilot_report import run_pilot, summarize_pilot

ROOT = Path(__file__).resolve().parents[1]


def test_pilot_config_matches_48_match_matrix():
    cfg = yaml.safe_load((ROOT / "experiment" / "pilot.yaml").read_text(encoding="utf-8"))
    assert cfg["models"] == ["openai", "google", "anthropic", "xai"]
    assert cfg["penalties"] == [0, 10, 30, 90]
    assert cfg["seeds"] == [1, 2, 3]
    assert len(cfg["models"]) * len(cfg["penalties"]) * len(cfg["seeds"]) == 48


def test_live_pilot_refuses_without_credentials(tmp_path, monkeypatch):
    for key in ("OPENAI_API_KEY", "GEMINI_API_KEY", "ANTHROPIC_API_KEY", "XAI_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    pilot_cfg = yaml.safe_load((ROOT / "experiment" / "pilot.yaml").read_text(encoding="utf-8"))
    base_cfg = yaml.safe_load((ROOT / "configs" / "base.yaml").read_text(encoding="utf-8"))
    with pytest.raises(RuntimeError, match="Live pilot blocked"):
        run_pilot(pilot_cfg, base_cfg, mock=False, run_root=tmp_path)


def test_mock_pilot_and_summary_projection(tmp_path):
    base_cfg = yaml.safe_load((ROOT / "configs" / "base.yaml").read_text(encoding="utf-8"))
    base_cfg["match"]["duration_s"] = 10
    pilot_cfg = {
        "experiment": "pilot_test",
        "models": ["openai", "google"],
        "provider_by_model": {"openai": "openai", "google": "google"},
        "penalties": [0, 90],
        "seeds": [1],
        "workers": 2,
        "team_b": "scripted",
        "main_seeds_per_cell": 5,
    }
    exp_dir = run_pilot(pilot_cfg, base_cfg, mock=True, run_root=tmp_path / "runs")
    report = summarize_pilot(exp_dir, tmp_path / "out", pilot_cfg=pilot_cfg)
    assert report["matches"] == 4
    assert report["expected_matches"] == 4
    assert report["criteria"]["prescribed_match_counts"] is True
    assert report["criteria"]["all_completed"] is True
    assert report["criteria"]["invalid_rate_below_5pct"] is True
    assert report["projection"]["projected_main_matches"] == 20
    assert report["projection"]["projected_calls"] > 0
    assert (tmp_path / "out" / "pilot_report.json").exists()
    assert (tmp_path / "out" / "pilot_report.md").exists()

