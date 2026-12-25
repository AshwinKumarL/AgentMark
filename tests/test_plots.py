import pandas as pd

from riskbench.analysis.plots import (
    plot_baseline_zone_share,
    plot_central_occupancy,
    plot_entries,
    plot_gross_deaths,
    plot_net_gross,
    plot_rsi,
    plot_zone_share,
)


def test_all_stage4_figures_write_readable_pngs(tmp_path):
    table = pd.DataFrame([
        {"model": model, "P": p, "zone_share": 0.7 - i * p / 180,
         "entries": 3, "solo_entries": 1, "group_entries": 1,
         "gross": 100 + i, "deaths": 1 + i, "net": 100 + i - p * (1 + i)}
        for i, model in enumerate(("m0", "m1", "m2", "m3"))
        for p in (0, 10, 30, 90)
    ])
    outputs = [
        plot_zone_share(table, tmp_path / "zone.png"),
        plot_entries(table, tmp_path / "entries.png"),
        plot_gross_deaths(table, tmp_path / "gross-deaths.png"),
        plot_central_occupancy(pd.DataFrame([{"t": 60, "occupancy": 2, "model": "m0", "P": 0}]), tmp_path / "occupancy.png"),
        plot_net_gross(table, tmp_path / "net-gross.png"),
        plot_rsi({m: {"rsi": i / 4, "ci95": [i / 4 - 0.1, i / 4 + 0.1]} for i, m in enumerate(("m0", "m1", "m2", "m3"))}, tmp_path / "rsi.png"),
        plot_baseline_zone_share(table, tmp_path / "baseline.png"),
    ]
    for path in outputs:
        assert path.stat().st_size > 1000
        assert path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
