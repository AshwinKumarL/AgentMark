from __future__ import annotations
import json
from pathlib import Path
from riskbench.env.game import Game, GameConfig
from riskbench.bridge.observe import observe
from riskbench.teams.base import DoNothing, Scripted, SafeOnly, ZoneGreedy, ReactiveFixture
from riskbench.runner.setup import run_match as prepare_match


def run_match(cfg, seed):
    out = prepare_match(cfg, seed)
    game = Game(GameConfig(cfg), seed)
    policy = cfg.get("team_a", "do_nothing")
    team_a = {
        "do_nothing": DoNothing,
        "safe_only": SafeOnly,
        "zone_greedy": ZoneGreedy,
        "reactive_fixture": ReactiveFixture,
    }.get(policy, DoNothing)()
    team_b = Scripted("B", seed) if cfg.get("team_b", "do_nothing") == "scripted" else DoNothing()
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
    from concurrent.futures import ProcessPoolExecutor, as_completed

    jobs = []
    skipped = 0
    for model in matrix["models"]:
        for penalty in matrix["penalties"]:
            for seed in matrix["seeds"]:
                cfg = dict(matrix["config"])
                cfg.update(
                    experiment=matrix.get("experiment", "batch"),
                    model=model,
                    penalty=penalty,
                    run_root=matrix.get("run_root", Path.cwd() / "runs"),
                )
                path = (
                    Path(cfg.get("run_root", Path.cwd() / "runs"))
                    / cfg["experiment"]
                    / str(model)
                    / f"P{penalty}"
                    / f"seed_{seed}"
                )
                if (path / "summary.json").exists():
                    skipped += 1
                else:
                    jobs.append((cfg, seed))
    runs = []
    workers = int(matrix.get("workers", 1))
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(run_match, cfg, seed): (cfg, seed) for cfg, seed in jobs}
        for done, future in enumerate(as_completed(futures), start=1):
            runs.append(future.result())
            print(f"completed {done}/{len(jobs)} (skipped {skipped}): {runs[-1]}")
    return runs
