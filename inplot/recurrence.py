"""Which listings are new, which stay and which are not available again, month by month. An absence is not a closure: it may be booked, or missed."""

import numpy as np
import pandas as pd

GROUPS = ("stayed", "new", "gone", "while")


def presence(src, kind: str, months: list[str]) -> pd.DataFrame:
    """id, month: every month in which a listing of this type was seen, with or without a price."""
    p = src.prices.rename(columns={src.id: "id"})[["id", "month", "type"]].copy()
    p["id"] = p["id"].astype(str).str.strip()
    kinds = p.dropna(subset=["type"]).groupby("id")["type"].agg(lambda s: s.mode().iloc[0])
    c = pd.read_csv(src.folder / "cards.csv", dtype=str, encoding="utf-8-sig", usecols=[src.columns["id"], src.columns["month"]])
    c.columns = ["id" if x == src.columns["id"] else "month" for x in c.columns]
    seen = pd.concat([p[["id", "month"]], c.assign(id=c["id"].str.strip())]).dropna().drop_duplicates()
    return seen[seen["id"].map(kinds).eq(kind) & seen["month"].isin(months)].reset_index(drop=True)


def comparable(months: list[str], start: str, gap: int) -> list[str]:
    out = [m for m in months if m >= start]
    if len(out) < 2 * gap + 2:
        raise SystemExit(f"there are {len(out)} months from {start}; at least {2 * gap + 2} are needed to tell new from not available again")
    return out


def classify(seen: pd.DataFrame, comp: list[str], gap: int) -> pd.DataFrame:
    """One row per listing: first and last month, months seen (of the comparable ones) and its group.
    new: not seen before, not even in the first gap comparable months. gone: not seen in the last gap months. while: both."""
    g = seen.groupby("id")["month"]
    t = pd.DataFrame({"first": g.min(), "last": g.max(), "times": seen[seen["month"].isin(comp)].groupby("id")["month"].nunique()})
    t["times"] = t["times"].fillna(0).astype(int)
    new, gone = t["first"] >= comp[gap], t["last"] < comp[-gap]
    t["group"] = np.select([new & gone, new, gone], ["while", "new", "gone"], "stayed")
    return t.reset_index()


def by_month(seen: pd.DataFrame, t: pd.DataFrame, months: list[str], comp: list[str], gap: int) -> pd.DataFrame:
    """For each month: seen, first time, last time; and of the listings that exist (seen before and after), how many were seen.
    first and last are blank where they mean nothing: at the start, everything is seen for the first time."""
    have = seen.assign(yes=True).pivot(index="id", columns="month", values="yes").reindex(columns=months).eq(True)
    s = t.set_index("id")
    rows = []
    for m in months:
        between = s.index[(s["first"] < m) & (s["last"] > m)]
        rows.append({"month": m, "seen": int(have[m].sum()), "comparable": m in comp,
                     "first_time": int((s["first"] == m).sum()) if m in comp[gap:] else np.nan,
                     "last_time": int((s["last"] == m).sum()) if m < comp[-gap] and m in comp else np.nan,
                     "known_to_exist": len(between), "found_pct": 100 * have.loc[between, m].mean() if len(between) else np.nan})
    return pd.DataFrame(rows)


def missed(seen: pd.DataFrame, months: pd.DataFrame, comp: list[str], gap: int) -> dict:
    """How many of the "not available again" may still be there, and how many of the "new" may be older: with the usual share found in a month,
    a listing that is there is missed gap months in a row with a chance of (1 - share) ** gap. It takes every listing as equally easy to
    find; the hard ones are missed more, so the real number may be higher."""
    f = months.loc[months["comparable"], ["found_pct", "known_to_exist"]].dropna()
    share = float((f["found_pct"] * f["known_to_exist"]).sum() / f["known_to_exist"].sum() / 100) if len(f) and f["known_to_exist"].sum() else float("nan")
    before = [m for m in months["month"] if m < comp[gap]]      # to look new, an old one was missed in all of these
    pct = months.set_index("month")["found_pct"].reindex(before).dropna()

    def hidden(some, chance):
        n = seen.loc[seen["month"].isin(some), "id"].nunique()
        return round(n * chance / (1 - chance)) if chance < 1 else 0          # also 0 when it is not known (nan)
    return {"found_share": share, "still_there": hidden(comp[-gap:], (1 - share) ** gap),
            "not_so_new": hidden(before, float((1 - pct / 100).prod()) if len(pct) else float("nan"))}


def by_group(lost: dict, n) -> dict:
    """The same two estimates for one group each: "gone" shares its hidden ones with "while" (also absent at the end), and "new" too."""
    def part(k, some):
        both = int(n[k] + n["while"])
        return round(min(some, both) * int(n[k]) / both) if both else 0
    return {"gone_still_there": part("gone", lost["still_there"]), "new_not_so_new": part("new", lost["not_so_new"])}


def fair_prices(prices: pd.DataFrame, id_col: str) -> pd.Series:
    """One price per listing, comparable between months: each price against the median of the city in its month, times the median of the
    year. New and old listings are seen in different months, and each month has its own season, length of stay and discount."""
    p = prices.dropna(subset=["price"]).assign(id=lambda d: d[id_col].astype(str).str.strip())
    p = p.groupby(["id", "month"], as_index=False)["price"].median()
    share = p["price"] / p.groupby("month")["price"].transform("median")
    year = p.groupby("id")["price"].median().median()
    return share.groupby(p["id"]).median() * year


def places(t: pd.DataFrame, where: str, min_n: int) -> pd.DataFrame:
    """One row per neighborhood or building: listings of each group, the balance, and the median of the fair price (withheld below min_n)."""
    d = t[t[where].fillna("") != ""]
    n = pd.crosstab(d[where], d["group"]).reindex(columns=GROUPS, fill_value=0)
    out = n.assign(total=n.sum(axis=1), balance=n["new"] - n["gone"])
    for k in GROUPS:
        g = d[d["group"] == k].dropna(subset=["price"]).groupby(where)["price"].agg(["size", "median"]).reindex(n.index)
        out[f"price_{k}"] = g["median"].where(g["size"] >= min_n)
    return out.sort_values("total", ascending=False, kind="stable").reset_index()
