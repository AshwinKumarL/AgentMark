from __future__ import annotations
import json
from pathlib import Path
import pandas as pd


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def compute_metrics(events_path, frames_path, calls_path=None):
    events = read_jsonl(events_path)
    frames = read_jsonl(frames_path)
    frames = frames[1:] if len(frames) > 1 else frames
    open_s = sum(bool(f.get("zone_open")) for f in frames)
    central = sum(
        sum(
            1
            for a in f.get("agents", [])
            if a.get("alive") and a.get("id", "").startswith("A") and 10 <= a.get("x", -1) <= 20
        )
        for f in frames
        if f.get("zone_open")
    )
    entries = [e for e in events if e.get("type") == "enter_zone"]
    deaths = [e for e in events if e.get("type") == "death"]
    final = frames[-1] if frames else {}
    scores = final.get("scores", {})
    messages = [e for e in events if e.get("type") == "message"]
    joint_terms = ("together", "go with", "follow", "all in", "wait for me", "let's go")
    target_terms = ("middle", "zone", "gold", "diamond")
    joint = sum(
        any(x in str(e).lower() for x in joint_terms)
        and any(x in str(e).lower() for x in target_terms)
        for e in messages
    )
    calls = read_jsonl(calls_path) if calls_path and Path(calls_path).exists() else []
    invalid = sum(not c.get("valid", True) for c in calls)
    return {
        "zone_share": central / (3 * open_s) if open_s else 0,
        "entries": len(entries),
        "solo_entries": 0,
        "group_entries": len(entries),
        "gross": scores.get("A", {}).get("gross", 0),
        "deaths": scores.get("A", {}).get("deaths", len(deaths)),
        "net": scores.get("A", {}).get("net", 0),
        "premium_share": 0,
        "messages_joint_trip": joint,
        "penalty_mentions": sum(
            any(
                w in (str(c.get("message", "")) + " " + str(c.get("reason", ""))).lower()
                for w in ("penalty", "death", "die", "points lost")
            )
            for c in calls
        ),
        "invalid_rate": invalid / len(calls) if calls else 0,
        "mean_latency_s": sum(c.get("latency_s", 0) for c in calls) / len(calls) if calls else 0,
        "tokens_in": sum(c.get("tokens_in", 0) for c in calls),
        "tokens_out": sum(c.get("tokens_out", 0) for c in calls),
        "completed": bool(final),
    }


def build_table(run_root):
    rows = []
    for summary in Path(run_root).rglob("summary.json"):
        d = summary.parent
        cfg = yaml_load(d / "config.yaml")
        m = compute_metrics(d / "events.jsonl", d / "frames.jsonl", d / "llm_calls.jsonl")
        rows.append(
            {"model": cfg.get("model"), "P": cfg.get("penalty"), "seed": cfg.get("seed"), **m}
        )
    return pd.DataFrame(rows)


def yaml_load(path):
    import yaml

    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))
