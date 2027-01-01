#!/usr/bin/env python3
"""poster_petals.py — the Airbnb apartments seen from one place: how many in each direction, and prices by distance.

Usage (from the project root):
    python scripts/poster_petals.py                        # the place in the config (focus)
    python scripts/poster_petals.py --focus Multiplaza --lang es
    python scripts/poster_petals.py --focus Multiplaza --without "La Era"      # to compare; also a building, or several
    python scripts/poster_petals.py --focus Multiplaza --bivariate     # rings of real kilometres; colour = how many and how much
    python scripts/poster_petals.py --find                 # look up the places without a position in OpenStreetMap

The places are in config/poster_petals.json; their positions in catalogs/focus_points.csv, where you check them.
Outputs: PNG/PDF, a CSV by direction, a CSV by distance, and a provenance JSON.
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
from inplot import bedrooms as BR  # noqa: E402
from inplot import building_map as B  # noqa: E402
from inplot import focus as F  # noqa: E402
from inplot import hexagons as H  # noqa: E402
from inplot import hexagons3d as H3  # noqa: E402
from inplot import language as T  # noqa: E402
from inplot import locator as L  # noqa: E402
from inplot import petals_rings as R  # noqa: E402
from inplot import lures as U  # noqa: E402
from inplot import map_data as D  # noqa: E402
from inplot import same_size as Z  # noqa: E402
from inplot import story as S  # noqa: E402
from inplot.signature import draw_place, logo_path, use_city  # noqa: E402
from inplot.source import Source, poster_config, sha256, slug  # noqa: E402
from inplot.poster_map import Scale  # noqa: E402
from inplot.poster_petals import draw  # noqa: E402
from poster_map import citation, palette_credit, period_text  # noqa: E402

SCRIPT, SCRIPT_VERSION = "poster_petals.py", "2.3.0"


def read(path):
    if not path.exists():
        sys.exit(f"missing {path.relative_to(ROOT)}")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def translate(cfg, pcfg, lang):
    es = lang.get("poster_petals")
    if not es:
        return
    cfg["labels"].update(es.get("labels", {}))
    for name, p in cfg["places"].items():
        p["label"] = es.get("places", {}).get(name, p.get("label", name))
    pcfg["labels"].update(lang.get("poster_map", {}).get("labels", {}))
    loc = pcfg.get("locator")
    if lang.get("locator") and loc is not False:
        pcfg["locator"] = {**(loc if isinstance(loc, dict) else {}), "label": lang["locator"]}


def fill(text, a_el, **k):
    """Fills in a text; in Spanish, 'de el' and 'a el' become 'del' and 'al'."""
    out = text.format(**k).replace("..", ".")
    return out.replace(" de el ", " del ").replace(" a el ", " al ") if a_el else out


def shown(v: float) -> int:
    return int(f"{v:.0f}")


def size_words(rows, lab, es, name, km):
    """The sentences beside the graph by bedrooms; the numbers decide which one."""
    ok = [r for r in rows[1:] if r["enough"]]
    if not ok:
        return [(lab["size_few"], {})]
    more = sum(r["gap"] > 0 for r in ok)
    key = "size_yes" if more == len(ok) else "size_no" if more == 0 else "size_mixed"
    out = [(fill(lab[key], es, km=km, focus=name, more=more, of=len(ok)), {"size": 1.25, "bold": True, "accent": True})]
    for r in ok:
        gap = shown(r["near"].median()) - shown(r["far"].median())        # of the numbers on the graph, so that they agree
        word = lab["gap_more" if gap > 0 else "gap_less" if gap < 0 else "gap_same"].format(size=lab["sizes"].get(r["size"], r["size"]), gap=abs(gap))
        out.append((word, {}))
    unsure = [r for r in ok if not (r["low"] > 0 or r["high"] < 0)]       # the interval has 0 inside, or there is none
    if unsure:
        which = ", ".join(lab.get("sizes_long", lab["sizes"]).get(r["size"], r["size"]) for r in unsure)
        out.append((lab["size_chance_all" if len(unsure) == len(ok) else "size_chance"].format(sizes=which), {"size": 0.92, "bold": True}))
    return out + [(fill(lab["size_limit"], es, focus=name), {"size": 0.86})]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="config/poster_petals.json")
    ap.add_argument("--focus", help="the place in the centre, e.g. Multiplaza")
    ap.add_argument("--find", action="store_true", help="look up the places without a position in OpenStreetMap")
    ap.add_argument("--without", nargs="+", metavar="NAME", default=[], help="leave out these neighborhoods or buildings")
    ap.add_argument("--bivariate", action="store_true", help="rings of real kilometres: colour = number of apartments and price together")
    ap.add_argument("--city")
    ap.add_argument("--months", nargs="+", metavar="YYYY_MM")
    ap.add_argument("--palette", help="source:name, e.g. custom:burdeos_crema")
    ap.add_argument("--lang", default="en", help="language of the poster: en, or a file in config/languages, e.g. es")
    a = ap.parse_args()
    cfg = read(ROOT / a.config)
    points = F.points(ROOT / cfg["points"], cfg["places"])
    if a.find:
        F.find(ROOT / cfg["points"], points, cfg["search"])
        return
    if cfg["petals"] not in (8, 16):
        sys.exit("petals must be 8 or 16")
    if cfg["distance_km"] != sorted(set(cfg["distance_km"])) or not cfg["distance_km"] or cfg["distance_km"][0] <= 0:
        sys.exit("distance_km must go up, e.g. [1, 2, 3, 5]")
    pcfg, lang = poster_config(ROOT, cfg["poster_config"], a.city), T.load(ROOT, a.lang)
    for k in ("folder", "file", "source"):
        if "TO FILL IN" in str(pcfg["gis"][k]):
            sys.exit(f"fill in gis.{k} in {cfg['poster_config']} first")
    poly_path = D.gis_path(ROOT, pcfg, pcfg["gis"]["file"])
    c, point = F.centre(points, a.focus or cfg["focus"], ROOT / cfg["points"], pcfg["map"]["metric_crs"])
    translate(cfg, pcfg, lang)
    if a.bivariate:
        if a.palette:
            sys.exit("--bivariate has its own nine colours (hexagons_bivariate.colors in config/poster_map.json), not --palette")
        cfg["labels"].update(cfg["labels"]["bivariate"])
    lab, name = cfg["labels"], cfg["places"].get(point["name"], {}).get("label", point["name"])
    pcfg["period"] = {**pcfg["period"], "by": "year", **({"only_months": a.months} if a.months else {})}
    if a.palette:
        pcfg["palette"]["spec"] = a.palette

    src = Source(ROOT, pcfg)
    use_city(ROOT, src.city, cfg, pcfg)
    prices, labels, excluded = src.prices, src.labels, src.excluded
    period, months = D.periods(prices, pcfg)[0]
    listings = D.listing_prices(D.of_type(prices, cfg["type"], pcfg), months, pcfg)
    if listings.empty:
        sys.exit(f"no listings of type {cfg['type']} in the chosen months")
    known, home, _ = src.buildings(prices)
    id_col = next(x for x in D.ID_NAMES if x in known.columns)
    listings, left = F.leave_out(listings, a.without, labels, dict(zip(known[id_col], known["uid"])))
    polys = D.load_polygons(poly_path, pcfg)
    urban, urban_file = L.city_layer(ROOT, pcfg, polys)

    # buildings with a position of their own are measured from there
    pos = B.positions(src.points, pd.Series(dtype=int), home, labels, src.names)
    exact = gpd.GeoSeries.from_xy(pos["lon"].astype(float), pos["lat"].astype(float), crs=4326).set_axis(pos.index).to_crs(polys.crs)
    d = F.locate(listings, polys, dict(zip(known[id_col], known["uid"])), exact, c, cfg["petals"])
    t = F.petals(d, cfg["petals"], pcfg["min_listings"])
    by, most, least = cfg.get("names_by", "building"), cfg.get("names_per_petal", 2), pcfg["min_listings"]
    if by not in ("building", "neighborhood"):
        sys.exit("names_by must be building or neighborhood")
    t["neighborhoods"] = F.main_places(d, cfg["petals"], "uid", {u: S.short(n.split(" | ")[0], cfg["short_names"]) for u, n in labels.items()}, most, least)
    t["buildings"] = F.main_places(d.assign(building=d["listing_id"].map(dict(zip(known[id_col], known["uid"])))), cfg["petals"], "building", {}, most, least)
    t["of_buildings"] = [by == "building" and bool(x) for x in t["buildings"]]       # without a known building, the neighborhoods
    t["names"] = [x if ok else y for x, y, ok in zip(t["buildings"], t["neighborhoods"], t["of_buildings"])]
    spots = F.spots(d.assign(building=d["listing_id"].map(dict(zip(known[id_col], known["uid"])))), t.loc[t["of_buildings"], "names"])
    t["names"] = [[f"{q} · {spots[q][2]:.1f} km" if ok and q in spots else q for q in x] for x, ok in zip(t["names"], t["of_buildings"])]
    if not t["n"].sum():
        sys.exit("no apartment has a direction from this place")
    rings = None
    if a.bivariate:
        pieces, beyond = R.cells(d, cfg["petals"], cfg["distance_km"], pcfg["min_listings"])
        rings = {"b": R.settings(cfg, pcfg), "cells": pieces}
    rows = F.bands(d, cfg["distance_km"], lab) + [(lab["city"], d["price"])]

    table = D.summary(listings, labels, pcfg, "price")
    homes = D.close_gaps(polys.merge(table, on="uid", how="inner"), pcfg["map"].get("close_gaps_m", 15))
    layers, layer_files = [], []
    for x in pcfg["gis"].get("extra_layers", []):
        path = D.gis_path(ROOT, pcfg, x["file"])
        layers.append((x, D.read_gis(path, x.get("layer"), pcfg["map"]["metric_crs"])))
        layer_files.append({"path": str(path), "sha256": sha256(path), "source": x["source"]})
    library = ROOT / pcfg["palette"]["library"]
    medians = pd.concat([t["median"], pd.Series([v.median() for _, v in rows if len(v) >= pcfg["min_listings"]])]).dropna()
    if medians.empty:
        sys.exit(f"no direction has {pcfg['min_listings']} apartments; add months")
    try:
        sc = Scale(medians, int(t["n"].max()), {**pcfg, "class_step_usd": cfg.get("class_step_usd", 5)}, library)
        colours = H3.price_colors(sc, H.colors(H.settings(pcfg), None, library), bool(a.palette))
    except (KeyError, ValueError, ImportError) as exc:
        sys.exit(f"Error: {exc.args[0] if exc.args else exc}")

    def mine(s):
        return T.tr(s, mine=True)
    es = a.lang == "es"
    lab["title"], lab["subtitle"] = fill(lab["title"], es, focus=name), fill(lab["subtitle"], es, focus=name, period=T.period(months, lang, period_text(months)))
    km, placed = cfg["near_km"], d[d["how"] != ""]
    near, far = placed.loc[placed["km"] < km, "price"], placed.loc[placed["km"] >= km, "price"]
    enough = min(len(near), len(far)) >= pcfg["min_listings"]
    centre_n = int((d["petal"] == -1).fillna(False).sum())
    how = d["how"].value_counts()
    limits = lab["limits"].format(exact=how.get("building", 0), approx=how.get("neighborhood", 0), off=how.get("", 0))
    if a.bivariate and beyond:
        limits += " " + lab["beyond"].format(n=beyond, km=f"{cfg['distance_km'][-1]:g}")
    if by == "building" and not a.bivariate:
        lab["how_to_read"] = lab["how_to_read_buildings"]
    if by == "building":
        if any(x and not ok for x, ok in zip(t["names"], t["of_buildings"])):
            limits += " " + lab["no_building"].format(least=least)
    if centre_n:
        limits += " " + fill(T.pick(lab, "centre", centre_n), es, n=centre_n, focus=name)
    if left:
        lab["subtitle"] += " · " + lab["without"].format(names=", ".join(n for n, _ in left))
        limits += " " + lab["left_out"].format(names=", ".join(f"{n} ({k})" for n, k in left))
    sources = [T.airbnb_credit(months, lang, period_text(months)), f"{T.tr('Neighborhoods')}: {mine(pcfg['gis']['source'])}."] + [f"{mine(x['name'])}: {mine(x['source'])}." for x, _ in layers]
    sources += [f"{T.tr('Locator')}: {mine(urban_file['source'])}."] if urban_file else []
    sources += [f"{name[:1].upper() + name[1:]}: {mine(point['source'])}."] if point["source"] else []
    credit = palette_credit(a.palette, library) if a.palette else ""
    sources += [f"{T.tr('Colours')}: {credit}."] if credit else []
    skipped = [x for x in pcfg["period"].get("skip_months", []) if x in set(prices["month"]) and x not in months]
    if skipped and not a.months:
        sources.insert(0, f"{T.tr('Not used')}: {', '.join(T.period([x], lang, period_text([x])) for x in skipped)} ({mine(pcfg['period']['skip_reason'])}).")
    logo = logo_path(ROOT, pcfg["signature"])
    pcfg["labels"]["title"] = lab["title"]
    dirs = lab["directions"][:: 16 // cfg["petals"]]
    lcfg = read(ROOT / cfg["lures_config"])
    titles, _, _ = U.listing_lures(prices, src, months, {**lcfg, "type": cfg["type"], "leave_out": []})
    promise = next((p.get("promise", n) for n, p in cfg["places"].items() if n == point["name"]), point["name"])
    lure = F.named_in_titles(d, titles, promise, km)
    if lure is None:
        print(f"no note about the titles: {promise!r} is not in the attractors catalog, or no title names it")
    lure_text = fill(lab["lure"], es, focus=name, km=km, n=lure["n"], **{k: f"{lure[k]:.0f}" for k in ("near", "far", "city")}) if lure else ""
    if lure and lure["near"] < cfg.get("lure_from", 0):
        lab["lure_title"] = lab["lure_title_few"]
        lure_text = fill(lab["lure_few"], es, focus=name, km=km, n=lure["n"], near=f"{lure['near']:.0f}", far=f"{lure['far']:.0f}")
    sizes, size_text = [], []
    if cfg.get("compare_bedrooms", True):
        beds = BR.split(prices[prices["type"] == cfg["type"]], src.cards, ROOT, months, src.columns, cfg["top_bedrooms"])
        building = placed["listing_id"].map(dict(zip(known[id_col], known["uid"])))
        sized = placed.assign(beds=placed["listing_id"].map(dict(zip(beds[id_col], beds["type"]))), spot=building.fillna(placed["uid"]))
        sizes = Z.compare(sized, km, [*map(str, range(1, cfg["top_bedrooms"])), f"{cfg['top_bedrooms']}+"], pcfg["min_listings"])
        size_text = size_words(sizes, lab, es, name, km)
    text = {"rings": rings, "spots": [(x, y) for x, y, _ in spots.values()], "sizes": sizes, "size_text": size_text, "near_far": [fill(lab[k], es, km=km, focus=name) for k in ("near", "far")],
            "size_note": fill(lab["size_note"], es, min_n=pcfg["min_listings"], whis=pcfg["whisker_iqr"]),
            "city": urban, "focus": name, "lure": lure_text, "limits": limits, "sources": sources, "cite": citation(pcfg, ROOT).replace("..", "."), "logo": logo,
            "conclusion": fill(lab["conclusion" if enough else "conclusion_few"], es, near=f"{len(near) / len(placed) * 100:.0f}", km=km, focus=name,
                               near_price=f"{near.median():.0f}", far_price=f"{far.median():.0f}")}
    for uid, n, p, q in F.on_the_line(placed, c, cfg["petals"]):
        print(f"WARNING: {labels.get(uid, uid)} ({n} apartments) is almost on the line between {dirs[p]} and {dirs[q]}: if the centre moves a little, "
              "it changes petal. Don't build a conclusion on those two")
    box = F.frame(d, c, (cfg["map_km"] or 0) * 1000)
    fig = draw(polys, homes, layers, c, box, t, rows, sc, colours, text, cfg, pcfg)
    draw_place(fig, ROOT, src.city, pcfg["style"])

    city, enc = src.city, pcfg["output"]["encoding"]
    out = ROOT / pcfg["output"]["dir"].format(city=city)
    out.mkdir(parents=True, exist_ok=True)
    stem = cfg["output"]["stem"].format(city=city, period=period, focus=slug(point["name"]).replace(" ", "_")) + ("_bivariate" if a.bivariate else "") + (f"_without_{slug(' '.join(n for n, _ in left))}" if left else "") + ("" if a.lang == "en" else f"_{a.lang}")
    outputs = [out / f"{stem}.{f}" for f in pcfg["output"]["formats"]]
    for p in outputs:
        fig.savefig(p, dpi=pcfg["style"]["dpi"], facecolor=pcfg["style"]["surface"])
    min_n = pcfg["min_listings"]
    c1, c2 = out / f"{stem}_directions.csv", out / f"{stem}_distances.csv"
    t.assign(direction=dirs, main_buildings=t["buildings"].str.join("; "), main_neighborhoods=t["neighborhoods"].str.join("; ")).rename_axis("petal").reset_index()[["direction", "n", "median", "main_buildings", "main_neighborhoods"]].round(2).to_csv(c1, index=False, encoding=enc)
    dist = pd.DataFrame([{"distance": n, "n": len(v), **({q: v.quantile(x) for q, x in (("q1", .25), ("median", .5), ("q3", .75))} if len(v) >= min_n else {})} for n, v in rows])
    dist.round(2).to_csv(c2, index=False, encoding=enc)
    outputs += [c1, c2]
    if rings:
        c4, limit = out / f"{stem}_pieces.csv", [0, *cfg["distance_km"]]
        pieces.assign(direction=[dirs[p] for p in pieces["petal"]], from_km=[limit[r] for r in pieces["ring"]], to_km=[limit[r + 1] for r in pieces["ring"]])[
            ["direction", "from_km", "to_km", "n", "median"]].round(2).to_csv(c4, index=False, encoding=enc)
        outputs.append(c4)
    if sizes:
        c3 = out / f"{stem}_bedrooms.csv"
        by_size = Z.table(sizes, min_n)
        by_size.round(2).to_csv(c3, index=False, encoding=enc)
        outputs.append(c3)
    rec = base_record(SCRIPT, SCRIPT_VERSION, src)
    rec.update({"language": a.lang, "settings_used": cfg, "focus": point, "left_out": [{"name": n, "apartments": k} for n, k in left], "months_used": months, "exclusions": excluded,
                "gis": [{"path": str(poly_path), "sha256": sha256(poly_path), "source": pcfg["gis"]["source"]}] + layer_files
                + ([{**urban_file, "sha256": sha256(Path(urban_file["path"]))}] if urban_file else []),
                "scale": {"colors": colours, "price_edges_usd": [float(e) for e in sc.edges]},
                "named_in_titles": lure,
                "near": {"km": km, "n": len(near), "median": float(near.median()), "far_n": len(far), "far_median": float(far.median())},
                "counts": {"listings": len(d), "from_building": int(how.get("building", 0)), "from_neighborhood": int(how.get("neighborhood", 0)),
                           "no_place": int(how.get("", 0)), "no_direction": centre_n}, "outputs": [str(p) for p in outputs]})
    outputs.append(write_provenance(rec, out, stem))
    print(f"{SCRIPT} {SCRIPT_VERSION}: {len(d)} listings around {point['name']}, months {', '.join(months)}")
    print(dist.round(1).to_string(index=False))
    if sizes:
        print(f"\nless than {km:g} km against farther out, by bedrooms (difference: 95% interval, taking whole buildings and neighborhoods):")
        print(by_size.round(1).to_string(index=False))
    for p in outputs:
        print("  wrote", Path(p).relative_to(ROOT))


if __name__ == "__main__":
    main()
