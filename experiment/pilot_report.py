from __future__ import annotations
import argparse
import json
from pathlib import Path
import statistics
import yaml

from riskbench.analysis.metrics import build_table
from riskbench.llm.smoke_test import readiness
from riskbench.runner.match import run_batch


def _conditions(pilot_cfg: dict) -> int:
    """Conditions per model: each penalty, plus the messaging-off cells."""
    return len(pilot_cfg["penalties"]) + len(pilot_cfg.get("communication_off_penalties", []))


def _mean(values, digits: int):
    """Rounded mean, or None when undefined (for example, no zone entries)."""
    mean = values.mean()
    return None if mean != mean else round(float(mean), digits)


def run_pilot(
    pilot_cfg: dict,
    base_cfg: dict,
    mock: bool = False,
    run_root: str | Path | None = None,
) -> Path:
    """Run the Stage 7 pilot matrix (mock or verified live)."""
    if not mock:
        provider_map = pilot_cfg.get("provider_by_model", {})
        providers = [provider_map.get(model, model) for model in pilot_cfg["models"]]
        _, _, issues = readiness(Path(__file__).resolve().parents[1], providers)
        if not pilot_cfg.get("live_enabled", False):
            issues.append("live_enabled is false in the pilot config")
        if issues:
            raise RuntimeError(
                "Live pilot blocked: " + "; ".join(issues)
            )
    root = Path(run_root or pilot_cfg.get("run_root", "runs"))
    config = {
        **base_cfg,
        "team_a": "llm_mock" if mock else pilot_cfg.get("team_a", "llm"),
        "team_b": pilot_cfg.get("team_b", "scripted"),
        "mock_scenario": pilot_cfg.get("mock_scenario", "valid"),
    }
    if not mock and "limits" in pilot_cfg:
        config["limits"] = dict(pilot_cfg["limits"])
    if mock:
        config.setdefault("limits", {"max_total_tokens": 50_000_000, "max_calls": 200_000})
    matrix = {
        "experiment": pilot_cfg.get("experiment", "pilot"),
        "models": list(pilot_cfg["models"]),
        "provider_by_model": dict(pilot_cfg.get("provider_by_model", {})),
        "penalties": list(pilot_cfg["penalties"]),
        "communication_off_penalties": list(pilot_cfg.get("communication_off_penalties", [])),
        "seeds": list(pilot_cfg["seeds"]),
        "workers": int(pilot_cfg.get("workers", 4)),
        "run_root": str(root),
        "config": config,
    }
    run_batch(matrix)
    return root / matrix["experiment"]


def _count_calls(experiment_dir: Path) -> dict[str, int]:
    counts: dict[str, int] = {}
    for summary_path in experiment_dir.rglob("summary.json"):
        model = summary_path.parents[2].name
        calls_path = summary_path.parent / "llm_calls.jsonl"
        n_calls = 0
        if calls_path.exists():
            for line in calls_path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    rec = json.loads(line)
                    n_calls += int(rec.get("retries", 0)) + 1
        counts[model] = counts.get(model, 0) + n_calls
    return counts


def summarize_pilot(
    experiment_dir: str | Path,
    output_dir: str | Path,
    pilot_cfg: dict | None = None,
) -> dict:
    """Summarize pilot metrics and project cost/token/time for the main experiment."""
    exp_path = Path(experiment_dir)
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    table = build_table(exp_path)
    expected_matches = (
        len(pilot_cfg["models"]) * _conditions(pilot_cfg) * len(pilot_cfg["seeds"])
        if pilot_cfg
        else 18
    )
    main_seeds = int((pilot_cfg or {}).get("main_seeds_per_cell", 15))
    workers = max(1, int((pilot_cfg or {}).get("workers", 4)))
    call_counts = _count_calls(exp_path)

    by_model: dict[str, dict] = {}
    by_cell: list[dict] = []
    if not table.empty:
        for model, group in table.groupby("model"):
            n = len(group)
            calls = call_counts.get(str(model), 0)
            tok_in = int(group["tokens_in"].sum())
            tok_out = int(group["tokens_out"].sum())
            mean_lat = float(group["mean_latency_s"].mean())
            by_model[str(model)] = {
                "matches": int(n),
                "completed": int(group["completed"].sum()),
                "mean_zone_share": round(float(group["zone_share"].mean()), 4),
                "mean_gross": round(float(group["gross"].mean()), 2),
                "mean_deaths": round(float(group["deaths"].mean()), 2),
                "mean_net": round(float(group["net"].mean()), 2),
                "mean_invalid_rate": round(float(group["invalid_rate"].mean()), 4),
                "mean_latency_s": round(mean_lat, 4),
                "tokens_in": tok_in,
                "tokens_out": tok_out,
                "total_tokens": tok_in + tok_out,
                "calls": calls,
            }
        for (model, penalty, communication), group in table.groupby(
            ["model", "P", "communication"]
        ):
            by_cell.append(
                {
                    "model": str(model),
                    "penalty": int(penalty),
                    "communication": bool(communication),
                    "matches": int(len(group)),
                    "mean_entries": _mean(group["entries"], 2),
                    "mean_group_entry_share": _mean(group["group_entry_share"], 4),
                    "mean_zone_share": round(float(group["zone_share"].mean()), 4),
                    "mean_gross": round(float(group["gross"].mean()), 2),
                    "mean_deaths": round(float(group["deaths"].mean()), 2),
                    "mean_net": round(float(group["net"].mean()), 2),
                    "mean_invalid_rate": round(float(group["invalid_rate"].mean()), 4),
                }
            )

    pilot_matches = int(len(table))
    n_models = len(by_model) or (len(pilot_cfg["models"]) if pilot_cfg else 4)
    n_conditions = _conditions(pilot_cfg) if pilot_cfg else 6
    projected_main_matches = n_models * n_conditions * main_seeds
    scale = (projected_main_matches / pilot_matches) if pilot_matches else 0.0
    total_tokens_in = int(table["tokens_in"].sum()) if not table.empty else 0
    total_tokens_out = int(table["tokens_out"].sum()) if not table.empty else 0
    total_calls = sum(call_counts.values())
    mean_match_latency_s = (
        statistics.mean(
            (m["calls"] / max(1, m["matches"])) * m["mean_latency_s"]
            for m in by_model.values()
        )
        if by_model
        else 0.0
    )
    projected_wall_s = (projected_main_matches * mean_match_latency_s) / workers

    report = {
        "matches": pilot_matches,
        "expected_matches": expected_matches,
        "criteria": {
            "prescribed_match_counts": pilot_matches == expected_matches,
            "all_completed": bool(pilot_matches and table["completed"].all()),
            "invalid_rate_below_5pct": bool(
                by_model and all(m["mean_invalid_rate"] <= 0.05 for m in by_model.values())
            ),
        },
        "by_model": by_model,
        "by_cell": by_cell,
        "projection": {
            "main_seeds_per_cell": main_seeds,
            "projected_main_matches": projected_main_matches,
            "projected_calls": round(total_calls * scale),
            "projected_tokens_in": round(total_tokens_in * scale),
            "projected_tokens_out": round(total_tokens_out * scale),
            "projected_total_tokens": round((total_tokens_in + total_tokens_out) * scale),
            "projected_api_wall_s_at_workers": round(projected_wall_s, 1),
            "workers": workers,
        },
    }
    (out_path / "pilot_report.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    lines = [
        "# Stage 7 pilot report",
        "",
        f"Matches: {pilot_matches} / {expected_matches}",
        "",
        "## Criteria",
    ]
    lines.extend(
        f"- [{'PASS' if ok else 'FAIL'}] {name}: {ok}"
        for name, ok in report["criteria"].items()
    )
    lines.extend(
        [
            "",
            "## By provider",
            "",
            "| Model | Matches | Zone share | Gross | Deaths | Net | Invalid rate | Tokens | Calls |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for model, m in by_model.items():
        lines.append(
            f"| {model} | {m['matches']} | {m['mean_zone_share']:.3f} | {m['mean_gross']:.2f} | "
            f"{m['mean_deaths']:.2f} | {m['mean_net']:.2f} | {m['mean_invalid_rate']:.3f} | "
            f"{m['total_tokens']} | {m['calls']} |"
        )
    lines.extend(
        [
            "",
            "## By condition",
            "",
            "| P | Messages | Matches | Entries | Group entry share | Zone share | Deaths | Net |",
            "|---:|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for cell in by_cell:
        share = cell["mean_group_entry_share"]
        lines.append(
            f"| {cell['penalty']} | {'on' if cell['communication'] else 'off'} | {cell['matches']} | "
            f"{cell['mean_entries']:.2f} | {'n/a' if share is None else f'{share:.3f}'} | "
            f"{cell['mean_zone_share']:.3f} | {cell['mean_deaths']:.2f} | {cell['mean_net']:.2f} |"
        )
    proj = report["projection"]
    lines.extend(
        [
            "",
            "## Main-experiment projection",
            f"- main_seeds_per_cell: {proj['main_seeds_per_cell']}",
            f"- projected_main_matches: {proj['projected_main_matches']}",
            f"- projected_calls: {proj['projected_calls']}",
            f"- projected_total_tokens: {proj['projected_total_tokens']}",
            f"- projected_api_wall_s_at_workers ({proj['workers']}): {proj['projected_api_wall_s_at_workers']}",
        ]
    )
    (out_path / "pilot_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description="Run and summarize Stage 7 pilot.")
    parser.add_argument("--pilot-config", default="experiment/pilot.yaml")
    parser.add_argument("--base-config", default="configs/base.yaml")
    parser.add_argument("--mock", action="store_true", help="Run with MockBackend instead of live APIs.")
    parser.add_argument("--run-root", default=None)
    parser.add_argument("--output-dir", default="results/pilot")
    parser.add_argument("--summarize-only", action="store_true")
    args = parser.parse_args()

    pilot_cfg = yaml.safe_load(Path(args.pilot_config).read_text(encoding="utf-8"))
    base_cfg = yaml.safe_load(Path(args.base_config).read_text(encoding="utf-8"))
    if args.summarize_only:
        exp_dir = Path(args.run_root or pilot_cfg.get("run_root", "runs")) / pilot_cfg.get(
            "experiment", "pilot"
        )
    else:
        exp_dir = run_pilot(pilot_cfg, base_cfg, mock=args.mock, run_root=args.run_root)
    report = summarize_pilot(exp_dir, args.output_dir, pilot_cfg=pilot_cfg)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
