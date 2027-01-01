from riskbench.runner.match import run_batch


def test_batch_resumes_completed_matches(tmp_path):
    matrix = {
        "models": ["scripted"],
        "penalties": [0],
        "seeds": [1, 2],
        "workers": 2,
        "experiment": "resume",
        "run_root": str(tmp_path),
        "config": {
            "match": {"duration_s": 1},
            "map": {
                "width": 31,
                "height": 21,
                "team_size": 3,
                "vision_radius": 5,
                "central_zone": {"min_x": 10, "max_x": 20},
                "home_zone_a": {"min_x": 0, "max_x": 9},
                "home_zone_b": {"min_x": 21, "max_x": 30},
                "zone_closed_s": 60,
                "zone_open_s": 60,
                "warning_s": 10,
                "spawns_a": [[1, 9], [1, 10], [1, 11]],
                "chest_a": [0, 10],
                "chest_b": [30, 10],
            },
            "combat": {
                "health": 3,
                "attack_cooldown_s": 2,
                "respawn_s": 15,
                "capacity": 5,
                "deposit_radius": 1,
                "decision_interval_s": 5,
            },
            "resources": {"coal": {"points": 3, "mining_s": 2, "regrow_s": 2, "veins_a": [[3, 5]]}},
            "penalty": 0,
            "team_a": "scripted",
            "team_b": "scripted",
        },
    }
    first = run_batch(matrix)
    assert len(first) == 2
    second = run_batch(matrix)
    assert len(second) == 0
    incomplete = tmp_path / "resume" / "scripted" / "P0" / "seed_3"
    incomplete.mkdir(parents=True)
    (incomplete / "frames.jsonl").write_text("partial\n", encoding="utf-8")
    matrix["seeds"] = [1, 2, 3]
    third = run_batch(matrix)
    assert len(third) == 1
    assert (incomplete / "summary.json").exists()
    for seed in (1, 2, 3):
        folder = tmp_path / "resume" / "scripted" / "P0" / f"seed_{seed}"
        assert {p.name for p in folder.iterdir()} >= {
            "config.yaml",
            "events.jsonl",
            "frames.jsonl",
            "llm_calls.jsonl",
            "summary.json",
        }
