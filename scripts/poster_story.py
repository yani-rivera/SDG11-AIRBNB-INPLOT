#!/usr/bin/env python3
"""poster_story.py — one hexagon per neighborhood or building (size = apartments, colour = price) and texts that tell its story.

Usage (from the project root):
    python scripts/poster_story.py
    python scripts/poster_story.py --by-building                    # one hexagon per building
    python scripts/poster_story.py --lang es
    python scripts/poster_story.py --palette custom:burdeos_crema --months 2026_08

The boxes are in config/poster_story.json (Spanish: config/languages/es.json); their numbers come from the data.
Outputs: PNG/PDF, a CSV and a GeoPackage by neighborhood or building, and a provenance JSON.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path = [p for p in sys.path if Path(p or ".").resolve() != Path(__file__).resolve().parent]
sys.path.insert(0, str(ROOT))
sys.path.append(str(ROOT / "scripts"))

from inplot.provenance import base_record, write_provenance  # noqa: E402
from inplot import building_map as B  # noqa: E402
from inplot import hexagons as H  # noqa: E402
from inplot import hexagons3d as H3  # noqa: E402
from inplot import language as T  # noqa: E402
from inplot import locator as L  # noqa: E402
from inplot import map_data as D  # noqa: E402
from inplot import story as S  # noqa: E402
from inplot.signature import draw_place, logo_path, use_city  # noqa: E402
from inplot.source import Source, poster_config, sha256  # noqa: E402
from inplot.poster_map import Scale  # noqa: E402
from inplot.poster_story import draw  # noqa: E402
from poster_map import citation, palette_credit, period_text  # noqa: E402

SCRIPT, SCRIPT_VERSION = "poster_story.py", "2.1.1"


def read(path):
    if not path.exists():
        sys.exit(f"missing {path.relative_to(ROOT)}")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def translate(cfg, pcfg, lang):
    """The texts of the language file; its boxes are matched by the name of the place."""
    es = lang.get("poster_story")
    if not es:
        return
    cfg["labels"].update(es.get("labels", {}))
    for b in cfg["boxes"]:
        b.update(es.get("boxes", {}).get(b["place"], {}))
        if b["place"] not in es.get("boxes", {}):
            print(f"WARNING: box {b['place']!r} has no translation, left in English")
    pcfg["labels"].update(lang.get("poster_map", {}).get("labels", {}))


def use_buildings(cfg, lang):
    """The settings and texts of the poster by building take the place of the usual ones."""
    b, es = cfg["building"], lang.get("poster_story", {}).get("building", {})
    cfg["labels"].update({**b["labels"], **es.get("labels", {})})
    cfg["boxes"] = [{**x, **es.get("boxes", {}).get(x["pick"], {})} for x in b["boxes"]]
    cfg.update({k: b[k] for k in ("graph_from", "name_from")})
    cfg["output"] = {**cfg["output"], "stem": cfg["output"]["stem"] + "_buildings"}


def by_building(prices, listings, src, polys, months, cfg, pcfg):
    """Listings with uid = building ("" when it is not known), and one point per building. The city keeps all its listings."""
    known, home, report = src.buildings(prices)
    of = D.listing_prices(D.of_type(known, cfg["type"], pcfg), months, pcfg).set_index("listing_id")["uid"]
    listings = listings.assign(uid=listings["listing_id"].map(of).fillna(""))
    table = D.summary(listings, {}, pcfg, "price")
    if table["price_shown"].sum() == 0:
        sys.exit(f"no building has {pcfg['min_listings']} listings")
    place = B.positions(src.points, table.set_index("uid")["n_listings"].sort_values(ascending=False), home, src.labels, src.names)
    points = B.to_points(table, place, home, polys)
    points["in_neighborhood"] = [(src.labels.get(u) or u).split(" | ")[0] for u in points["SDG11UID"]]
    return listings, table, points, report


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="config/poster_story.json")
    ap.add_argument("--city")
    ap.add_argument("--months", nargs="+", metavar="YYYY_MM")
    ap.add_argument("--by-building", action="store_true", help="one hexagon per building instead of per neighborhood")
    ap.add_argument("--palette", help="source:name, e.g. custom:burdeos_crema")
    ap.add_argument("--lang", default="en", help="language of the poster: en, or a file in config/languages, e.g. es")
    a = ap.parse_args()
    cfg = read(ROOT / a.config)
    pcfg, lcfg = poster_config(ROOT, cfg["poster_config"], a.city), read(ROOT / cfg["lures_config"])
    lang = T.load(ROOT, a.lang)
    for k in ("folder", "file", "source"):
        if "TO FILL IN" in str(pcfg["gis"][k]):
            sys.exit(f"fill in gis.{k} in {cfg['poster_config']} first")
    translate(cfg, pcfg, lang)
    if a.by_building:
        use_buildings(cfg, lang)
    pcfg["period"] = {**pcfg["period"], "by": "year", **({"only_months": a.months} if a.months else {})}
    spec = a.palette or cfg["palette"]
    if spec:
        pcfg["palette"]["spec"] = spec

    src = Source(ROOT, pcfg)
    use_city(ROOT, src.city, cfg, pcfg)
    prices, labels, excluded = src.prices, src.labels, src.excluded
    period, months = D.periods(prices, pcfg)[0]
    listings = D.listing_prices(D.of_type(prices, cfg["type"], pcfg), months, pcfg)
    if listings.empty:
        sys.exit(f"no listings of type {cfg['type']} in the chosen months")
    table = D.summary(listings, labels, pcfg, "price")

    poly_path = D.gis_path(ROOT, pcfg, pcfg["gis"]["file"])
    polys = D.load_polygons(poly_path, pcfg)
    urban, urban_file = L.city_layer(ROOT, pcfg, polys)
    points, known_report = None, None
    if a.by_building:
        listings, table, points, known_report = by_building(prices, listings, src, polys, months, cfg, pcfg)
        m = points[points["price_shown"]].copy()
    else:
        m = polys.merge(table[table["price_shown"]], on="uid", how="inner")
    if m.empty:
        sys.exit("no neighborhood with a price matches the polygons; check gis.join_column and min_listings")
    table = table.assign(on_map=table["uid"].isin(set(points["uid"] if a.by_building else polys["uid"])))
    if a.by_building:
        values, whole = S.building_numbers(listings, points)
    else:
        values, whole = S.numbers(listings, table[table["on_map"]], prices, src, months, lcfg, cfg["type"])
    boxes = S.boxes(cfg, table[table["on_map"]], values)
    layers, layer_files = [], []
    for x in pcfg["gis"].get("extra_layers", []):
        path = D.gis_path(ROOT, pcfg, x["file"])
        layers.append((x, D.read_gis(path, x.get("layer"), pcfg["map"]["metric_crs"])))
        layer_files.append({"path": str(path), "sha256": sha256(path), "source": x["source"]})
    library = ROOT / pcfg["palette"]["library"]
    try:
        sc = Scale(m["median"], int(m["n_listings"].max()), pcfg, library)
        colours = H3.price_colors(sc, H.colors(H.settings(pcfg), None, library), bool(spec))
    except (KeyError, ValueError, ImportError) as exc:
        sys.exit(f"Error: {exc.args[0] if exc.args else exc}")

    mine = lambda s: T.tr(s, mine=True)                                                # noqa: E731
    sources = [T.airbnb_credit(months, lang, period_text(months)), f"{T.tr('Neighborhoods')}: {mine(pcfg['gis']['source'])}."] + [f"{mine(x['name'])}: {mine(x['source'])}." for x, _ in layers]
    sources += [f"{T.tr('Locator')}: {mine(urban_file['source'])}."] if urban_file else []
    credit = palette_credit(spec, library) if spec else ""
    sources += [f"{T.tr('Colours')}: {credit}."] if credit else []
    skipped = [x for x in pcfg["period"].get("skip_months", []) if x in set(prices["month"]) and x not in months]
    if skipped and not a.months:
        sources.insert(0, f"{T.tr('Not used')}: {', '.join(T.period([x], lang, period_text([x])) for x in skipped)} ({mine(pcfg['period']['skip_reason'])}).")
    logo = logo_path(ROOT, pcfg["signature"])
    pcfg["labels"]["title"] = cfg["labels"]["title"]
    text = {"city": urban, "period": T.period(months, lang, period_text(months)), "sources": sources, "cite": citation(pcfg, ROOT),
            "off": int((listings["uid"].eq("") if a.by_building else ~listings["uid"].isin(polys["uid"]) | listings["uid"].eq("")).sum()), "logo": logo}
    if a.by_building:                                # a known building, but nobody knows where it is
        text["no_place"] = int((~listings["uid"].isin(points["uid"]) & listings["uid"].ne("")).sum())
        low = [b for b in B.complexes(src.points, src.names) if b in set(m["uid"])]
        text["more"] = T.tr("{names}: a complex of low buildings, not a tower.").format(names=", ".join(low)) if low else ""
    if a.by_building and (n := int(m["position"].eq("approximate").sum())):
        cfg["labels"]["limits"] += " " + T.pick(cfg["labels"], "approximate", n).format(n=n)
    extent = D.frame([m], pcfg["map"]["pad_share"])
    fig = draw(polys, m, listings, extent, layers, sc, colours, boxes, text, cfg, pcfg)
    draw_place(fig, ROOT, src.city, pcfg["style"], 0.8, 0.42)

    city, enc, uid = src.city, pcfg["output"]["encoding"], src.uid_name
    out = ROOT / pcfg["output"]["dir"].format(city=city)
    out.mkdir(parents=True, exist_ok=True)
    stem = cfg["output"]["stem"].format(city=city, period=period) + ("" if a.lang == "en" else f"_{a.lang}")
    outputs = [out / f"{stem}.{f}" for f in pcfg["output"]["formats"]]
    for p in outputs:
        fig.savefig(p, dpi=pcfg["style"]["dpi"], facecolor=pcfg["style"]["surface"])
    csv, gpkg = out / f"{stem}.csv", out / f"{stem}.gpkg"
    names_out = {"uid": uid}
    if a.by_building:                                # the name is the building; its neighborhood goes in its own column
        where = points.set_index("uid")
        table = table.assign(neighborhood=table["uid"].map(where["in_neighborhood"]), SDG11UID=table["uid"].map(where["SDG11UID"]),
                             position=table["uid"].map(where["position"]))
        m = m.assign(neighborhood=m["in_neighborhood"]).drop(columns="in_neighborhood")
        names_out = {"uid": "building"}
    table.rename(columns=names_out).round(2).to_csv(csv, index=False, encoding=enc)
    gpkg.unlink(missing_ok=True)
    m.rename(columns=names_out).to_file(gpkg, layer="buildings" if a.by_building else "neighborhoods", driver="GPKG")
    outputs += [csv, gpkg]
    rec = base_record(SCRIPT, SCRIPT_VERSION, src)
    rec.update({"language": a.lang, "settings_used": cfg, "months_used": months, "exclusions": excluded,
                "gis": [{"path": str(poly_path), "sha256": sha256(poly_path), "source": pcfg["gis"]["source"]}] + layer_files
                + ([{**urban_file, "sha256": sha256(Path(urban_file["path"]))}] if urban_file else []),
                "scale": {"colors": colours, "price_edges_usd": [float(e) for e in sc.edges]},
                "by": "building" if a.by_building else "neighborhood", "buildings": known_report,
                "boxes": [{"place": b["name"], "text": b["text"]} for b in boxes], "city_values": whole,
                "counts": {"listings": len(listings), "off_map": text["off"], "building_without_position": text.get("no_place"), "buildings" if a.by_building else "neighborhoods": len(m)}, "outputs": [str(p) for p in outputs]})
    outputs.append(write_provenance(rec, out, stem))
    print(f"{SCRIPT} {SCRIPT_VERSION}: {len(listings)} listings, {len(m)} {'buildings' if a.by_building else 'neighborhoods'}, months {', '.join(months)}")
    for p in outputs:
        print("  wrote", Path(p).relative_to(ROOT))


if __name__ == "__main__":
    main()
