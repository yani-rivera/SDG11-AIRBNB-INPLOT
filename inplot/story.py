"""Numbers and texts of the story poster."""

from inplot import lures as U


def short(name: str, words) -> str:
    for w in words:
        name = name.removeprefix(w)
    return name[:1].upper() + name[1:]


def numbers(listings, table, prices, src, months, lcfg, kind) -> tuple[dict, dict]:
    """({uid: values}, city values) for the boxes: n, price, and each promise in 100 titles."""
    lcfg = {**lcfg, "type": kind, "leave_out": [], "min_listings": 1}
    t, kinds, _ = U.listing_lures(prices, src, months, lcfg)
    names = list(kinds)
    by = t[t["uid"] != ""].groupby("uid")[names].mean() * 100
    whole = {f"city {k}": f"{v * 100:.0f}" for k, v in t[names].mean().items()}
    whole |= {"city n": f"{len(listings):,}", "city price": f"{listings['price'].median():.0f}"}
    out = {}
    for r in table[table["price_shown"]].itertuples():
        out[r.uid] = {"n": f"{r.n_listings:,}", "price": f"{r.median:.0f}", **whole}
        if r.uid in by.index:
            out[r.uid] |= {k: f"{v:.0f}" for k, v in by.loc[r.uid].items()}
    return out, whole


def building_numbers(listings, points) -> tuple[dict, dict]:
    """The same for buildings: n, price and the neighborhood; no promises."""
    whole = {"city n": f"{len(listings):,}", "city price": f"{listings['price'].median():.0f}"}
    return {r.uid: {"n": f"{r.n_listings:,}", "price": f"{r.median:.0f}", "neighborhood": r.in_neighborhood, **whole}
            for r in points[points["price_shown"]].itertuples()}, whole


def pick(kind: str, table, least: int, used):
    """The place that the data chooses: most apartments, or the highest or lowest median among those in the graph."""
    t = table[table["price_shown"] & (table["n_listings"] >= least) & ~table["uid"].isin(used)]
    by = {"most": ("n_listings", False), "highest": ("median", False), "lowest": ("median", True)}
    if kind not in by:
        raise SystemExit(f"pick must be one of {', '.join(by)}, not {kind!r}")
    column, up = by[kind]
    whole = table[table["price_shown"] & (table["n_listings"] >= least)].sort_values(column, ascending=up, kind="stable")
    t = t.sort_values(column, ascending=up, kind="stable")
    if t.empty or t[column].iloc[0] != whole[column].iloc[0]:      # the first one already has a text: a second would not be true
        return None
    return next(t.itertuples())


def boxes(cfg, table, values) -> list[dict]:
    """The boxes whose neighborhood has a price, with their numbers filled in."""
    words = cfg["short_names"]
    find = {short(r.neighborhood, words).casefold(): r for r in table[table["price_shown"]].itertuples()}
    out = []
    for b in cfg["boxes"]:
        if b.get("pick"):
            r = pick(b["pick"], table, cfg["graph_from"], {x["uid"] for x in out})
            if r is None:
                print(f"  text {b['pick']!r} left out: that place already has one, or the graph is empty")
                continue
        else:
            r = find.get(short(b["place"], words).casefold())
        if r is None:
            print(f"WARNING: box left out, no neighborhood called {b['place']!r} with enough listings")
            continue
        try:
            text = b["text"].format_map(values[r.uid])
        except KeyError as e:
            raise SystemExit(f"box {b.get('place', b.get('pick'))!r}: {{{e.args[0]}}} is not known. Use: {', '.join(values[r.uid])}") from None
        at = b.get("at", "right")
        if at not in ("right", "bottom left", "top left"):
            raise SystemExit(f"box {b.get('place', b.get('pick'))!r}: at must be right, bottom left or top left, not {at!r}")
        out.append({"at": at, "uid": r.uid, "name": short(r.neighborhood, words), "kicker": b["kicker"], "text": text})
        print(f"  box: {out[-1]['name']}: {text}")
    return out
