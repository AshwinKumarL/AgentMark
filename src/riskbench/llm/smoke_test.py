"""Run the optional one-match-per-provider Stage 6 live smoke test.

Dry-run is the default. Use --execute-live only after credentials, exact model
IDs, and the configured token/call spending guard have been reviewed.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import time

from dotenv import load_dotenv
import yaml

from riskbench.llm.factory import KEYS, load_models
from riskbench.runner.match import run_batch


def readiness(repo: Path, providers=None):
    """Check keys, model IDs and caps for the given providers (default: all)."""
    load_dotenv(repo / ".env", override=False)
    models = load_models(repo / "configs" / "models.yaml")
    issues = []
    for provider in KEYS if providers is None else providers:
        key_name = KEYS[provider]
        model_id = models[provider].get("model_id", "")
        if not model_id or str(model_id).startswith("<FILL:"):
            issues.append(f"{provider}: exact model_id is not configured")
        if not os.environ.get(key_name):
            issues.append(f"{provider}: {key_name} is unavailable")
    cfg = yaml.safe_load((repo / "configs" / "models.yaml").read_text(encoding="utf-8"))
    limits = cfg.get("limits", {})
    if int(limits.get("max_total_tokens", 0)) <= 0 or int(limits.get("max_calls", 0)) <= 0:
        issues.append("models.yaml must set positive max_total_tokens and max_calls limits")
    return models, limits, issues


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--execute-live",
        action="store_true",
        help="make one paid full match per provider after readiness checks",
    )
    parser.add_argument("--run-root", type=Path)
    args = parser.parse_args(argv)
    repo = Path(__file__).resolve().parents[3]
    models, limits, issues = readiness(repo)
    if issues:
        print("Live smoke is blocked:")
        for issue in issues:
            print(f"- {issue}")
        if args.execute_live:
            return 2
    if not args.execute_live:
        print("Dry run only; no provider calls were made.")
        print(f"Configured token cap: {limits.get('max_total_tokens')}; call cap: {limits.get('max_calls')}")
        return 0
    run_root = args.run_root or repo / "runs" / "stage6_smoke"
    base_cfg = yaml.safe_load((repo / "configs" / "base.yaml").read_text(encoding="utf-8"))
    matrix = {
        "models": list(KEYS),
        "provider_by_model": {provider: provider for provider in KEYS},
        "penalties": [0],
        "seeds": [1],
        "workers": 4,
        "experiment": "one_match_per_provider",
        "run_root": str(run_root),
        "config": {**base_cfg, "team_a": "llm", "team_b": "scripted"},
    }
    start = time.perf_counter()
    runs = run_batch(matrix)
    elapsed = time.perf_counter() - start
    result = {"runs": [], "elapsed_s": elapsed}
    for path in runs:
        call_path = Path(path) / "llm_calls.jsonl"
        calls = [json.loads(line) for line in call_path.read_text(encoding="utf-8").splitlines() if line]
        result["runs"].append(
            {
                "path": str(path),
                "calls": len(calls),
                "tokens_in": sum(int(call.get("tokens_in", 0)) for call in calls),
                "tokens_out": sum(int(call.get("tokens_out", 0)) for call in calls),
                "latency_s": sum(float(call.get("latency_s", 0)) for call in calls),
            }
        )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
