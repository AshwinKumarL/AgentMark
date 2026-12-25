from __future__ import annotations

from itertools import combinations

import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu


def holm(pvalues):
    values = np.asarray(pvalues, dtype=float)
    if values.ndim != 1 or np.any((values < 0) | (values > 1)):
        raise ValueError("p-values must be a one-dimensional sequence in [0, 1]")
    order = np.argsort(values)
    adjusted = np.ones(len(values), dtype=float)
    running = 0.0
    for rank, index in enumerate(order):
        running = max(running, (len(values) - rank) * values[index])
        adjusted[index] = min(1.0, running)
    return adjusted.tolist()


def jonckheere_terpstra(groups, permutations=10000, seed=0, alternative="increasing"):
    if not groups or any(len(group) == 0 for group in groups):
        raise ValueError("each ordered group must contain at least one value")
    if alternative not in {"increasing", "decreasing"}:
        raise ValueError("alternative must be 'increasing' or 'decreasing'")
    arrays = [np.asarray(group, dtype=float) for group in groups]
    direction = -1.0 if alternative == "decreasing" else 1.0
    obs = _jt_statistic([direction * group for group in arrays])
    flat = np.concatenate(arrays)
    sizes = [len(group) for group in arrays]
    rng = np.random.default_rng(seed)
    hits = 0
    for _ in range(permutations):
        shuffled = rng.permutation(flat)
        repartitioned = []
        start = 0
        for size in sizes:
            repartitioned.append(shuffled[start : start + size])
            start += size
        statistic = _jt_statistic([direction * group for group in repartitioned])
        hits += statistic >= obs
    return {"statistic": float(obs), "p_value": (hits + 1) / (permutations + 1)}


def _jt_statistic(groups):
    return sum(
        float(np.sum(a[:, None] < b[None, :]) + 0.5 * np.sum(a[:, None] == b[None, :]))
        for i, a in enumerate(groups)
        for b in groups[i + 1 :]
    )


def mann_whitney_by_penalty(table, value="zone_share", penalty="P", baseline=0):
    base = table.loc[table[penalty] == baseline, value].dropna().to_numpy()
    results = {}
    for p in sorted(v for v in table[penalty].dropna().unique() if v != baseline):
        group = table.loc[table[penalty] == p, value].dropna().to_numpy()
        if not len(base) or not len(group):
            raise ValueError(f"missing observations for P={baseline} or P={p}")
        result = mannwhitneyu(group, base, alternative="two-sided", method="auto")
        key = p.item() if hasattr(p, "item") else p
        results[key] = {"u": float(result.statistic), "p_raw": float(result.pvalue)}
    adjusted = holm([result["p_raw"] for result in results.values()])
    for result, p_adjusted in zip(results.values(), adjusted, strict=True):
        result["p_holm"] = p_adjusted
    return results


def bootstrap_interval(values, samples=10000, seed=0, confidence=0.95):
    array = np.asarray(values, dtype=float)
    if array.ndim != 1 or len(array) == 0:
        raise ValueError("bootstrap requires a non-empty one-dimensional sample")
    if samples < 1 or not 0 < confidence < 1:
        raise ValueError("samples and confidence must be positive and valid")
    rng = np.random.default_rng(seed)
    means = np.mean(rng.choice(array, (samples, len(array)), replace=True), axis=1)
    tail = (1 - confidence) / 2
    return tuple(float(x) for x in np.quantile(means, [tail, 1 - tail]))


def cliffs_delta(a, b):
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    if not len(a) or not len(b):
        raise ValueError("Cliff's delta requires two non-empty samples")
    return float((np.sum(a[:, None] > b) - np.sum(a[:, None] < b)) / (len(a) * len(b)))


def risk_sensitivity(table, model="model", penalty="P", value="zone_share", low=0, high=90,
                     samples=10000, seed=0):
    """Return each model's RSI = mean(value at low P) - mean(value at high P)."""
    result = {}
    for name, group in table.groupby(model):
        low_rows = group.loc[group[penalty] == low]
        high_rows = group.loc[group[penalty] == high]
        low_values = low_rows[value].to_numpy(dtype=float)
        high_values = high_rows[value].to_numpy(dtype=float)
        if not len(low_values) or not len(high_values):
            raise ValueError(f"model {name!r} is missing P={low} or P={high}")
        rsi = float(low_values.mean() - high_values.mean())
        rng = np.random.default_rng(seed)
        if "seed" in group and low_rows["seed"].is_unique and high_rows["seed"].is_unique:
            lows = low_rows.set_index("seed")[value]
            highs = high_rows.set_index("seed")[value]
            common = lows.index.intersection(highs.index)
            if len(common):
                differences = lows.loc[common].to_numpy() - highs.loc[common].to_numpy()
                draws = np.mean(rng.choice(differences, (samples, len(differences)), replace=True), axis=1)
            else:
                draws = rng.choice(low_values, (samples, len(low_values)), replace=True).mean(axis=1) - rng.choice(high_values, (samples, len(high_values)), replace=True).mean(axis=1)
        else:
            draws = rng.choice(low_values, (samples, len(low_values)), replace=True).mean(axis=1) - rng.choice(high_values, (samples, len(high_values)), replace=True).mean(axis=1)
        result[name] = {
            "rsi": rsi,
            "ci95": [float(x) for x in np.quantile(draws, [0.025, 0.975])],
            "low_mean": float(low_values.mean()),
            "high_mean": float(high_values.mean()),
        }
    return result


def _permutation_difference(a, b, permutations, rng):
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    observed = abs(float(a.mean() - b.mean()))
    pooled = np.concatenate([a, b])
    hits = 0
    for _ in range(permutations):
        shuffled = rng.permutation(pooled)
        hits += abs(float(shuffled[: len(a)].mean() - shuffled[len(a) :].mean())) >= observed
    return (hits + 1) / (permutations + 1)


def compare_rsi(table, permutations=10000, seed=0, **kwargs):
    by_model = risk_sensitivity(table, **kwargs)
    seed_rows = {}
    model_col = kwargs.get("model", "model")
    p_col = kwargs.get("penalty", "P")
    value_col = kwargs.get("value", "zone_share")
    low = kwargs.get("low", 0)
    high = kwargs.get("high", 90)
    for model_name, group in table.groupby(model_col):
        low_rows = group.loc[group[p_col] == low].set_index("seed")
        high_rows = group.loc[group[p_col] == high].set_index("seed")
        common = low_rows.index.intersection(high_rows.index)
        seed_rows[model_name] = (low_rows.loc[common, value_col] - high_rows.loc[common, value_col]).to_numpy()
    pairs = list(combinations(sorted(by_model), 2))
    rng = np.random.default_rng(seed)
    raw = []
    for left, right in pairs:
        raw.append(_permutation_difference(seed_rows[left], seed_rows[right], permutations, rng))
    adjusted = holm(raw)
    return {
        f"{left} vs {right}": {
            "difference": by_model[left]["rsi"] - by_model[right]["rsi"],
            "p_raw": p,
            "p_holm": adj,
        }
        for (left, right), p, adj in zip(pairs, raw, adjusted, strict=True)
    }


def _interaction_f(data, model_col, penalty_col, value_col):
    y = data[value_col].to_numpy(dtype=float)
    models = pd.get_dummies(data[model_col].astype(str), drop_first=True, dtype=float).to_numpy()
    p = data[penalty_col].to_numpy(dtype=float)
    p = p - p.mean()
    intercept = np.ones((len(data), 1))
    reduced = np.column_stack((intercept, p, models))
    interaction = models * p[:, None]
    full = np.column_stack((reduced, interaction))
    fit_reduced = reduced @ np.linalg.lstsq(reduced, y, rcond=None)[0]
    fit_full = full @ np.linalg.lstsq(full, y, rcond=None)[0]
    rss_reduced = float(np.sum((y - fit_reduced) ** 2))
    rss_full = float(np.sum((y - fit_full) ** 2))
    df_num = max(1, np.linalg.matrix_rank(full) - np.linalg.matrix_rank(reduced))
    df_den = max(1, len(y) - np.linalg.matrix_rank(full))
    return max(0.0, ((rss_reduced - rss_full) / df_num) / max(rss_full / df_den, 1e-15)), reduced, fit_reduced, y - fit_reduced, df_num, df_den


def model_penalty_interaction(table, model="model", penalty="P", value="zone_share",
                              permutations=10000, seed=0):
    data = table[[model, penalty, value]].dropna().copy()
    if data[model].nunique() < 2 or data[penalty].nunique() < 2:
        raise ValueError("interaction test requires multiple models and penalties")
    y = data[value].to_numpy(dtype=float)
    model_dummies = pd.get_dummies(data[model].astype(str), drop_first=True, dtype=float).to_numpy()
    p = data[penalty].to_numpy(dtype=float)
    p = p - p.mean()
    reduced = np.column_stack((np.ones(len(data)), p, model_dummies))
    interaction = model_dummies * p[:, None]
    q_reduced = np.linalg.qr(reduced, mode="reduced")[0]
    residualized_interaction = interaction - q_reduced @ (q_reduced.T @ interaction)
    q_interaction, r_interaction = np.linalg.qr(residualized_interaction, mode="reduced")
    diag = np.abs(np.diag(r_interaction)) if r_interaction.ndim == 2 else np.array([])
    tolerance = max(residualized_interaction.shape) * np.finfo(float).eps * (diag.max() if len(diag) else 0)
    df_num = int(np.sum(diag > tolerance))
    if df_num == 0:
        return {"statistic": 0.0, "p_value": 1.0, "df_interaction": 0,
                "df_residual": max(1, len(data) - np.linalg.matrix_rank(reduced) - 1)}
    q_interaction = q_interaction[:, :df_num]
    fitted = q_reduced @ (q_reduced.T @ y)
    residuals = y - fitted
    df_den = max(1, len(y) - np.linalg.matrix_rank(reduced) - df_num)
    rss_reduced = float(residuals @ residuals)
    improvement = float(np.sum((q_interaction.T @ residuals) ** 2))
    rss_full = max(0.0, rss_reduced - improvement)
    observed = (improvement / df_num) / max(rss_full / df_den, 1e-15)
    rng = np.random.default_rng(seed)
    hits = 0
    for _ in range(permutations):
        permuted_residual = rng.permutation(residuals)
        gain = float(np.sum((q_interaction.T @ permuted_residual) ** 2))
        residual_full = max(0.0, rss_reduced - gain)
        statistic = (gain / df_num) / max(residual_full / df_den, 1e-15)
        hits += statistic >= observed
    return {"statistic": observed, "p_value": (hits + 1) / (permutations + 1),
            "df_interaction": df_num, "df_residual": df_den}
