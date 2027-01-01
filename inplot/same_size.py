"""Near against far at the same number of bedrooms: is a place more expensive, or only bigger?"""

import numpy as np
import pandas as pd


def compare(d: pd.DataFrame, km: float, sizes: list[str], min_n: int, draws: int = 2000) -> list[dict]:
    """d: km, price, beds and spot (building, or neighborhood when the building is not known).
    One row for all sizes together and one per size. The interval of the difference takes whole buildings and
    neighborhoods at random, because the apartments of one building resemble each other."""
    out = []
    for size in [None, *sizes]:
        g = d if size is None else d[d["beds"] == size]
        near, far = g[g["km"] < km], g[g["km"] >= km]
        row = {"size": size, "near": near["price"], "far": far["price"], "enough": min(len(near), len(far)) >= min_n,
               "near_spots": near["spot"].nunique(), "far_spots": far["spot"].nunique(), "gap": np.nan, "low": np.nan, "high": np.nan}
        if row["enough"]:
            row["gap"] = near["price"].median() - far["price"].median()
            if min(row["near_spots"], row["far_spots"]) >= 3:
                rng = np.random.default_rng(1)       # the same interval every time
                gaps = _medians(near, draws, rng) - _medians(far, draws, rng)
                row["low"], row["high"] = np.percentile(gaps, [2.5, 97.5])
        out.append(row)
    return out


def _medians(g: pd.DataFrame, draws: int, rng) -> np.ndarray:
    groups = [v.to_numpy(float) for _, v in g.groupby("spot")["price"]]
    return np.array([np.median(np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))])) for _ in range(draws)])


def table(rows: list[dict], min_n: int) -> pd.DataFrame:
    """For the CSV: medians are withheld below min_n."""
    def med(v):
        return v.median() if len(v) >= min_n else np.nan
    return pd.DataFrame([{"bedrooms": r["size"] or "all", "n_near": len(r["near"]), "median_near": med(r["near"]), "n_far": len(r["far"]),
                          "median_far": med(r["far"]), "difference": r["gap"], "difference_low": r["low"], "difference_high": r["high"],
                          "places_near": r["near_spots"], "places_far": r["far_spots"]} for r in rows])
