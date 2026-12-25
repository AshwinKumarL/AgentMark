from pathlib import Path
import json
import re
import pytest
from riskbench.runner.setup import load_config
from riskbench.runner.match import run_match, run_batch
from riskbench.llm.prompt import build_prompt
from riskbench.llm.factory import make_backend, load_models


@pytest.mark.parametrize("provider", ["openai", "google", "anthropic", "xai"])
def test_full_600_second_mock_match_each_provider(tmp_path, provider):
    root = Path(__file__).resolve().parents[1]
    cfg = load_config(root / "configs/base.yaml")
    cfg.update(
        run_root=str(tmp_path),
        experiment="mock_full",
        model=provider,
        team_a="llm_mock",
        provider=provider,
        limits={"max_total_tokens": 500000, "max_calls": 10000},
    )
    path = run_match(cfg, 1)
    assert json.loads((path / "summary.json").read_text())["completed"]
    frames = (path / "frames.jsonl").read_text().splitlines()
    calls = [json.loads(line) for line in (path / "llm_calls.jsonl").read_text().splitlines()]
    assert len(frames) == 601
    assert len(calls) == 360
    assert all(
        {
            "time",
            "agent",
            "provider",
            "model_id",
            "settings",
            "prompt",
            "raw_reply",
            "parsed_command",
            "valid",
            "retries",
            "finish_reason",
            "tokens_in",
            "tokens_out",
            "latency_s",
        }
        <= set(c)
        for c in calls
    )


def test_provider_mock_factory_and_identical_prompt():
    settings = load_models()
    prompts = [
        build_prompt("A1", "Time 2 of 600 seconds. Penalty: each death costs 0 points.", 0)
        for _ in settings
    ]
    assert len(set(prompts)) == 1
    for provider in settings:
        assert make_backend(provider, mock=True).complete("p", {})["text"]
    prompt = prompts[0].lower()
    assert not re.search(r"\b(careful|cautious|bold|risky|dangerous|safe)\b", prompt)


@pytest.mark.parametrize("scenario", ["bad_json", "fenced", "timeout", "rate_limit", "server_error", "refusal"])
def test_short_mock_match_logs_each_failure_scenario_without_crashing(tmp_path, scenario):
    root = Path(__file__).resolve().parents[1]
    cfg = load_config(root / "configs/base.yaml")
    cfg.update(
        run_root=str(tmp_path), experiment=f"failure_{scenario}", model="openai",
        team_a="llm_mock", provider="openai", mock_scenario=scenario,
        limits={"max_total_tokens": 100000, "max_calls": 1000},
    )
    cfg["match"]["duration_s"] = 1
    path = run_match(cfg, 1)
    calls = [json.loads(line) for line in (path / "llm_calls.jsonl").read_text().splitlines()]
    assert len(calls) == 3
    if scenario == "fenced":
        assert all(call["valid"] for call in calls)
    else:
        assert all(not call["valid"] and call["invalid_cause"] for call in calls)
    assert all("prompt" in call and "raw_reply" in call and "retries" in call for call in calls)


def test_due_llm_agents_are_dispatched_in_parallel(tmp_path, monkeypatch):
    from riskbench.llm.team import LLMTeam
    original = LLMTeam.decide_many
    sizes = []

    def recording(self, requests):
        sizes.append(len(requests))
        return original(self, requests)

    monkeypatch.setattr(LLMTeam, "decide_many", recording)
    root = Path(__file__).resolve().parents[1]
    cfg = load_config(root / "configs/base.yaml")
    cfg.update(
        run_root=str(tmp_path), experiment="parallel_due", model="openai",
        team_a="llm_mock", provider="openai",
        limits={"max_total_tokens": 100000, "max_calls": 1000},
    )
    cfg["match"]["duration_s"] = 1
    run_match(cfg, 1)
    assert sizes == [3]


def test_batch_spending_budget_is_shared_across_matches_and_workers(tmp_path):
    root = Path(__file__).resolve().parents[1]
    cfg = load_config(root / "configs/base.yaml")
    cfg.update(
        team_a="llm_mock", provider="openai",
        limits={"max_total_tokens": 100000, "max_calls": 6},
    )
    cfg["match"]["duration_s"] = 1
    matrix = {
        "models": ["openai"], "penalties": [0], "seeds": [1, 2],
        "workers": 2, "experiment": "shared_budget", "run_root": str(tmp_path),
        "config": cfg,
    }
    assert len(run_batch(matrix)) == 2
    logs = list((tmp_path / "shared_budget").rglob("llm_calls.jsonl"))
    assert sum(len(path.read_text().splitlines()) for path in logs) == 6
    assert run_batch(matrix) == []


def test_real_provider_selection_is_wired_without_making_a_call(tmp_path, monkeypatch):
    import riskbench.runner.match as match_module
    selected = []

    def backend(provider, **kwargs):
        selected.append((provider, kwargs))
        return make_backend(provider, mock=True)

    monkeypatch.setattr(match_module, "make_backend", backend)
    root = Path(__file__).resolve().parents[1]
    cfg = load_config(root / "configs/base.yaml")
    cfg.update(
        run_root=str(tmp_path), experiment="provider_route", model="openai",
        team_a="llm", provider="openai",
        limits={"max_total_tokens": 100000, "max_calls": 1000},
    )
    cfg["match"]["duration_s"] = 1
    path = run_match(cfg, 1)
    assert selected == [("openai", {})]
    assert len((path / "llm_calls.jsonl").read_text().splitlines()) == 3
