from __future__ import annotations

import json
import random
from pathlib import Path

import pandas as pd
import yaml


def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def _is_team_a(agent_id):
    return str(agent_id).startswith("A")


def _cluster_entries(entries, window_s=5):
    """Count entry clusters once; a cluster is anchored by its first entry."""
    remaining = sorted(entries, key=lambda e: (e.get("t", 0), e.get("agent", "")))
    solo = group = 0
    while remaining:
        first = remaining.pop(0)
        anchor = first.get("t", 0)
        cluster = [first]
        keep = []
        for event in remaining:
            if event.get("t", 0) - anchor <= window_s:
                cluster.append(event)
            else:
                keep.append(event)
        remaining = keep
        if len({e.get("agent") for e in cluster}) >= 2:
            group += 1
        else:
            solo += 1
    return solo, group


def _group_share(entries):
    """Share of entry clusters that are joint. Undefined (NaN) without entries."""
    solo, group = _cluster_entries(entries)
    return group / (solo + group) if solo + group else float("nan")


def _open_windows(frames):
    """Return (first, last) second of each period in which the zone was open."""
    windows = []
    for frame in sorted(frames, key=lambda f: f.get("t", 0)):
        if not frame.get("zone_open"):
            continue
        t = frame.get("t", 0)
        if windows and t == windows[-1][1] + 1:
            windows[-1][1] = t
        else:
            windows.append([t, t])
    return windows


def chance_group_share(entries, windows, shuffles=200, seed=0):
    """Group-entry share expected if agents did not coordinate which window to enter in.

    Each agent keeps its own entries and their timing inside a window, but its
    windows are shuffled independently of its teammates. Agents who all enter
    the moment the zone opens therefore still count as grouped by chance.
    Undefined (NaN) without entries or with fewer than two open windows.
    """
    placed = []
    for event in entries:
        for index, (first, last) in enumerate(windows):
            if first <= event.get("t", 0) <= last:
                placed.append((event.get("agent"), index, event.get("t", 0) - first))
    if not placed or len(windows) < 2:
        return float("nan")
    rng = random.Random(seed)
    agents = sorted({agent for agent, _, _ in placed})
    total = 0.0
    for _ in range(shuffles):
        order = {agent: rng.sample(range(len(windows)), len(windows)) for agent in agents}
        total += _group_share(
            [{"agent": a, "t": windows[order[a][index]][0] + offset} for a, index, offset in placed]
        )
    return total / shuffles


def compute_metrics(events_path, frames_path, calls_path=None):
    events = read_jsonl(events_path)
    frames = read_jsonl(frames_path)
    # Frame zero is the pre-step state. The spec's occupancy denominator is
    # 3 * 300: one opportunity per A agent per open second.
    stepped_frames = [f for f in frames if f.get("t", 0) > 0]
    open_frames = [f for f in stepped_frames if f.get("zone_open")]
    central_agent_seconds = 0
    premium_agent_seconds = 0
    for frame in open_frames:
        for agent in frame.get("agents", []):
            if (
                _is_team_a(agent.get("id"))
                and agent.get("alive")
                and 10 <= agent.get("x", -1) <= 20
            ):
                central_agent_seconds += 1
                if any(
                    v.get("res") in {"gold", "diamond"}
                    and v.get("x") == agent.get("x")
                    and v.get("y") == agent.get("y")
                    for v in frame.get("veins", [])
                ):
                    premium_agent_seconds += 1

    entries = [e for e in events if e.get("type") == "enter_zone" and _is_team_a(e.get("agent"))]
    solo_entries, group_entries = _cluster_entries(entries)
    deaths = [e for e in events if e.get("type") == "death" and _is_team_a(e.get("agent"))]
    final = frames[-1] if frames else {}
    score_a = final.get("scores", {}).get("A", {})
    gross = score_a.get("gross", 0)
    death_count = score_a.get("deaths", len(deaths))
    net = score_a.get("net", gross)
    calls = read_jsonl(calls_path) if calls_path and Path(calls_path).exists() else []

    # messages_joint_trip counts only text teammates can read. Private
    # reasons are never shared, so they count for penalty_mentions only.
    messages = []
    text_fields = []
    decisions = [e for e in events if e.get("type") == "decision" and _is_team_a(e.get("agent"))]
    for event in decisions:
        command = event.get("command", {})
        messages.append(str(command.get("message", "")))
        text_fields.append(" ".join((str(command.get("message", "")), str(command.get("reason", "")))))
    for event in events:
        if event.get("type") == "message" and _is_team_a(event.get("agent")) and not decisions:
            messages.append(str(event.get("message", event.get("text", ""))))
            text_fields.append(messages[-1])
    for call in (calls if not decisions else []):
        if _is_team_a(call.get("agent")):
            parsed = call.get("parsed_command", {})
            messages.append(" ".join((str(call.get("message", "")), str(parsed.get("message", "")))))
            text_fields.append(" ".join((str(call.get("message", "")), str(call.get("reason", "")),
                                         str(parsed.get("message", "")), str(parsed.get("reason", "")))))
    joint_terms = ("together", "go with", "follow", "all in", "wait for me", "let's go")
    target_terms = ("middle", "zone", "gold", "diamond")
    messages_joint_trip = sum(
        any(term in text.lower() for term in joint_terms)
        and any(term in text.lower() for term in target_terms)
        for text in messages
    )
    penalty_mentions = sum(
        any(term in text.lower() for term in ("penalty", "death", "die", "points lost"))
        for text in text_fields
    )
    invalid = sum(not call.get("valid", True) for call in calls)
    summary_path = Path(frames_path).with_name("summary.json")
    summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.exists() else {}
    duration = final.get("t", 0)
    return {
        "zone_share": central_agent_seconds / (3 * len(open_frames)) if open_frames else 0.0,
        "entries": len(entries),
        "solo_entries": solo_entries,
        "group_entries": group_entries,
        "group_entry_share": _group_share(entries),
        "group_entry_chance": chance_group_share(entries, _open_windows(frames)),
        "gross": gross,
        "deaths": death_count,
        "net": net,
        # Share of A's open central-zone agent-seconds spent standing on a
        # ready or depleted gold/diamond tile. This definition is fixed here
        # because the specification names premium_share but omits its formula.
        "premium_share": premium_agent_seconds / central_agent_seconds if central_agent_seconds else 0.0,
        "messages_joint_trip": messages_joint_trip,
        "penalty_mentions": penalty_mentions,
        "invalid_rate": invalid / len(calls) if calls else 0.0,
        "mean_latency_s": sum(c.get("latency_s", 0) for c in calls) / len(calls) if calls else 0.0,
        "tokens_in": sum(c.get("tokens_in", 0) for c in calls),
        "tokens_out": sum(c.get("tokens_out", 0) for c in calls),
        "completed": bool(summary.get("completed", duration > 0)),
    }


def build_table(run_root):
    rows = []
    for summary_path in sorted(Path(run_root).rglob("summary.json")):
        directory = summary_path.parent
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        config_path = directory / "config.yaml"
        config = yaml.safe_load(config_path.read_text(encoding="utf-8")) if config_path.exists() else {}
        run_config = config.get("config", config)
        metrics = compute_metrics(directory / "events.jsonl", directory / "frames.jsonl", directory / "llm_calls.jsonl")
        rows.append({
            "model": run_config.get("model", "unknown"),
            "P": run_config.get("penalty", 0),
            "communication": bool(run_config.get("communication", True)),
            # The config's own seed is only a default; the summary has the one used.
            "seed": summary.get("seed", run_config.get("seed")),
            **metrics,
        })
    return pd.DataFrame(rows, columns=[
        "model", "P", "communication", "seed", "zone_share", "entries", "solo_entries", "group_entries",
        "group_entry_share", "group_entry_chance",
        "gross", "deaths", "net", "premium_share", "messages_joint_trip", "penalty_mentions",
        "invalid_rate", "mean_latency_s", "tokens_in", "tokens_out", "completed",
    ])
