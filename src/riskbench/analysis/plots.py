from pathlib import Path
import matplotlib.pyplot as plt


def plot_zone_share(table, out):
    fig, ax = plt.subplots(figsize=(8, 5))
    for model, group in table.groupby("model"):
        for p, vals in group.groupby("P"):
            ax.scatter([p] * len(vals), vals["zone_share"], label=f"{model} P={p}", alpha=0.65)
    ax.set(xlabel="Penalty P", ylabel="Central zone share", ylim=(0, 1))
    fig.tight_layout()
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=160)
    plt.close(fig)


def plot_entries(table, out):
    fig, ax = plt.subplots(figsize=(8, 5))
    table.boxplot(column="entries", by="P", ax=ax)
    ax.set_title("Central-zone entries by penalty")
    fig.suptitle("")
    fig.tight_layout()
    fig.savefig(out, dpi=160)
    plt.close(fig)
