"""Numbers behind the poster: months to use, one price per listing, neighborhood summaries, GIS join."""

import unicodedata
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely.geometry import box

ID_NAMES = ("listing_id", "listing", "id")     # the same names exclusions.py accepts


def fix_code(code) -> str:
    """Repair a code whose accents were read with the wrong encoding (21-ALCCA√ë-001 -> 21-ALCCAÑ-001).
    Ñ is never turned into N. Only used to match; the source files are not changed."""
    s = "" if pd.isna(code) else str(code).strip()
    for enc in ("mac_roman", "cp1252"):
        if any(c in s for c in "√Ã"):
            try:
                s = s.encode(enc).decode("utf-8")
            except (UnicodeEncodeError, UnicodeDecodeError):
                continue
    return unicodedata.normalize("NFC", s)


def fix_codes(s: pd.Series, where: str) -> pd.Series:
    new = s.map(fix_code)
    bad = sorted({a for a, b in zip(s.fillna("").astype(str).str.strip(), new) if a != b})
    if bad:
        print(f"WARNING: damaged codes in {where}, repaired only for this map: {[(b, fix_code(b)) for b in bad]}")
    return new


def periods(prices: pd.DataFrame, cfg: dict) -> list[tuple[str, list[str]]]:
    """[(name, months)]: one entry for the year, or one per month."""
    p = cfg["period"]
    year = str(p["year"])
    have = sorted(m for m in prices["month"].dropna().unique() if str(m).startswith(year + "_"))
    use = [m for m in have if m not in p.get("skip_months", [])]
    if p.get("only_months"):                       # --months: exactly these, also skipped ones
        use = [m for m in sorted(prices["month"].dropna().unique()) if m in p["only_months"]]
        missing = sorted(set(p["only_months"]) - set(use))
        if missing:
            print(f"WARNING: no prices for months {missing}")
    if not use:
        raise SystemExit(f"no months to use for {year}")
    if p["by"] == "month":
        return [(m, [m]) for m in use]
    if p["by"] != "year":
        raise SystemExit("period.by must be 'year' or 'month'")
    return [(year if not p.get("only_months") else "-".join(dict.fromkeys((use[0], use[-1]))), use)]


def of_type(prices: pd.DataFrame, kind: str, cfg: dict) -> pd.DataFrame:
    d = prices if kind == cfg["all_label"] else prices[prices["type"] == kind]
    return d.dropna(subset=["price"])


def listing_prices(prices: pd.DataFrame, months: list[str], cfg: dict) -> pd.DataFrame:
    """One row per listing: its median nightly price over the months, and its neighborhood."""
    id_col = next((c for c in ID_NAMES if c in prices.columns), None)
    if id_col is None:
        raise SystemExit(f"the price table has no listing column {ID_NAMES}: {list(prices.columns)}")
    prices = prices.rename(columns={id_col: "listing_id"})
    d = prices[prices["month"].isin(months)].sort_values("month").copy()
    d["uid"] = d["uid"].fillna("").astype(str).str.strip().replace(cfg["exclude_uid"], "")
    out = d.groupby("listing_id")["price"].median().to_frame()
    # the latest month that has a neighborhood decides where the listing is
    out["uid"] = d[d["uid"] != ""].groupby("listing_id")["uid"].last().reindex(out.index).fillna("")
    return out.reset_index()


def summary(listings: pd.DataFrame, labels: dict, cfg: dict, order: str) -> pd.DataFrame:
    """One row per neighborhood. Below min_listings the count stays and the prices are withheld.
    number = its place in the graph (order: price, or n for bars)."""
    g = listings[listings["uid"] != ""].groupby("uid")["price"]
    t = g.agg(n_listings="size", q1=lambda s: s.quantile(.25), median="median", q3=lambda s: s.quantile(.75))
    few = t["n_listings"] < cfg["min_listings"]
    t.loc[few, ["q1", "median", "q3"]] = float("nan")
    t.insert(0, "neighborhood", [(labels.get(u) or u).split(" | ")[0] for u in t.index])
    t["price_shown"] = ~few
    t = t.reset_index()
    shown = t[t["price_shown"]].sort_values("n_listings" if order == "n" else "median", ascending=False, kind="stable")
    t["number"] = t["uid"].map({u: i for i, u in enumerate(shown["uid"], 1)}).astype("Int64")
    return t


def by_month(prices: pd.DataFrame, months: list[str]) -> pd.DataFrame:
    g = prices[prices["month"].isin(months)].groupby("month")["price"]
    return g.agg(n="size", q1=lambda s: s.quantile(.25), median="median", q3=lambda s: s.quantile(.75)).reindex(months)


def gis_path(root: Path, cfg: dict, file: str) -> Path:
    folder = Path(cfg["gis"]["folder"]).expanduser()
    p = (folder if folder.is_absolute() else root / folder) / file
    if not p.exists():
        raise SystemExit(f"GIS file not found: {p}\n  check gis.folder and the file name in the config")
    return p


def read_gis(path: Path, layer, crs) -> gpd.GeoDataFrame:
    g = gpd.read_file(path, **({"layer": layer} if layer else {}))
    if g.crs is None:
        raise SystemExit(f"{path} has no coordinate system")
    return g[g.geometry.notna() & ~g.geometry.is_empty].to_crs(crs)


def load_polygons(path: Path, cfg: dict) -> gpd.GeoDataFrame:
    col = cfg["gis"]["join_column"]
    g = read_gis(path, cfg["gis"].get("layer"), cfg["map"]["metric_crs"])
    if col not in g.columns:
        raise SystemExit(f"{path.name} has no column '{col}'. Columns: {[c for c in g.columns if c != g.geometry.name]}")
    g = gpd.GeoDataFrame({"uid": fix_codes(g[col], path.name)}, geometry=g.geometry.make_valid().values, crs=g.crs)
    return g.dissolve("uid", as_index=False)          # a neighborhood in several pieces is one row


def close_gaps(m: gpd.GeoDataFrame, metres: float) -> gpd.GeoDataFrame:
    """For drawing only: join the blocks of each neighborhood that has listings across its streets."""
    m = m.copy()
    has = m["n_listings"] > 0
    if metres and has.any():
        g = m.loc[has, "geometry"]
        m.loc[has, "geometry"] = g.buffer(metres, join_style="mitre").buffer(-metres, join_style="mitre").union(g)
    return m


def frame(shapes: list[gpd.GeoDataFrame], pad_share: float) -> tuple:
    """Map frame: every neighborhood with a price, plus a margin (the same for all panels and posters)."""
    b = pd.concat([m.loc[m["price_shown"], "geometry"].bounds for m in shapes])
    x0, y0, x1, y1 = b["minx"].min(), b["miny"].min(), b["maxx"].max(), b["maxy"].max()
    pad = max(pad_share * max(x1 - x0, y1 - y0), 300)
    return (x0 - pad, y0 - pad, x1 + pad, y1 + pad)


def outside(m: gpd.GeoDataFrame, extent: tuple) -> int:
    """Neighborhoods with listings that fall outside the frame."""
    x0, y0, x1, y1 = extent
    return int((~m.loc[m["n_listings"] > 0].intersects(box(x0, y0, x1, y1))).sum())


def join(polys: gpd.GeoDataFrame, t: pd.DataFrame) -> gpd.GeoDataFrame:
    m = polys.merge(t, on="uid", how="left")
    m["n_listings"] = m["n_listings"].fillna(0).astype(int)
    m["price_shown"] = m["price_shown"].eq(True)
    return m
