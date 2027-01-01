#!/usr/bin/env python3
"""poster_attractors.py — what attracts guests, from the Overture places, and the buildings where they stay.

Usage (from the project root):
    python scripts/poster_attractors.py
    python scripts/poster_attractors.py --lang es

Needs the public CSV of SDG11-HND-CITY-PLACES (places_file in config/poster_attractors.json). Overture is used
only for what is around: the buildings come from catalogs/building_points.csv and the landmarks from catalogs/focus_points.csv,
and only those with a checked position. Outputs: PNG/PDF, a CSV by neighborhood and a provenance JSON.
"""
import argparse
import json
import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path = [p for p in sys.path if Path(p or ".").resolve() != Path(__file__).resolve().parent]
sys.path.insert(0, str(ROOT))
sys.path.append(str(ROOT / "scripts"))

from inplot.provenance import base_record, write_provenance  # noqa: E402
from inplot import building_map as B  # noqa: E402
from inplot import language as T  # noqa: E402
from inplot import locator as L  # noqa: E402
from inplot import map_data as D  # noqa: E402
from inplot.signature import draw_place, logo_path, use_city  # noqa: E402
from inplot.source import Source, poster_config, sha256  # noqa: E402
from inplot import focus as F  # noqa: E402
from inplot import places as O  # noqa: E402
from inplot import shared_points as SP  # noqa: E402
from inplot.poster_attractors import draw  # noqa: E402
from inplot.poster_types import frame  # noqa: E402
from poster_map import citation, period_text  # noqa: E402

SCRIPT, SCRIPT_VERSION = "poster_attractors.py", "2.1.0"


def read(path):
    if not path.exists():
        sys.exit(f"missing {path.relative_to(ROOT)}")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def checked(path, crs):
    """[(name, x, y)] of the landmarks a person has confirmed."""
    if not path.exists():
        return []
    t = pd.read_csv(path, dtype=str, encoding="utf-8-sig").fillna("")
    t = t[(t["checked"].str.strip().str.lower() == "yes") & (t["lat"].str.strip() != "") & (t["lon"].str.strip() != "")]
    if t.empty:
        return []
    g = gpd.GeoSeries(gpd.points_from_xy(t["lon"].astype(float), t["lat"].astype(float)), crs=4326).to_crs(crs)
    return list(zip(t["name"], g.x, g.y))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="config/poster_attractors.json")
    ap.add_argument("--city")
    ap.add_argument("--months", nargs="+", metavar="YYYY_MM")
    ap.add_argument("--lang", default="en", help="language of the poster: en, or a file in config/languages, e.g. es")
    a = ap.parse_args()
    cfg = read(ROOT / a.config)
    pcfg, lang = poster_config(ROOT, cfg["poster_config"], a.city), T.load(ROOT, a.lang)
    for k in ("folder", "file", "source"):
        if "TO FILL IN" in str(pcfg["gis"][k]):
            sys.exit(f"fill in gis.{k} in {cfg['poster_config']} first")
    if lang.get("poster_attractors"):
        cfg["labels"].update(lang["poster_attractors"]["labels"])
        if pcfg.get("locator") is not False:
            loc = pcfg.get("locator")
            pcfg["locator"] = {**(loc if isinstance(loc, dict) else {}), "label": lang["locator"]}
    lab = cfg["labels"]
    pcfg["period"] = {**pcfg["period"], "by": "year", **({"only_months": a.months} if a.months else {})}

    src = Source(ROOT, pcfg)
    use_city(ROOT, src.city, cfg, pcfg)
    prices, labels, excluded = src.prices, src.labels, src.excluded
    period, months = D.periods(prices, pcfg)[0]
    prices = prices[prices["type"] == cfg["type"]]
    listings = D.listing_prices(prices.dropna(subset=["price"]), months, pcfg)
    if listings.empty:
        sys.exit(f"no listings of type {cfg['type']} in the chosen months")
    poly_path = D.gis_path(ROOT, pcfg, pcfg["gis"]["file"])
    polys = D.load_polygons(poly_path, pcfg)
    urban, urban_file = L.city_layer(ROOT, pcfg, polys)

    # where the apartments are: at their building when its position is known, else in their neighborhood
    known, home, _ = src.buildings(prices)
    pos = B.positions(src.points, pd.Series(dtype=int), home, labels, src.names)
    exact = gpd.GeoSeries.from_xy(pos["lon"].astype(float), pos["lat"].astype(float), crs=4326).set_axis(pos.index).to_crs(polys.crs)
    id_col = next(x for x in D.ID_NAMES if x in known.columns)
    building_of = dict(zip(known[id_col], known["uid"]))
    d = F.locate(listings, polys, building_of, exact, polys.geometry.iloc[0].centroid, 8)
    put = d[d["how"] != ""].reset_index(drop=True)
    if put.empty:
        sys.exit("no apartment has a place on the map")
    box = frame(put.assign(n=1)[["x", "y", "n"]])
    sizes = listings["listing_id"].map(building_of).value_counts()
    many = sizes[sizes >= cfg["min_building"]].index
    buildings = [(n, exact[n].x, exact[n].y) for n in many if n in exact.index]
    unknown = [n for n in many if n not in exact.index]
    def inside(t):
        return [q for q in t if box[0] < q[1] < box[2] and box[1] < q[2] < box[3]]
    buildings, marks = inside(buildings), inside(checked(ROOT / cfg.get("landmarks", "catalogs/focus_points.csv"), polys.crs))
    marks = [(lab.get("landmarks", {}).get(n, n), x, y) for n, x, y in marks]

    # the places, and how many are near each apartment
    src_file, m = ROOT / cfg["places_file"], cfg["near_m"]
    x, y = put["x"], put["y"]
    wide = (min(box[0], x.min()) - m, min(box[1], y.min()) - m, max(box[2], x.max()) + m, max(box[3], y.max()) + m)
    places, out_n = O.read(src_file, cfg, wide, polys.crs, keep := SP.kept(ROOT, src.city))
    if places.empty:
        sys.exit("no Overture place in this area; check places_file")
    near = O.around(put[["x", "y"]].to_numpy(), places, m, cfg["groups"])
    homes = polys[polys["uid"].isin(put["uid"])]
    ordinary = O.around(O.random_points(homes.geometry.buffer(0), cfg["random_points"]), places, m, cfg["groups"])
    t = near.assign(uid=put["uid"])
    t = t[t["uid"] != ""].groupby("uid").median().join(t.groupby("uid").size().rename("n"))
    t = t.sort_values("n", ascending=False).reset_index()
    t["name"] = [(labels.get(u) or u).split(" | ")[0] for u in t["uid"]]
    drawn = places.cx[box[0]:box[2], box[1]:box[3]]

    def mine(s):
        return T.tr(s, mine=True)
    sources = [T.airbnb_credit(months, lang, period_text(months)), f"{lab.get('places_word', 'Places')}: {mine(cfg['places_source'])}.", f"{T.tr('Neighborhoods')}: {mine(pcfg['gis']['source'])}."]
    sources += [f"{T.tr('Locator')}: {mine(urban_file['source'])}."] if urban_file else []
    pcfg["labels"]["title"] = lab["title"]
    fill = {"m": f"{m:,}", "rows": min(cfg["table_rows"], len(t)), "random": cfg["random_points"], "off": int((d["how"] == "").sum()), "default": f"{out_n['default_point']:,}"}
    text = {"city": urban, "box": box, "sources": sources, "cite": citation(pcfg, ROOT), "logo": logo_path(ROOT, pcfg["signature"]),
            "subtitle": lab["subtitle"].format(n=f"{len(drawn):,}", period=T.period(months, lang, period_text(months))),
            "legend": lab["legend"].format(m=cfg["hexagon_m"]), "table_note": lab["table_note"].format(**fill),
            "conclusion": lab["conclusion"].format(apartments=f"{near['all'].median():,.0f}", ordinary=f"{ordinary['all'].median():,.0f}", **fill),
            "limits": lab["limits"].format(**fill) + (" " + lab["missing"].format(names=", ".join(unknown)) if unknown else "")}
    fig = draw(polys, drawn, buildings, marks, t.head(cfg["table_rows"]), text, cfg, pcfg)
    draw_place(fig, ROOT, src.city, pcfg["style"])

    city, enc, uid = src.city, pcfg["output"]["encoding"], src.uid_name
    out = ROOT / pcfg["output"]["dir"].format(city=city)
    out.mkdir(parents=True, exist_ok=True)
    stem = cfg["output"]["stem"].format(city=city, period=period) + ("" if a.lang == "en" else f"_{a.lang}")
    outputs = [out / f"{stem}.{f}" for f in pcfg["output"]["formats"]]
    for f in outputs:
        fig.savefig(f, dpi=pcfg["style"]["dpi"], facecolor=pcfg["style"]["surface"])
    csv = out / f"{stem}_neighborhoods.csv"
    t.rename(columns={"uid": uid, "name": "neighborhood", "n": "n_apartments"}).round(1).to_csv(csv, index=False, encoding=enc)
    outputs.append(csv)
    rec = base_record(SCRIPT, SCRIPT_VERSION, src)
    rec.update({"language": a.lang, "settings_used": cfg, "months_used": months, "exclusions": excluded,
                "places": {"path": str(src_file), "sha256": sha256(src_file), "obtained_from": cfg["obtained_from"], "used": len(places), "left_out": out_n, "keep_points": keep},
                "gis": [{"path": str(poly_path), "sha256": sha256(poly_path), "source": pcfg["gis"]["source"]}]
                + ([{**urban_file, "sha256": sha256(Path(urban_file["path"]))}] if urban_file else []),
                "median_places": {"apartments": float(near["all"].median()), "random_points": float(ordinary["all"].median())},
                "buildings_not_drawn": unknown, "outputs": [str(f) for f in outputs]})
    outputs.append(write_provenance(rec, out, stem))
    print(f"{SCRIPT} {SCRIPT_VERSION}: {len(places):,} places ({out_n['default_point']:,} on a default point and {out_n['duplicate']:,} repeated were left out)")
    for g in cfg["groups"]:                          # to check that labels.includes says what the data has
        kinds = places.loc[places["group"] == g, "label_path"].str.split(" > ").str[-1].value_counts()
        print(f"  {g}: " + ", ".join(f"{k} {v}" for k, v in kinds.head(10).items()) + (f", and {len(kinds) - 10} more kinds" if len(kinds) > 10 else ""))
    print(f"places within {m} m: typical apartment {near['all'].median():.0f}, random point {ordinary['all'].median():.0f}")
    print(t.head(cfg["table_rows"])[["name", "n", *cfg["groups"], "all"]].round(0).to_string(index=False))
    if unknown:
        print(f"not drawn, no exact position: {', '.join(unknown)}")
    for f in outputs:
        print("  wrote", Path(f).relative_to(ROOT))


if __name__ == "__main__":
    main()
