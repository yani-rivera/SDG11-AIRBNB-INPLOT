#!/usr/bin/env python3
"""poster_ratings.py — how guests rate the apartments: by neighborhood, by building, and against the price.

Usage (from the project root):
    python scripts/poster_ratings.py
    python scripts/poster_ratings.py --lang es
    python scripts/poster_ratings.py --months 2026_08

Ratings come from the card tables; config/poster_ratings.json has the columns and the minimum of reviews.
Outputs: PNG/PDF, a CSV by neighborhood, a CSV by building, a GeoPackage and a provenance JSON.
"""
import argparse
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path = [p for p in sys.path if Path(p or ".").resolve() != Path(__file__).resolve().parent]
sys.path.insert(0, str(ROOT))
sys.path.append(str(ROOT / "scripts"))

from inplot.provenance import base_record, write_provenance  # noqa: E402
from inplot import bedrooms as BR  # noqa: E402
from inplot import language as T  # noqa: E402
from inplot import locator as L  # noqa: E402
from inplot import map_data as D  # noqa: E402
from inplot.signature import draw_place, logo_path, use_city  # noqa: E402
from inplot.source import Source, poster_config, sha256  # noqa: E402
from inplot import ratings as R  # noqa: E402
from inplot.poster_ratings import draw  # noqa: E402
from inplot.poster_types import frame  # noqa: E402
from poster_map import citation, period_text  # noqa: E402

SCRIPT, SCRIPT_VERSION = "poster_ratings.py", "2.0.2"


def read(path):
    if not path.exists():
        sys.exit(f"missing {path.relative_to(ROOT)}")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="config/poster_ratings.json")
    ap.add_argument("--city")
    ap.add_argument("--months", nargs="+", metavar="YYYY_MM")
    ap.add_argument("--lang", default="en", help="language of the poster: en, or a file in config/languages, e.g. es")
    a = ap.parse_args()
    cfg = read(ROOT / a.config)
    pcfg, lang = poster_config(ROOT, cfg["poster_config"], a.city), T.load(ROOT, a.lang)
    for k in ("folder", "file", "source"):
        if "TO FILL IN" in str(pcfg["gis"][k]):
            sys.exit(f"fill in gis.{k} in {cfg['poster_config']} first")
    if lang.get("poster_ratings"):
        cfg["labels"].update(lang["poster_ratings"]["labels"])
        pcfg["labels"].update(lang.get("poster_map", {}).get("labels", {}))
        if pcfg.get("locator") is not False:
            loc = pcfg.get("locator")
            pcfg["locator"] = {**(loc if isinstance(loc, dict) else {}), "label": lang["locator"]}
    lab, min_n = cfg["labels"], pcfg["min_listings"]
    pcfg["period"] = {**pcfg["period"], "by": "year", **({"only_months": a.months} if a.months else {})}

    src = Source(ROOT, pcfg)
    use_city(ROOT, src.city, cfg, pcfg)
    prices, labels, excluded = src.prices, src.labels, src.excluded
    period, months = D.periods(prices, pcfg)[0]
    prices = prices[prices["type"] == cfg["type"]]
    listings = D.listing_prices(prices.dropna(subset=["price"]), months, pcfg)
    if listings.empty:
        sys.exit(f"no listings of type {cfg['type']} in the chosen months")
    listings["listing_id"] = listings["listing_id"].astype(str).str.strip()
    ratings, few = R.read_ratings(src.cards, ROOT, src.columns, months, cfg["min_reviews"])
    everyone = listings.merge(ratings, on="listing_id", how="left")
    rated = everyone[everyone["rating"].notna()]
    table = R.by_place(rated, min_n)
    if table["median"].notna().sum() == 0:
        sys.exit(f"no neighborhood has {min_n} rated apartments")
    table["name"] = [(labels.get(u) or u).split(" | ")[0] for u in table["uid"]]

    poly_path = D.gis_path(ROOT, pcfg, pcfg["gis"]["file"])
    polys = D.load_polygons(poly_path, pcfg)
    urban, urban_file = L.city_layer(ROOT, pcfg, polys)
    m = polys[["uid", "geometry"]].merge(table, on="uid", how="inner")
    if m.empty:
        sys.exit("no neighborhood matches the polygons; check gis.join_column")
    p = m.geometry.representative_point()
    pts = pd.DataFrame({"x": p.x.to_numpy(), "y": p.y.to_numpy(), "n": m["n_listings"].to_numpy()})
    box = frame(pts)
    outside = int(pts.loc[~(pts["x"].between(box[0], box[2]) & pts["y"].between(box[1], box[3])), "n"].sum())
    off = int((~rated["uid"].isin(polys["uid"])).sum())

    # the buildings: ratings, and price by number of bedrooms
    known, _, _ = src.buildings(prices)
    id_col = next(x for x in D.ID_NAMES if x in known.columns)
    known = known[known["month"].isin(months)]
    in_building = dict(zip(known[id_col].astype(str).str.strip(), known["uid"]))
    beds = BR.split(prices, src.cards, ROOT, months, src.columns, cfg["top_bedrooms"])
    bed_of = dict(zip(beds[id_col].astype(str).str.strip(), beds["type"]))
    d = everyone.assign(building=everyone["listing_id"].map(in_building), beds=everyone["listing_id"].map(bed_of)).dropna(subset=["building"])
    sizes, rows = ["1", "2", f"{cfg['top_bedrooms']}+"], []
    for name, g in d.groupby("building"):
        v = g["rating"].dropna()
        if len(v) >= min_n:
            by = [g.loc[g["beds"] == s, "price"] for s in sizes]
            rows.append({"name": name, "ratings": v.to_numpy(), "median": v.median(), "reviews": g["reviews"].sum(), "n": len(g),
                         "counts": [len(x) for x in by], "prices": [x.median() if len(x) >= min_n else float("nan") for x in by]})
    rows.sort(key=lambda r: (-r["median"], -len(r["ratings"])))
    if not rows:
        sys.exit(f"no building has {min_n} rated apartments")
    lab["group_none"] = lab["group_none"].format(min_reviews=cfg["min_reviews"])
    groups = R.price_groups(everyone, cfg["price_groups"], lab)

    def mine(s):
        return T.tr(s, mine=True)
    sources = [T.airbnb_credit(months, lang, period_text(months)), f"{T.tr('Neighborhoods')}: {mine(pcfg['gis']['source'])}."]
    sources += [f"{T.tr('Locator')}: {mine(urban_file['source'])}."] if urban_file else []
    logo = logo_path(ROOT, pcfg["signature"])
    pcfg["labels"]["title"] = lab["title"]
    below = sum(int((r["ratings"] < cfg["axis_from"]).sum()) for r in rows)
    limits = [lab["limits"].format(min_reviews=cfg["min_reviews"])] + ([T.pick(lab, "off", off).format(n=off)] if off else []) + ([T.pick(lab, "outside", outside).format(n=outside)] if outside else [])
    text = {"city": urban, "box": box, "sources": sources, "cite": citation(pcfg, ROOT), "logo": logo, "limits": " ".join(limits),
            "subtitle": lab["subtitle"].format(min_reviews=cfg["min_reviews"], n=f"{len(rated):,}", period=T.period(months, lang, period_text(months))),
            "buildings_note": lab["buildings_note"].format(min_n=min_n) + (" " + T.pick(lab, "below", below).format(n=below, low=cfg["axis_from"]) if below else ""),
            "price_note": lab["price_note"].format(whis=pcfg["whisker_iqr"], min_n=min_n)}
    fig = draw(polys, m, rated, rows, groups, text, cfg, pcfg)
    draw_place(fig, ROOT, src.city, pcfg["style"])

    city, enc, uid = src.city, pcfg["output"]["encoding"], src.uid_name
    out = ROOT / pcfg["output"]["dir"].format(city=city)
    out.mkdir(parents=True, exist_ok=True)
    stem = cfg["output"]["stem"].format(city=city, period=period) + ("" if a.lang == "en" else f"_{a.lang}")
    outputs = [out / f"{stem}.{f}" for f in pcfg["output"]["formats"]]
    for f in outputs:
        fig.savefig(f, dpi=pcfg["style"]["dpi"], facecolor=pcfg["style"]["surface"])
    csv, bcsv, gpkg = out / f"{stem}_neighborhoods.csv", out / f"{stem}_buildings.csv", out / f"{stem}.gpkg"
    show = {"uid": uid, "name": "neighborhood", "n_listings": "n_rated", "median": "median_rating"}
    table.rename(columns=show).round(3).to_csv(csv, index=False, encoding=enc)
    pd.DataFrame([{"building": r["name"], "n_apartments": r["n"], "n_rated": len(r["ratings"]), "median_rating": r["median"], "reviews": r["reviews"],
                   **{f"n_{s}_bed": c for s, c in zip(sizes, r["counts"])}, **{f"median_usd_{s}_bed": v for s, v in zip(sizes, r["prices"])}}
                  for r in rows]).round(3).to_csv(bcsv, index=False, encoding=enc)
    gpkg.unlink(missing_ok=True)
    m.rename(columns=show).to_file(gpkg, layer="ratings", driver="GPKG")
    outputs += [csv, bcsv, gpkg]
    rec = base_record(SCRIPT, SCRIPT_VERSION, src)
    rec.update({"language": a.lang, "settings_used": cfg, "months_used": months, "exclusions": excluded,
                "gis": [{"path": str(poly_path), "sha256": sha256(poly_path), "source": pcfg["gis"]["source"]}]
                + ([{**urban_file, "sha256": sha256(Path(urban_file["path"]))}] if urban_file else []),
                "counts": {"apartments": len(everyone), "rated": len(rated), "too_few_reviews": few, "off_map": off, "outside_frame": outside},
                "outputs": [str(f) for f in outputs]})
    outputs.append(write_provenance(rec, out, stem))
    print(f"{SCRIPT} {SCRIPT_VERSION}: {len(rated)} of {len(everyone)} apartments with a rating, median {rated['rating'].median():.2f}; "
          f"{few} listings of any type left out for having fewer than {cfg['min_reviews']} reviews")
    for r in rows:
        print(f"  {r['name']:<24} {r['median']:.2f}  rated {len(r['ratings']):>3} of {r['n']:<3}  "
              + "  ".join(f"{s} bed: {'$' + format(v, '.0f') if v == v else '-'} (n={c})" for s, v, c in zip(sizes, r["prices"], r["counts"])))
    for f in outputs:
        print("  wrote", Path(f).relative_to(ROOT))


if __name__ == "__main__":
    main()
