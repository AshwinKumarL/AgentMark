from __future__ import annotations
import json
from pathlib import Path
from riskbench.env.game import Game, GameConfig
from riskbench.bridge.observe import observe
from riskbench.teams.base import DoNothing, Scripted, SafeOnly, ZoneGreedy, ReactiveFixture
from riskbench.runner.setup import run_match as prepare_match
from riskbench.bridge.triggers import decision_due, MessageQueue, triggered_for_agent
from riskbench.llm.backends.mock import MockBackend
from riskbench.llm.team import LLMTeam, Limits
from riskbench.llm.prompt import build_prompt
from riskbench.llm.factory import load_models, make_backend
import re


def run_match(cfg, seed, spending_state=None, spending_lock=None, observer=None):
    out = prepare_match(cfg, seed, write_summary=False)
    game = Game(GameConfig(cfg), seed)
    policy = cfg.get("team_a", "do_nothing")
    if policy == "scripted":
        team_a = Scripted("A", seed)
    elif policy == "reactive_fixture":
        team_a = ReactiveFixture(cfg.get("penalty", 0), cfg.get("sensitivity", 0), seed)
    else:
        if policy in {"do_nothing", "llm", "llm_mock"}:
            team_a = DoNothing()
        elif policy == "zone_greedy":
            return_units = cfg.get("policies", {}).get("zone_greedy_return_units", 5)
            team_a = ZoneGreedy(seed=seed, return_units=return_units)
        else:
            team_a = {"safe_only": SafeOnly}.get(policy, DoNothing)(seed=seed)
    team_b = Scripted("B", seed) if cfg.get("team_b", "do_nothing") == "scripted" else DoNothing()
    llm_team = None
    if policy in {"llm", "llm_mock"}:
        provider = cfg["provider"]
        model_config = load_models()[provider]
        settings = {key: value for key, value in model_config.items() if key != "model_id"}
        settings["model_id"] = model_config["model_id"]
        from yaml import safe_load

        model_root = Path(__file__).resolve().parents[3] / "configs" / "models.yaml"
        limits_cfg = cfg.get("limits", safe_load(model_root.read_text(encoding="utf-8"))["limits"])
        backend = (
            MockBackend(cfg.get("mock_scenario", "valid"))
            if policy == "llm_mock"
            else make_backend(provider)
        )
        llm_team = LLMTeam(
            backend,
            provider,
            settings,
            Limits(limits_cfg["max_total_tokens"], limits_cfg["max_calls"]),
            concurrency=cfg.get("provider_concurrency", 3),
            spending_state=spending_state,
            spending_lock=spending_lock,
        )
    events = []
    last_decision = {}
    seen_enemies = {aid: set() for aid in game.agents}
    interval = cfg.get("combat", {}).get("decision_interval_s", 5)
    message_queues = {"A": MessageQueue(10), "B": MessageQueue(10)}
    history = {aid: [] for aid in game.agents}
    seen_calls = 0
    if observer is not None:
        try:
            observer.on_start(cfg, game.frames[0])
        except Exception:
            pass
    for _ in range(cfg["match"]["duration_s"]):
        commands = {}
        pending = {}
        llm_requests = []
        llm_agent_ids = []
        for aid, agent in game.agents.items():
            if not agent.alive:
                continue
            obs = observe(game, aid, message_queues[agent.team].messages, history[aid])
            visible = set(re.findall(r"enemy ([AB]\d) at", obs))
            triggered = triggered_for_agent(aid, game.events, seen_enemies[aid], visible)
            seen_enemies[aid].update(visible)
            if decision_due(
                game.t, interval, last_decision.get(aid), triggered
            ):
                if agent.team == "A" and llm_team is not None:
                    llm_requests.append({
                        "agent_id": aid,
                        "observation": obs,
                        "prompt": build_prompt(aid, obs, game.penalty),
                        "width": game.map["width"],
                        "height": game.map["height"],
                        "agent_ids": game.agents,
                    })
                    llm_agent_ids.append(aid)
                else:
                    team = team_a if agent.team == "A" else team_b
                    pending[aid] = team.decide(aid, obs).command
                last_decision[aid] = game.t
        if llm_requests:
            pending.update(zip(llm_agent_ids, llm_team.decide_many(llm_requests)))
        for aid, command in pending.items():
            commands[aid] = command
            if command.get("message"):
                team_id = game.agents[aid].team
                command["message"] = message_queues[team_id].publish(
                    aid, command["message"], game.t
                )
            history[aid].append(command.get("command", "wait"))
            history[aid] = history[aid][-5:]
        step_events = game.step(commands)
        new_messages = message_queues["A"].events + message_queues["B"].events
        step_messages = [e for e in new_messages if e["t"] == game.t - 1]
        if step_messages:
            game.events.extend(step_messages)
            game.frames[-1]["events"].extend(step_messages)
            step_events.extend(step_messages)
        events.extend(step_events)
        if observer is not None:
            try:
                all_calls = llm_team.calls if llm_team else []
                new_calls = all_calls[seen_calls:]
                seen_calls = len(all_calls)
                observer.on_step(game.frames[-1], new_calls)
            except Exception:
                pass
    with (out / "events.jsonl").open("w", encoding="utf-8") as f:
        for e in events:
            f.write(json.dumps(e) + "\n")
    with (out / "frames.jsonl").open("w", encoding="utf-8") as f:
        for frame in game.frames:
            f.write(json.dumps(frame) + "\n")
    with (out / "llm_calls.jsonl").open("w", encoding="utf-8") as f:
        for record in llm_team.calls if llm_team else []:
            f.write(json.dumps(record) + "\n")
    open_frames = [frame for frame in game.frames[1:] if frame["zone_open"]]
    central_agent_seconds = sum(
        1
        for frame in open_frames
        for agent in frame["agents"]
        if agent["alive"] and agent["id"].startswith("A") and 10 <= agent["x"] <= 20
    )
    open_seconds = len(open_frames)
    summary = {
        "completed": True,
        "seed": seed,
        "scores": game.scores,
        "metrics": {
            "zone_share": central_agent_seconds / (3 * open_seconds) if open_seconds else 0.0,
            "entries": sum(
                event["type"] == "enter_zone" and event.get("agent", "").startswith("A")
                for event in events
            ),
            "deaths": game.scores["A"]["deaths"],
            "gross": game.scores["A"]["gross"],
            "net": game.scores["A"]["net"],
        },
    }
    tmp = out / "summary.json.tmp"
    tmp.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    tmp.replace(out / "summary.json")
    if observer is not None:
        try:
            observer.on_complete(summary)
        except Exception:
            pass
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
                provider_map = matrix.get("provider_by_model", {})
                if cfg.get("team_a") in {"llm", "llm_mock"} and model in provider_map:
                    cfg["provider"] = provider_map[model]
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
    llm_batch = any(cfg.get("team_a") in {"llm", "llm_mock"} for cfg, _ in jobs)
    manager = None
    shared_state = shared_lock = None
    if llm_batch:
        from multiprocessing import Manager
        manager = Manager()
        shared_state = manager.dict(calls=0, tokens=0)
        shared_lock = manager.RLock()
        # Include prior calls on resume so restarting cannot reset the experiment cap.
        experiment_root = Path(matrix.get("run_root", Path.cwd() / "runs")) / matrix.get(
            "experiment", "batch"
        )
        for log_path in experiment_root.rglob("llm_calls.jsonl"):
            try:
                for line in log_path.read_text(encoding="utf-8").splitlines():
                    if line.strip():
                        record = json.loads(line)
                        shared_state["calls"] += int(record.get("retries", 0)) + 1
                        shared_state["tokens"] += int(record.get("tokens_in", 0)) + int(
                            record.get("tokens_out", 0)
                        )
            except (OSError, ValueError, TypeError):
                continue
    try:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            futures = {
                pool.submit(run_match, cfg, seed, shared_state, shared_lock): (cfg, seed)
                for cfg, seed in jobs
            }
            for done, future in enumerate(as_completed(futures), start=1):
                runs.append(future.result())
                print(f"completed {done}/{len(jobs)} (skipped {skipped}): {runs[-1]}")
    finally:
        if manager is not None:
            manager.shutdown()
    return runs

