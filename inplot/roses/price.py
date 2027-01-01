"""What a night costs: the median of the apartments of each building or neighborhood, as in the other posters."""
from inplot import map_data as D


def add(roses: list[dict], cfg: dict, pcfg: dict, src, mode: str) -> None:
    """rose["price"] = apartments, their median (None below min_listings) and the median of the whole city."""
    months = D.periods(src.prices, pcfg)[0][1]
    kind = cfg["price"]["type"]
    every = D.listing_prices(D.of_type(src.prices, kind, pcfg), months, pcfg)
    if mode == "neighborhood":
        ls = every.assign(uid=every["uid"].map(D.fix_code))
    else:
        ls = D.listing_prices(D.of_type(src.buildings(src.prices)[0], kind, pcfg), months, pcfg)
    of = ls[ls["uid"] != ""].groupby("uid")["price"].agg(["size", "median"])
    for r in roses:
        key = r["extra"]["SDG11UID"] if mode == "neighborhood" else r["building"]
        n, med = (int(of.at[key, "size"]), float(of.at[key, "median"])) if key in of.index else (0, None)
        r["price"] = {"n": n, "median": med if n >= pcfg["min_listings"] else None, "city": float(every["price"].median()) if len(every) else None}
        r["extra"].update({"apartments": n, "median_price_usd": round(r["price"]["median"], 2) if r["price"]["median"] is not None else None})
