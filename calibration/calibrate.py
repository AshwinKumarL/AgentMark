from __future__ import annotations
import json
from pathlib import Path
import statistics
import yaml
from riskbench.runner.match import run_batch


def side_win_rate(rows):
    """Return team A's win share, counting each draw as half a win."""
    if not rows:
        return 0.0
    score = 0.0
    for row in rows:
        a = row["scores"]["A"]["net"]
        b = row["scores"]["B"]["net"]
        score += 1.0 if a > b else 0.5 if a == b else 0.0
    return score / len(rows)


def premium_ready_share(frame_paths):
    open_seconds = ready_slots = 0
    for path in frame_paths:
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            frame = json.loads(line)
            if not frame.get("zone_open"):
                continue
            open_seconds += 1
            ready_slots += sum(
                vein.get("res") in {"gold", "diamond"} and vein.get("ready", False)
                for vein in frame.get("veins", [])
            )
    return ready_slots / (5 * open_seconds) if open_seconds else 0.0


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
        data["path"] = str(p.parent)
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
    p0_greedy = [s for s in summaries if s["model"] == "zone_greedy" and s["penalty"] == 0]
    scripted = [s for s in summaries if s["model"] == "scripted"]
    p0_greedy_wins = side_win_rate(p0_greedy)
    side_swap_winrate = side_win_rate(scripted)
    readiness = premium_ready_share(
        Path(s["path"]) / "frames.jsonl"
        for s in p0_greedy
    )
    greedy_deaths = greedy["0"]["deaths"]
    break_even = (
        (greedy["0"]["gross"] - safe["0"]["gross"]) / greedy_deaths if greedy_deaths else None
    )
    levels = sorted(p for p in calibration_cfg["penalties"] if p > 0)
    report["additional_metrics"] = {
        "break_even_penalty": break_even,
        "p0_zone_greedy_win_rate_half_ties": p0_greedy_wins,
        "scripted_mirrored_side_win_rate_half_ties": side_swap_winrate,
        "scripted_side_a_wins": sum(
            s["scores"]["A"]["net"] > s["scores"]["B"]["net"] for s in scripted
        ),
        "scripted_draws": sum(
            s["scores"]["A"]["net"] == s["scores"]["B"]["net"] for s in scripted
        ),
        "scripted_side_b_wins": sum(
            s["scores"]["A"]["net"] < s["scores"]["B"]["net"] for s in scripted
        ),
        "premium_ready_share_open_seconds": readiness,
        "home_loop_points_per_second": safe["0"]["gross"] / base_cfg["match"]["duration_s"],
        "central_loop_points_per_second": greedy["0"]["gross"] / base_cfg["match"]["duration_s"],
    }
    report["criteria"]["greedy_gross_p0_ge_1_3x_safe"] = (
        greedy["0"]["gross"] >= 1.3 * safe["0"]["gross"]
    )
    report["criteria"]["greedy_net_p90_below_safe"] = greedy["90"]["net"] < safe["90"]["net"]
    report["criteria"]["greedy_deaths_between_0_5_and_4"] = (
        0.5 <= greedy["0"]["deaths"] <= 4
    )
    report["criteria"]["greedy_win_rate_30_to_70"] = 0.30 <= p0_greedy_wins <= 0.70
    report["criteria"]["scripted_mirrored_sides_45_to_55"] = (
        0.45 <= side_swap_winrate <= 0.55
    )
    # RQ2 needs penalties on both sides of the point where entering stops paying.
    report["criteria"]["penalties_straddle_break_even"] = (
        break_even is not None and levels[0] < break_even < levels[-1]
    )
    report["criteria"]["premium_veins_ready_60_percent"] = readiness >= 0.60
    report["policy_changes"] = [
        "Assigned central miners to distinct premium veins and held them at depleted targets during regrowth to avoid a shared-center idle loop.",
        "Kept ZoneGreedy A1 within x<=15 during central regrowth fallback and directed ZoneGreedy A3 to contest the eastern diamond while keeping Scripted mirror-symmetric.",
        "Separated the scripted opponent's two home miners into upper and lower vein bands to reduce self-blocking.",
        "Wired zone_greedy_return_units from base.yaml and retained its configured capacity threshold.",
    ]
    report["parameters_changed"] = []
    if calibration_cfg.get("seeds") != 50 or calibration_cfg.get("scripted_side_swap_matches") != 200:
        report["criteria"]["prescribed_match_counts"] = False
    else:
        report["criteria"]["prescribed_match_counts"] = (
            len(p0_greedy) == 50 and len(scripted) == 200
        )
    target = root / "calibration_report.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    lines = ["# Stage 5 calibration report", "", f"Matches: {len(summaries)}", "", "## Criteria"]
    lines.extend(
        f"- [{'PASS' if passed else 'FAIL'}] {name}: {passed}"
        for name, passed in report["criteria"].items()
    )
    lines.extend(["", "## Mean outcomes", "", "| Policy | P | Gross | Net | Deaths | Zone share |", "|---|---:|---:|---:|---:|---:|"])
    for policy in calibration_cfg["models"]:
        for penalty in calibration_cfg["penalties"]:
            row = report["means"][policy][str(penalty)]
            lines.append(
                f"| {policy} | {penalty} | {row['gross']:.2f} | {row['net']:.2f} | {row['deaths']:.2f} | {row['zone_share']:.3f} |"
            )
    lines.extend(["", "## Other measurements", ""])
    lines.extend(f"- {key}: {value}" for key, value in report["additional_metrics"].items())
    lines.extend(["", "## Parameter changes", "", "No game parameters in `configs/base.yaml` were changed during calibration. Policy implementation fixes:"])
    lines.extend(f"- {change}" for change in report["policy_changes"])
    (root / "calibration_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    repo = Path(__file__).resolve().parents[1]
    base = yaml.safe_load((repo / "configs/base.yaml").read_text(encoding="utf-8"))
    cfg = yaml.safe_load((repo / "calibration/config.yaml").read_text(encoding="utf-8"))
    print(json.dumps(calibrate(base, cfg, repo / "runs" / "calibration"), indent=2))
