import pandas as pd
from riskbench.analysis.plots import plot_entries, plot_zone_share


def test_plots_write_files(tmp_path):
    t = pd.DataFrame(
        [
            {"model": "mock", "P": 0, "zone_share": 0.1, "entries": 2},
            {"model": "mock", "P": 90, "zone_share": 0.0, "entries": 0},
        ]
    )
    plot_zone_share(t, tmp_path / "zone.png")
    plot_entries(t, tmp_path / "entries.png")
    assert (tmp_path / "zone.png").stat().st_size > 0
    assert (tmp_path / "entries.png").stat().st_size > 0
