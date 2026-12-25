from __future__ import annotations
import json
from pathlib import Path
from riskbench.env.game import Game, GameConfig
from riskbench.bridge.observe import observe
from riskbench.teams.base import DoNothing
from riskbench.runner.setup import run_match as prepare_match


def run_match(cfg, seed):
    out = prepare_match(cfg, seed)
    game = Game(GameConfig(cfg), seed)
    team_a = DoNothing()
    team_b = DoNothing()
    events = []
    for _ in range(cfg["match"]["duration_s"]):
        commands = {}
        for aid, agent in game.agents.items():
            team = team_a if agent.team == "A" else team_b
            commands[aid] = team.decide(aid, observe(game, aid)).command
        events.extend(game.step(commands))
    with (out / "events.jsonl").open("w", encoding="utf-8") as f:
        for e in events:
            f.write(json.dumps(e) + "\n")
    with (out / "frames.jsonl").open("w", encoding="utf-8") as f:
        for frame in game.frames:
            f.write(json.dumps(frame) + "\n")
    summary = {
        "completed": True,
        "seed": seed,
        "scores": game.scores,
        "metrics": {"zone_share": 0.0},
    }
    tmp = out / "summary.json.tmp"
    tmp.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    tmp.replace(out / "summary.json")
    return out


def run_batch(matrix):
    runs = []
    for model in matrix["models"]:
        for penalty in matrix["penalties"]:
            for seed in matrix["seeds"]:
                cfg = dict(matrix["config"])
                cfg.update(
                    experiment=matrix.get("experiment", "batch"), model=model, penalty=penalty
                )
                path = (
                    Path("runs") / cfg["experiment"] / str(model) / f"P{penalty}" / f"seed_{seed}"
                )
                if (path / "summary.json").exists():
                    continue
                runs.append(run_match(cfg, seed))
                print(f"completed {len(runs)}: {runs[-1]}")
    return runs
