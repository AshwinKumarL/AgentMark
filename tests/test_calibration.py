import json

from calibration.calibrate import premium_ready_share, side_win_rate


def test_side_win_rate_counts_draws_as_half():
    rows = [
        {"scores": {"A": {"net": 2}, "B": {"net": 1}}},
        {"scores": {"A": {"net": 1}, "B": {"net": 1}}},
        {"scores": {"A": {"net": 0}, "B": {"net": 3}}},
    ]
    assert side_win_rate(rows) == 0.5


def test_premium_readiness_uses_five_vein_slots_per_open_second(tmp_path):
    frames = [
        {
            "zone_open": True,
            "veins": [
                {"res": "gold", "ready": True},
                {"res": "gold", "ready": True},
                {"res": "diamond", "ready": True},
                {"res": "gold", "ready": False},
                {"res": "diamond", "ready": False},
            ],
        },
        {
            "zone_open": True,
            "veins": [
                {"res": "gold", "ready": True},
                {"res": "gold", "ready": False},
                {"res": "diamond", "ready": False},
                {"res": "gold", "ready": False},
                {"res": "diamond", "ready": False},
            ],
        },
        {"zone_open": False, "veins": []},
    ]
    path = tmp_path / "frames.jsonl"
    path.write_text("\n".join(json.dumps(frame) for frame in frames), encoding="utf-8")
    assert premium_ready_share([path]) == 0.4
