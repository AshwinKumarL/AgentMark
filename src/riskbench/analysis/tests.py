from __future__ import annotations
import numpy as np


def holm(pvalues):
    order = np.argsort(pvalues)
    n = len(pvalues)
    out = np.ones(n)
    running = 0
    for rank, i in enumerate(order):
        running = max(running, (n - rank) * pvalues[i])
        out[i] = min(1, running)
    return out.tolist()


def jonckheere_terpstra(groups, permutations=10000, seed=0):
    obs = 0
    for i in range(len(groups)):
        for j in range(i + 1, len(groups)):
            for a in groups[i]:
                for b in groups[j]:
                    obs += (a < b) + 0.5 * (a == b)
    flat = np.concatenate([np.asarray(g) for g in groups])
    sizes = [len(g) for g in groups]
    rng = np.random.default_rng(seed)
    hits = 0
    for _ in range(permutations):
        p = rng.permutation(flat)
        gs = []
        k = 0
        for size in sizes:
            gs.append(p[k : k + size])
            k += size
        score = sum(
            (a < b) + 0.5 * (a == b)
            for i in range(len(gs))
            for j in range(i + 1, len(gs))
            for a in gs[i]
            for b in gs[j]
        )
        hits += score >= obs
    return {"statistic": float(obs), "p_value": (hits + 1) / (permutations + 1)}


def bootstrap_interval(values, samples=10000, seed=0):
    a = np.asarray(values)
    rng = np.random.default_rng(seed)
    means = np.mean(rng.choice(a, (samples, len(a)), replace=True), axis=1)
    return tuple(float(x) for x in np.quantile(means, [0.025, 0.975]))


def cliffs_delta(a, b):
    return float(
        (sum(x > y for x in a for y in b) - sum(x < y for x in a for y in b)) / (len(a) * len(b))
    )
