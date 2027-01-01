"""What hosts promise in the titles: one row per listing, then shares by neighborhood."""

import pandas as pd

from inplot.map_data import fix_codes


def listing_lures(prices: pd.DataFrame, src, months, cfg: dict):
    """One row per listing: its neighborhood, and True for every promise found in any of its titles."""
    titles, kinds = src.promises()
    kinds = {n: k for n, k in kinds.items() if n not in cfg["leave_out"] and k in cfg["kinds"]}
    if not kinds:
        raise SystemExit("no promises left; check the kinds in poster_lures.json against promises.csv")
    p = prices[prices["month"].isin(months)]
    if cfg["type"] != src.all_label:
        p = p[p["type"] == cfg["type"]]
    p = p.rename(columns={src.id: "id"})[["id", "month", "uid"]].astype({"id": str, "month": str})
    if p.empty:
        raise SystemExit(f"no listings of type {cfg['type']} in the chosen months")
    p["uid"] = fix_codes(p["uid"], "the price table").replace("NO_UID", "")
    names = list(kinds)
    d = p.merge(titles[["id", "month", "has_title", *names]], on=["id", "month"], how="left").sort_values("month")
    flags = ["has_title", *names]
    d[flags] = d[flags].eq(True)                     # no title = no promise
    out = d.groupby("id")[names].any()
    out["uid"] = d[d["uid"] != ""].groupby("id")["uid"].last().reindex(out.index).fillna("")
    out["has_title"] = d.groupby("id")["has_title"].any()
    return out[out["has_title"]].reset_index(), kinds, int((~out["has_title"]).sum())


def shares(t: pd.DataFrame, kinds: dict, labels: dict, cfg: dict):
    """City totals, and one row per neighborhood with at least min_listings: share of listings using each promise."""
    names = list(kinds)
    city = pd.DataFrame({"kind": pd.Series(kinds), "listings": t[names].sum(), "share": t[names].mean()})
    city = city[city["listings"] > 0].sort_values("listings", ascending=False, kind="stable")
    g = t[t["uid"] != ""].groupby("uid")
    s = g[names].mean()
    s.insert(0, "n_listings", g.size())
    s.insert(0, "neighborhood", [(labels.get(u) or u).split(" | ")[0] for u in s.index])
    s = s[s["n_listings"] >= cfg["min_listings"]].sort_values("n_listings", ascending=False, kind="stable").reset_index()
    if s.empty:
        raise SystemExit(f"no neighborhood has {cfg['min_listings']} listings with a title")
    s["number"] = range(1, len(s) + 1)
    top = s[names].idxmax(axis=1)
    used = (s[names].max(axis=1) * s["n_listings"]).round() >= max(cfg.get("min_promise", 1), 1)      # one or two apartments do not colour a neighborhood
    s["tied"] = [[n for n in names if r[n] == r[names].max()] if ok else [] for (_, r), ok in zip(s.iterrows(), used)]
    s["tied"] = [x if len(x) > 1 else [] for x in s["tied"]]
    s["top_promise"] = top.where(used, "")
    s["top_kind"] = top.map(kinds).where(used, "")
    return city, s
