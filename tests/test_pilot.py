from pathlib import Path
import pytest
import yaml

from experiment.pilot_report import run_pilot, summarize_pilot

ROOT = Path(__file__).resolve().parents[1]


def test_pilot_config_is_one_model_with_messaging_off_cells():
    cfg = yaml.safe_load((ROOT / "experiment" / "pilot.yaml").read_text(encoding="utf-8"))
    assert len(cfg["models"]) == 1
    assert cfg["penalties"] == [0, 30, 60, 90]
    assert cfg["communication_off_penalties"] == [0, 90]
    assert cfg["live_enabled"] is False


def test_live_pilot_refuses_without_credentials(tmp_path, monkeypatch):
    # Never pick up a real key from .env, and never start a batch.
    monkeypatch.setattr("riskbench.llm.smoke_test.load_dotenv", lambda *a, **k: None)
    monkeypatch.setattr("experiment.pilot_report.run_batch", lambda matrix: pytest.fail("ran live"))
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    pilot_cfg = yaml.safe_load((ROOT / "experiment" / "pilot.yaml").read_text(encoding="utf-8"))
    base_cfg = yaml.safe_load((ROOT / "configs" / "base.yaml").read_text(encoding="utf-8"))
    with pytest.raises(RuntimeError, match="Live pilot blocked"):
        run_pilot(pilot_cfg, base_cfg, mock=False, run_root=tmp_path)
    with pytest.raises(RuntimeError, match="GROQ_API_KEY is unavailable$"):
        run_pilot({**pilot_cfg, "live_enabled": True}, base_cfg, mock=False, run_root=tmp_path)


def test_mock_pilot_and_summary_projection(tmp_path):
    base_cfg = yaml.safe_load((ROOT / "configs" / "base.yaml").read_text(encoding="utf-8"))
    base_cfg["match"]["duration_s"] = 10
    pilot_cfg = {
        "experiment": "pilot_test",
        "models": ["openai", "google"],
        "provider_by_model": {"openai": "openai", "google": "google"},
        "penalties": [0, 90],
        "communication_off_penalties": [90],
        "seeds": [1],
        "workers": 2,
        "team_b": "scripted",
        "main_seeds_per_cell": 5,
    }
    exp_dir = run_pilot(pilot_cfg, base_cfg, mock=True, run_root=tmp_path / "runs")
    report = summarize_pilot(exp_dir, tmp_path / "out", pilot_cfg=pilot_cfg)
    assert report["matches"] == 6
    assert report["expected_matches"] == 6
    assert report["criteria"]["prescribed_match_counts"] is True
    assert report["criteria"]["all_completed"] is True
    assert report["criteria"]["invalid_rate_below_5pct"] is True
    assert report["projection"]["projected_main_matches"] == 30
    assert report["projection"]["projected_calls"] > 0
    assert sorted((c["penalty"], c["communication"]) for c in report["by_cell"]) == sorted(
        [(0, True), (90, True), (90, False)] * 2
    )
    assert (tmp_path / "out" / "pilot_report.json").exists()
    assert (tmp_path / "out" / "pilot_report.md").exists()

