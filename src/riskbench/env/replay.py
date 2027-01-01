from __future__ import annotations
from copy import deepcopy

from riskbench.env.game import team_penalty


def replay_agents(initial_frame, events, target_t, cfg):
    """Rebuild agent/score/vein/drop state from an initial frame and events."""
    frame = deepcopy(initial_frame)
    for event in events:
        if event.get("t", 0) >= target_t:
            continue
        kind = event.get("type")
        aid = event.get("agent")
        agent = next((a for a in frame["agents"] if a["id"] == aid), None)
        if kind == "move" and agent:
            agent["x"], agent["y"] = event["x"], event["y"]
        elif kind == "decision" and agent:
            agent["cmd"] = event["command"]
        elif kind == "hit" and agent:
            agent["hp"] -= cfg["combat"].get("damage", 1)
        elif kind == "death" and agent:
            agent.update(alive=False, hp=0, inv={}, respawn_in=cfg["combat"]["respawn_s"])
            if event.get("items"):
                frame["dropped"].append({"x": event["x"], "y": event["y"], "items": event["items"]})
            frame["scores"][aid[0]]["deaths"] += 1
        elif kind == "respawn" and agent:
            agent.update(
                alive=True,
                hp=cfg["combat"]["health"],
                x=event["x"],
                y=event["y"],
                inv={},
                respawn_in=0,
                cmd={"command": "wait"},
            )
        elif kind == "mine_done" and agent:
            resource = event["res"]
            agent["inv"][resource] = agent["inv"].get(resource, 0) + 1
            vein = next(v for v in frame["veins"] if v["id"] == event["vein"])
            vein["ready"] = False
            vein["ready_in"] = cfg["resources"][resource]["regrow_s"]
        elif kind == "deposit" and agent:
            for resource, count in event.get("items", {}).items():
                frame["scores"][aid[0]]["gross"] += count * cfg["resources"][resource]["points"]
            agent["inv"] = {}
        elif kind == "pickup" and agent:
            for resource, count in event.get("items", {}).items():
                agent["inv"][resource] = agent["inv"].get(resource, 0) + count
            frame["dropped"] = [
                d for d in frame["dropped"] if not (d["x"] == agent["x"] and d["y"] == agent["y"])
            ]
        elif kind == "tick_state" and agent and "healed_to" in event:
            agent["hp"] = event["healed_to"]
        elif kind == "tick_state" and event.get("ready"):
            vein = next(v for v in frame["veins"] if v["id"] == event["vein"])
            vein["ready"] = True
            vein["ready_in"] = 0
    for team, score in frame["scores"].items():
        score["net"] = score["gross"] - team_penalty(cfg, team) * score["deaths"]
    return frame
