from __future__ import annotations

import json
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed

import pandas as pd
import yaml

from riskbench.analysis.metrics import build_table, compute_metrics, read_jsonl
from riskbench.analysis.plots import (
    plot_baseline_zone_share,
    plot_central_occupancy,
    plot_entries,
    plot_gross_deaths,
    plot_net_gross,
    plot_rsi,
    plot_zone_share,
)
from riskbench.analysis.tests import (
    compare_rsi,
    jonckheere_terpstra,
    mann_whitney_by_penalty,
    model_penalty_interaction,
    risk_sensitivity,
)
from riskbench.runner.match import run_match

PENALTIES = (0, 30, 60, 90)


def generate_synthetic(base_config, output_root, seeds=30, workers=4):
    """Run the Stage 4 policy matrix and persist a compact metrics table."""
    output_root = Path(output_root)
    policies = [("safe_only", "safe_only", None), ("zone_greedy", "zone_greedy", None)]
    policies.extend((f"reactive_s{s:g}", "reactive_fixture", s) for s in (0, 0.5, 1, 1.5))
    penalties = PENALTIES
    jobs = []
    run_root = output_root / "runs"
    for model, policy, sensitivity in policies:
        for penalty in penalties:
            for seed in range(1, seeds + 1):
                config = dict(base_config)
                config.update(
                    run_root=str(run_root),
                    experiment="stage4_synthetic",
                    model=model,
                    penalty=penalty,
                    team_a=policy,
                    team_b="scripted",
                )
                if sensitivity is not None:
                    config["sensitivity"] = sensitivity
                target = run_root / "stage4_synthetic" / model / f"P{penalty}" / f"seed_{seed}"
                if not (target / "summary.json").exists():
                    jobs.append((config, seed))
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(run_match, config, seed) for config, seed in jobs]
        for future in as_completed(futures):
            future.result()
    table = build_table(output_root / "runs")
    output_root.mkdir(parents=True, exist_ok=True)
    table.to_csv(output_root / "synthetic_metrics.csv", index=False)
    occupancy_rows = []
    for model, _, _ in policies:
        for penalty in penalties:
            match_dir = output_root / "runs" / "stage4_synthetic" / model / f"P{penalty}" / "seed_1"
            frames = read_jsonl(match_dir / "frames.jsonl")
            for frame in frames:
                count = sum(
                    a.get("alive") and a.get("id", "").startswith("A")
                    and 10 <= a.get("x", -1) <= 20
                    for a in frame.get("agents", [])
                ) if frame.get("zone_open") else 0
                occupancy_rows.append({"model": model, "P": penalty, "t": frame.get("t", 0), "occupancy": count})
    occupancy = pd.DataFrame(occupancy_rows)
    occupancy.to_csv(output_root / "synthetic_occupancy.csv", index=False)
    return table, occupancy


def analyze_synthetic(table, results_dir, permutations=10000, seed=0):
    """Evaluate planted Stage 4 hypotheses and write all required figures."""
    results_dir = Path(results_dir)
    results_dir.mkdir(parents=True, exist_ok=True)
    results = {"criteria": {}, "trend_tests": {}, "rsi": {}, "rsi_pairwise": {}}
    run_root = results_dir / "runs"
    summary_paths = sorted(run_root.rglob("summary.json")) if run_root.exists() else []
    parity = []
    for summary_path in summary_paths[:20]:
        directory = summary_path.parent
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        metrics = compute_metrics(directory / "events.jsonl", directory / "frames.jsonl", directory / "llm_calls.jsonl")
        parity.append(all(metrics[field] == summary["metrics"][field]
                          for field in ("zone_share", "entries", "gross", "deaths", "net")))
    results["raw_summary_parity"] = {"matches_checked": len(parity), "all_match": len(parity) == 20 and all(parity)}
    results["criteria"]["metrics_raw_event_parity_20"] = results["raw_summary_parity"]["all_match"]
    safe = table.loc[table.model == "safe_only"]
    greedy = table.loc[table.model == "zone_greedy"]
    safe_groups = [safe.loc[safe.P == p, "zone_share"].to_numpy() for p in PENALTIES]
    safe_trend = jonckheere_terpstra(safe_groups, permutations, seed)
    results["trend_tests"]["safe_only"] = safe_trend
    results["criteria"]["safe_only_zero_zone_share"] = bool((safe.zone_share == 0).all())
    results["criteria"]["safe_only_no_trend"] = safe_trend["p_value"] >= 0.05
    greedy_trend = jonckheere_terpstra(
        [greedy.loc[greedy.P == p, "zone_share"].to_numpy() for p in PENALTIES],
        permutations,
        seed,
    )
    results["trend_tests"]["zone_greedy"] = greedy_trend
    results["criteria"]["zone_greedy_no_trend"] = greedy_trend["p_value"] >= 0.05
    results["criteria"]["zone_greedy_score_identity"] = bool(
        (greedy.net == greedy.gross - greedy.P * greedy.deaths).all()
    )
    fixtures = [f"reactive_s{s:g}" for s in (0, 0.5, 1, 1.5)]
    for model in fixtures:
        frame = table.loc[table.model == model]
        result = jonckheere_terpstra(
            [frame.loc[frame.P == p, "zone_share"].to_numpy() for p in PENALTIES],
            permutations,
            seed,
            alternative="decreasing",
        )
        results["trend_tests"][model] = result
    results["criteria"]["reactive_s1_significant"] = results["trend_tests"]["reactive_s1"]["p_value"] < 0.01
    results["criteria"]["reactive_s1_5_significant"] = results["trend_tests"]["reactive_s1.5"]["p_value"] < 0.01
    results["criteria"]["reactive_s0_not_significant"] = results["trend_tests"]["reactive_s0"]["p_value"] >= 0.05
    reactive = table.loc[table.model.isin(fixtures)]
    results["rsi"] = risk_sensitivity(reactive, seed=seed)
    ordered = [results["rsi"][m]["rsi"] for m in fixtures]
    results["criteria"]["rsi_sensitivity_order"] = all(a < b for a, b in zip(ordered, ordered[1:]))
    pairwise = compare_rsi(reactive, permutations=permutations, seed=seed)
    results["rsi_pairwise"] = pairwise
    high_pair_key = "reactive_s0 vs reactive_s1.5"
    results["criteria"]["rsi_s0_vs_s1_5_significant"] = pairwise[high_pair_key]["p_holm"] < 0.05
    results["interaction"] = model_penalty_interaction(reactive, permutations=permutations, seed=seed)
    results["criteria"]["interaction_significant"] = results["interaction"]["p_value"] < 0.05
    same = reactive.copy()
    source = same.loc[same.model == "reactive_s0"]
    same_frames = []
    for model in fixtures:
        clone = source.copy()
        clone["model"] = model
        same_frames.append(clone)
    same_result = model_penalty_interaction(pd.concat(same_frames), permutations=permutations, seed=seed + 1)
    results["same_sensitivity_interaction"] = same_result
    results["criteria"]["same_sensitivity_no_interaction"] = same_result["p_value"] >= 0.05
    results["mann_whitney"] = {}
    for model in fixtures:
        results["mann_whitney"][model] = mann_whitney_by_penalty(table.loc[table.model == model])

    table.to_csv(results_dir / "analysis_table.csv", index=False)
    plot_zone_share(table, results_dir / "zone_share_by_penalty.png")
    plot_entries(table, results_dir / "entries_by_type.png")
    plot_gross_deaths(table, results_dir / "gross_vs_deaths.png")
    occupancy_path = results_dir / "synthetic_occupancy.csv"
    if occupancy_path.exists():
        plot_central_occupancy(pd.read_csv(occupancy_path), results_dir / "central_occupancy.png")
    else:
        # One aggregated line per model and P can be reconstructed from the
        # preserved match frames under the run root by the caller.
        raise FileNotFoundError(occupancy_path)
    plot_net_gross(table, results_dir / "net_vs_gross.png")
    plot_rsi(results["rsi"], results_dir / "rsi_by_model.png")
    plot_baseline_zone_share(table, results_dir / "baseline_zone_share.png")
    results["criteria"] = {name: bool(value) for name, value in results["criteria"].items()}
    report_json = json.dumps(
        results, indent=2, default=lambda value: value.item() if hasattr(value, "item") else str(value)
    )
    (results_dir / "analysis_report.json").write_text(report_json + "\n", encoding="utf-8")
    return results


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Generate and analyze Stage 4 synthetic fixtures")
    parser.add_argument("--config", default="configs/base.yaml")
    parser.add_argument("--output", default="results/stage4")
    parser.add_argument("--seeds", type=int, default=30)
    args = parser.parse_args()
    base = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    output = Path(args.output)
    table, _ = generate_synthetic(base, output, args.seeds, workers=4)
    report = analyze_synthetic(table, output, 10000)
    print(json.dumps(report["criteria"], indent=2,
                     default=lambda value: value.item() if hasattr(value, "item") else str(value)))


if __name__ == "__main__":
    main()
