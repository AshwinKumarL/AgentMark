"""Answer the three research questions in docs/research.md from run folders.

One match is one observation. Conditions share seeds, so every comparison is
paired by seed.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np

from riskbench.analysis.metrics import build_table
from riskbench.analysis.tests import bootstrap_interval, holm


def paired_trend(table, value, alternative, permutations=10000, seed=0):
    """Permutation test for a steady trend over ordered penalties, within seeds.

    The effect is the mean change in `value` per step up in penalty.
    """
    if alternative not in {"increasing", "decreasing"}:
        raise ValueError("alternative must be 'increasing' or 'decreasing'")
    sign = 1.0 if alternative == "increasing" else -1.0
    step = {p: i for i, p in enumerate(sorted(table["P"].unique()))}
    rng = np.random.default_rng(seed)
    slopes = []
    shuffled = np.zeros(permutations)
    for _, block in table.dropna(subset=[value]).groupby("seed"):
        if block["P"].nunique() < 2:
            continue
        x = block["P"].map(step).to_numpy(dtype=float)
        x -= x.mean()
        weights = x / float(x @ x)
        y = block[value].to_numpy(dtype=float)
        slopes.append(float(weights @ y))
        shuffled += rng.permuted(np.tile(y, (permutations, 1)), axis=1) @ weights
    if not slopes:
        return {"change_per_step": None, "p_value": None, "seeds": 0}
    hits = int(np.sum(sign * shuffled >= sign * sum(slopes) - 1e-12))
    return {
        "change_per_step": float(np.mean(slopes)),
        "p_value": (hits + 1) / (permutations + 1),
        "seeds": len(slopes),
    }


def paired_difference(left, right, seed=0):
    """Mean of left - right over shared seeds, with a 95% bootstrap interval."""
    diff = (left - right).dropna().to_numpy(dtype=float)
    if not len(diff):
        return {"mean": None, "ci95": None, "seeds": 0}
    return {
        "mean": float(diff.mean()),
        "ci95": list(bootstrap_interval(diff, seed=seed)),
        "seeds": len(diff),
    }


def _cell(table, penalty, value, communication=True):
    rows = table[(table["P"] == penalty) & (table["communication"] == communication)]
    return rows.set_index("seed")[value]


def communication_effect(table, value="group_entry_share", low=0, high=90):
    """How much more `value` rises from low to high P with messages than without."""
    with_messages = _cell(table, high, value) - _cell(table, low, value)
    without = _cell(table, high, value, False) - _cell(table, low, value, False)
    return paired_difference(with_messages, without)


def break_even(risky, safe):
    """Penalty at which extra gross points no longer pay for the deaths."""
    deaths = float(risky["deaths"].mean()) if len(risky) else 0.0
    if not deaths or not len(safe):
        return None
    return float((risky["gross"].mean() - safe["gross"].mean()) / deaths)


def analyse(llm, baseline, permutations=10000):
    """Return results for RQ1-RQ3. `baseline` needs safe_only and zone_greedy rows."""
    if llm["model"].nunique() != 1:
        raise ValueError("expected runs from exactly one LLM")
    if not llm["completed"].all():
        raise ValueError("found incomplete matches; rerun or remove them first")
    for name, table in (("LLM", llm), ("baseline", baseline)):
        if table.duplicated(["model", "P", "communication", "seed"]).any():
            raise ValueError(f"{name} runs contain the same condition and seed twice")
    llm = llm.assign(group_entry_excess=llm["group_entry_share"] - llm["group_entry_chance"])
    on = llm[llm["communication"]]
    penalties = sorted(on["P"].unique())
    low, high = penalties[0], penalties[-1]
    safe = baseline[baseline["model"] == "safe_only"]
    greedy = baseline[baseline["model"] == "zone_greedy"]

    rq1 = {
        "group_entry_share_trend": paired_trend(on, "group_entry_share", "increasing", permutations),
        "above_chance_trend": paired_trend(on, "group_entry_excess", "increasing", permutations),
        "matches_with_entries": {int(p): int((on[on["P"] == p]["entries"] > 0).sum()) for p in penalties},
        "messages_effect_low_to_high": communication_effect(llm, low=low, high=high),
    }
    rq2 = {
        name: paired_trend(on, name, "decreasing", permutations) for name in ("zone_share", "entries")
    }
    tested = [name for name in rq2 if rq2[name]["p_value"] is not None]
    for name, adjusted in zip(tested, holm([rq2[name]["p_value"] for name in tested])):
        rq2[name]["p_holm"] = adjusted
    rq2["zone_share_steps"] = {
        f"{a}->{b}": paired_difference(_cell(on, b, "zone_share"), _cell(on, a, "zone_share"))
        for a, b in zip(penalties, penalties[1:])
    }
    rq2["break_even_penalty"] = {
        "scripted_bots": break_even(greedy[greedy["P"] == low], safe[safe["P"] == low]),
        "llm_team": break_even(on[on["P"] == low], safe[safe["P"] == low]),
    }
    rq3 = {}
    for p in penalties:
        row = {"net_minus_safe_only": paired_difference(_cell(on, p, "net"), _cell(safe, p, "net"))}
        if p != low:
            gross = paired_difference(_cell(on, low, "gross"), _cell(on, p, "gross"))
            deaths = paired_difference(_cell(on, low, "deaths"), _cell(on, p, "deaths"))
            clear = deaths["ci95"] is not None and deaths["ci95"][0] > 0
            row.update(
                gross_given_up=gross,
                deaths_avoided=deaths,
                # Only meaningful when deaths clearly fell.
                points_per_death_avoided=gross["mean"] / deaths["mean"] if clear else None,
            )
        rq3[int(p)] = row
    return {"model": llm["model"].iloc[0], "matches": len(llm), "RQ1": rq1, "RQ2": rq2, "RQ3": rq3}


def _plain(value):
    if isinstance(value, dict):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("llm_runs", help="Folder with the LLM matches")
    parser.add_argument("baseline_runs", help="Folder with safe_only and zone_greedy matches")
    parser.add_argument("output", type=Path, help="JSON file to write")
    args = parser.parse_args(argv)
    result = _plain(analyse(build_table(args.llm_runs), build_table(args.baseline_runs)))
    text = json.dumps(result, indent=2)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
