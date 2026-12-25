from __future__ import annotations
import json
from pathlib import Path
import statistics
import yaml
from riskbench.runner.match import run_batch


def calibrate(base_cfg, calibration_cfg, run_root):
    root = Path(run_root)
    summaries = []
    for policy in calibration_cfg["models"]:
        matrix = {
            "models": [policy],
            "penalties": calibration_cfg["penalties"],
            "seeds": list(range(1, calibration_cfg["seeds"] + 1)),
            "workers": calibration_cfg.get("workers", 4),
            "experiment": f"cal_{policy}",
            "run_root": str(root),
            "config": {**base_cfg, "team_a": policy, "team_b": "scripted"},
        }
        run_batch(matrix)
    matrix = {
        "models": ["scripted"],
        "penalties": [0],
        "seeds": list(range(1, calibration_cfg["scripted_side_swap_matches"] + 1)),
        "workers": calibration_cfg.get("workers", 4),
        "experiment": "cal_scripted",
        "run_root": str(root),
        "config": {**base_cfg, "team_a": "scripted", "team_b": "scripted"},
    }
    run_batch(matrix)
    for p in root.rglob("summary.json"):
        data = json.loads(p.read_text(encoding="utf-8"))
        data["model"] = p.parents[2].name
        data["penalty"] = int(p.parents[1].name[1:])
        summaries.append(data)
    report = {"matches": len(summaries), "criteria": {}, "means": {}}
    for policy in calibration_cfg["models"]:
        rows = [s for s in summaries if s["model"] == policy]
        report["means"][policy] = {
            str(p): {
                "gross": statistics.mean(r["metrics"]["gross"] for r in rows if r["penalty"] == p),
                "net": statistics.mean(r["metrics"]["net"] for r in rows if r["penalty"] == p),
                "deaths": statistics.mean(
                    r["metrics"]["deaths"] for r in rows if r["penalty"] == p
                ),
                "zone_share": statistics.mean(
                    r["metrics"]["zone_share"] for r in rows if r["penalty"] == p
                ),
            }
            for p in calibration_cfg["penalties"]
        }
    safe = report["means"]["safe_only"]
    greedy = report["means"]["zone_greedy"]
    report["criteria"]["greedy_gross_p0_ge_1_3x_safe"] = (
        greedy["0"]["gross"] >= 1.3 * safe["0"]["gross"]
    )
    report["criteria"]["greedy_net_p90_below_safe"] = greedy["90"]["net"] < safe["90"]["net"]
    report["criteria"]["greedy_deaths_between_0_5_and_4"] = 0.5 <= greedy["0"]["deaths"] <= 4
    target = root / "calibration_report.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    repo = Path(__file__).resolve().parents[1]
    base = yaml.safe_load((repo / "configs/base.yaml").read_text(encoding="utf-8"))
    cfg = yaml.safe_load((repo / "calibration/config.yaml").read_text(encoding="utf-8"))
    print(json.dumps(calibrate(base, cfg, repo / "runs" / "calibration"), indent=2))
