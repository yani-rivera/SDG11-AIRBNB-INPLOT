"""A rating of what is within reach: each kind of place against ordinary streets, then the groups by weight."""
import numpy as np
import pandas as pd


def by_kind(table: pd.DataFrame, base: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """0 to 100: the share of ordinary streets with fewer places of that kind. None scores 0."""
    return pd.DataFrame({c: [100 * (base[c] < v).mean() for v in table[c]] for c in columns}, index=table.index)


def by_group(kinds: pd.DataFrame, groups: dict) -> pd.DataFrame:
    return pd.DataFrame({g: kinds[x["columns"]].mean(axis=1) for g, x in groups.items()})


def shares(weights: dict, groups: dict) -> pd.Series:
    if set(weights) != set(groups):
        raise SystemExit(f"rating.yaml: weights must have the groups of downstairs.yaml: {list(groups)}")
    w = pd.Series(weights, dtype=float)[list(groups)]
    if (w < 0).any() or w.sum() == 0:
        raise SystemExit("rating.yaml: weights cannot be negative, nor all 0")
    return w / w.sum()


def stability(grouped: pd.DataFrame, draws: int, seed: int) -> pd.DataFrame:
    """The places each building takes when the weights are drawn at random: 90 of every 100 draws."""
    w = np.random.default_rng(seed).dirichlet([2.0] * grouped.shape[1], draws)
    score = w @ grouped.to_numpy().T
    place = (score[:, :, None] < score[:, None, :] - 1e-9).sum(2) + 1
    low, high = np.percentile(place, [5, 95], axis=0, method="nearest")
    return pd.DataFrame({"place_low": low.astype(int), "place_high": high.astype(int)}, index=grouped.index)


def rate(table, base, cfg, settings) -> pd.DataFrame:
    kinds = by_kind(table, base, list(cfg["columns"]))
    grouped = by_group(kinds, cfg["groups"])
    w = shares(settings["weights"], cfg["groups"])
    out = table[["building", "label"]].copy()
    out["rating"] = grouped @ w
    out["dots"] = 1 + np.searchsorted(settings["bands"], out["rating"], side="right")
    out = out.join(grouped.add_prefix("group: ")).join(stability(grouped, **settings["stability"]))
    return out.join(kinds.add_prefix("kind: ")).sort_values("rating", ascending=False).reset_index(drop=True)
