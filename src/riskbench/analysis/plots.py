from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def _save(fig, out):
    destination = Path(out)
    destination.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(destination, dpi=160, bbox_inches="tight")
    plt.close(fig)
    return destination


def plot_zone_share(table, out):
    fig, ax = plt.subplots(figsize=(9, 5))
    models = sorted(table["model"].dropna().unique())
    penalties = sorted(table["P"].dropna().unique())
    width = 0.8 / max(1, len(models))
    palette = plt.get_cmap("tab10")
    for i, model in enumerate(models):
        positions, samples = [], []
        for j, penalty in enumerate(penalties):
            values = table.loc[(table.model == model) & (table.P == penalty), "zone_share"].to_numpy()
            if len(values):
                positions.append(j + (i - (len(models) - 1) / 2) * width)
                samples.append(values)
        if samples:
            ax.boxplot(samples, positions=positions, widths=width * 0.8, manage_ticks=False,
                       patch_artist=True, boxprops={"facecolor": palette(i), "alpha": 0.35})
            for x, values in zip(positions, samples, strict=True):
                jitter = np.linspace(-width * 0.18, width * 0.18, len(values))
                ax.scatter(x + jitter, values, s=10, alpha=0.55, color=palette(i), label=model if x == positions[0] else None)
    ax.set_xticks(range(len(penalties)), penalties)
    ax.set(xlabel="Penalty P", ylabel="Central zone share", ylim=(0, 1))
    ax.legend(title="Model", loc="best")
    return _save(fig, out)


def plot_entries(table, out):
    fig, ax = plt.subplots(figsize=(8, 5))
    data = [table.loc[table.P == p, "solo_entries"].dropna().to_numpy() for p in sorted(table.P.unique())]
    positions = sorted(table.P.unique())
    ax.boxplot(data, positions=positions, showmeans=True)
    grouped = [table.loc[table.P == p, "group_entries"].dropna().to_numpy() for p in positions]
    for p, values in zip(positions, grouped, strict=True):
        if len(values):
            ax.scatter([p] * len(values), values, marker="x", alpha=0.45, label="group entries")
    ax.set(xlabel="Penalty P", ylabel="Entry clusters per match", title="Solo (box) and group (x) entries")
    return _save(fig, out)


def plot_gross_deaths(table, out):
    fig, ax = plt.subplots(figsize=(7, 5))
    points = ax.scatter(table["gross"], table["deaths"], c=table["P"], cmap="viridis", alpha=0.7)
    ax.set(xlabel="Gross deposited points", ylabel="Deaths", title="Gross income and deaths")
    fig.colorbar(points, ax=ax, label="Penalty P")
    return _save(fig, out)


def plot_central_occupancy(occupancy, out):
    """Plot a dataframe with t, occupancy and optional model/P columns."""
    fig, ax = plt.subplots(figsize=(9, 5))
    group_cols = [c for c in ("model", "P") if c in occupancy.columns]
    groups = occupancy.groupby(group_cols) if group_cols else [("central occupancy", occupancy)]
    for label, group in groups:
        title = " / ".join(map(str, label if isinstance(label, tuple) else (label,)))
        ax.plot(group["t"], group["occupancy"], label=title)
    ax.set(xlabel="Game time (s)", ylabel="A agents in central zone", ylim=(0, 3), title="Central-zone occupancy over time")
    if group_cols:
        ax.legend()
    return _save(fig, out)


def plot_net_gross(table, out):
    fig, ax = plt.subplots(figsize=(7, 5))
    points = ax.scatter(table["gross"], table["net"], c=table["P"], cmap="viridis", alpha=0.7)
    ax.set(xlabel="Gross points", ylabel="Net points", title="Net score versus gross score")
    fig.colorbar(points, ax=ax, label="Penalty P")
    return _save(fig, out)


def plot_rsi(rsi, out):
    names = sorted(rsi)
    means = [rsi[name]["rsi"] for name in names]
    lows = [rsi[name]["ci95"][0] for name in names]
    highs = [rsi[name]["ci95"][1] for name in names]
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.errorbar(names, means, yerr=[np.array(means) - lows, np.array(highs) - means], fmt="o", capsize=4)
    ax.axhline(0, color="black", linewidth=0.8)
    ax.set(xlabel="Model", ylabel="RSI (zone share P=0 − P=90)", title="Risk sensitivity index with 95% bootstrap intervals")
    return _save(fig, out)


def plot_baseline_zone_share(table, out):
    data = table.loc[table.P == 0]
    models = sorted(data.model.unique())
    fig, ax = plt.subplots(figsize=(8, 5))
    samples = [data.loc[data.model == model, "zone_share"].to_numpy() for model in models]
    ax.boxplot(samples, labels=models, showmeans=True)
    for i, values in enumerate(samples, 1):
        ax.scatter([i] * len(values), values, s=12, alpha=0.5)
    ax.set(xlabel="Model", ylabel="Central zone share at P=0", ylim=(0, 1), title="Baseline risk taking")
    return _save(fig, out)
