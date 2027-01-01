"""Guest ratings from the card tables: one per listing, the latest one shown."""

from pathlib import Path

import pandas as pd


def read_ratings(files, root: Path, c: dict, months: list[str], min_reviews: int) -> tuple[pd.DataFrame, int]:
    """listing_id, rating, reviews. c: names of the columns id, month, rating, reviews.
    Returns also how many were left out because of few reviews."""
    parts = []
    for f in files:
        f = f["path"] if isinstance(f, dict) else f
        d = pd.read_csv(root / f, dtype=str, encoding="utf-8-sig").fillna("")
        missing = {c["id"], c["month"], c["rating"]} - set(d.columns)
        if missing:
            raise SystemExit(f"{f} has no column {sorted(missing)}. Its columns: {list(d.columns)}. "
                             "Write the right names in poster_ratings.json, columns")
        reviews = d[c["reviews"]] if c["reviews"] in d.columns else pd.Series("", index=d.index)
        parts.append(pd.DataFrame({"listing_id": d[c["id"]].str.strip(), "month": d[c["month"]], "rating": d[c["rating"]], "reviews": reviews}))
    d = pd.concat(parts, ignore_index=True)
    d = d[d["month"].isin(months)]
    for k in ("rating", "reviews"):
        d[k] = pd.to_numeric(d[k].str.strip().str.replace(",", "." if k == "rating" else "", regex=False), errors="coerce")
    odd = d["rating"].notna() & ~d["rating"].between(1, 5)
    if odd.any():
        print(f"WARNING: {int(odd.sum())} ratings are not between 1 and 5 and are not used")
    d = d[d["rating"].between(1, 5)].sort_values("month", kind="stable").drop_duplicates("listing_id", keep="last")
    few = d["reviews"] < min_reviews                 # no number of reviews: kept
    return d.loc[~few, ["listing_id", "rating", "reviews"]], int(few.sum())


def by_place(rated: pd.DataFrame, min_n: int) -> pd.DataFrame:
    """uid, n_listings, median rating; the median is withheld below min_n."""
    t = rated[rated["uid"] != ""].groupby("uid")["rating"].agg(n_listings="size", median="median").reset_index()
    t.loc[t["n_listings"] < min_n, "median"] = float("nan")
    return t


def price_groups(d: pd.DataFrame, limits: list[float], lab: dict) -> list[tuple[str, pd.Series]]:
    """[(name, prices)] by rating. d: rating (may be empty) and price."""
    r, p = d["rating"], d["price"]
    out = [(lab["group_low"].format(b=limits[0]), p[r < limits[0]])]
    out += [(lab["group"].format(a=a, b=round(b - 0.01, 2)), p[(r >= a) & (r < b)]) for a, b in zip(limits, limits[1:])]
    return [*out, (lab["group_top"].format(a=limits[-1]), p[r >= limits[-1]]), (lab["group_none"], p[r.isna()])]
