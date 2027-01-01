#!/usr/bin/env python3
"""poster_map.py — Airbnb poster with one or more panels: maps by neighborhood (SDG11UID) and graphs.

Usage (from the project root):
    python scripts/poster_map.py                                   # the panels in the config, whole year
    python scripts/poster_map.py --by month                        # one poster per month, same scale
    python scripts/poster_map.py --months 2026_08                  # only that month
    python scripts/poster_map.py --panels map:Apartment map:House  # choose the panels here
    python scripts/poster_map.py --panels map:Apartment box:Apartment trend:Apartment bar:Room
    python scripts/poster_map.py --palette custom:burdeos_crema
    python scripts/poster_map.py --by-building                     # buildings instead of neighborhoods
    python scripts/poster_map.py --by-building --waves             # with rings around each building
    python scripts/poster_map.py --hexagons                        # listings by neighborhood, only colours
    python scripts/poster_map.py --hexagons --3d                   # the same, with the price as height
    python scripts/poster_map.py --hexagons --3d --swap            # height = listings, colour = price
    python scripts/poster_map.py --hexagons --bivariate            # flat: price and listings in one colour
    python scripts/poster_map.py --by-building --waves --lang es   # any of them in Spanish

Prices follow the aggregation config and config/exclusions.csv, as in chart_uid_box.py.
Outputs: PNG/PDF, CSV (utf-8-sig), GeoPackage (one layer per type) and a provenance JSON.
Neighborhoods with fewer than min_listings keep their count; their prices are left out of every output.
"""
import argparse
import sys
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path = [p for p in sys.path if Path(p or ".").resolve() != Path(__file__).resolve().parent]
sys.path.insert(0, str(ROOT))

from inplot.provenance import base_record, write_provenance  # noqa: E402
from inplot.palettes.library import load_library  # noqa: E402
from inplot.palettes.sources import SHORT_CITATIONS  # noqa: E402
from inplot import building_map as B  # noqa: E402
from inplot import hexagons as H  # noqa: E402
from inplot import hexagons3d as H3  # noqa: E402
from inplot import hexagons_bivariate as HB  # noqa: E402
from inplot import language as T  # noqa: E402
from inplot import locator as L  # noqa: E402
from inplot import map_data as D  # noqa: E402
from inplot.signature import draw_place, logo_path, use_city  # noqa: E402
from inplot.source import Source, poster_config, sha256, slug  # noqa: E402
from inplot import waves as V  # noqa: E402
from inplot import wages as W  # noqa: E402
from inplot import far_building as F  # noqa: E402
from inplot.poster_map import Scale, draw  # noqa: E402

tr = T.tr
SCRIPT, SCRIPT_VERSION = "poster_map.py", "2.1.0"


def citation(cfg, root):
    """Author (year). Title of the poster. The project and its version, and its DOI when it has one: from CITATION.cff."""
    if cfg.get("cite"):
        return cfg["cite"]
    c = yaml.safe_load((root / "CITATION.cff").read_text(encoding="utf-8"))
    who = "; ".join(f"{a.get('family-names', a.get('name', ''))}, {a.get('given-names', '')}".strip(", ") for a in c["authors"])
    out = f"{who} ({str(c['date-released'])[:4]}). {cfg['labels']['title']}{'' if cfg['labels']['title'][-1] in '.?!' else '.'} {c['title']}, {T.tr('version')} {c['version']}."
    out += f" https://doi.org/{c['doi']}." if c.get("doi") else ""
    return out + f" {cfg.get('poster_license', 'CC BY 4.0')}."


def palette_credit(spec, library):
    src, _, name = spec.partition(":")
    if src == "custom":
        src = str(load_library(library).get(name, {}).get("derived_from", "")).partition(":")[0]
    return SHORT_CITATIONS.get(src, "")


def period_text(months):
    names = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
             "November", "December"]
    a, b = months[0], months[-1]
    if a == b:
        return f"{names[int(a[5:]) - 1]} {a[:4]}"
    return f"{names[int(a[5:]) - 1]}{'' if a[:4] == b[:4] else ' ' + a[:4]} to {names[int(b[5:]) - 1]} {b[:4]}"


def translate_labels(cfg, a, lang):
    """Titles and captions of the chosen poster, from the language file."""
    es = lang.get("poster_map")
    if not es:
        return
    w = V.settings(cfg)
    kinds = [("building", a.by_building), ("waves", a.waves), ("waves_no_boxplot", a.waves and not w["boxplot"]),
             ("hexagons", a.hexagons), ("3d", a.three_d), ("swap", a.swap), ("bivariate", a.bivariate)]
    for part in ["labels"] + [k for k, on in kinds if on]:
        cfg["labels"].update(es.get(part, {}))
    cfg["labels"]["how_to_read"] = cfg["labels"]["how_to_read"].format(step=f"{w['step_m']:g}", reach=f"{2 * w['max_m']:,.0f}",
                                                                      min_n=cfg["min_listings"])
    loc = cfg.get("locator")
    if loc is not False:
        cfg["locator"] = {**(loc if isinstance(loc, dict) else {}), "label": lang["locator"]}


def read_args():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="config/poster_map.json")
    ap.add_argument("--city")
    ap.add_argument("--year")
    ap.add_argument("--by", choices=["year", "month"])
    ap.add_argument("--months", nargs="+", metavar="YYYY_MM", help="use exactly these months")
    ap.add_argument("--panels", nargs="+", metavar="SHOW:TYPE", help="e.g. map:House box:House")
    ap.add_argument("--by-building", action="store_true", help="one circle and one row per building")
    ap.add_argument("--waves", action="store_true", help="with --by-building: rings around each building, and distances")
    ap.add_argument("--hexagons", action="store_true", help="a map of hexagons with the number of listings")
    ap.add_argument("--3d", dest="three_d", action="store_true", help="with --hexagons: height = median price")
    ap.add_argument("--swap", action="store_true", help="with --3d: height = listings, colour = price")
    ap.add_argument("--bivariate", action="store_true", help="with --hexagons: colour = price and number of listings together")
    ap.add_argument("--palette", help="source:name, e.g. custom:burdeos_crema")
    ap.add_argument("--lang", default="en", help="language of the poster: en, or a file in config/languages, e.g. es")
    a = ap.parse_args()
    cfg = poster_config(ROOT, a.config, a.city)
    if a.year:
        cfg["period"]["year"] = a.year
    if a.by:
        cfg["period"]["by"] = a.by
    if a.months:
        cfg["period"]["only_months"] = a.months
    if a.palette:
        cfg["palette"]["spec"] = a.palette
    if a.waves and not a.by_building:
        sys.exit("--waves needs --by-building")
    if a.hexagons and (a.by_building or a.panels):
        sys.exit("--hexagons is its own map: use it without --by-building or --panels")
    if a.three_d and not a.hexagons:
        sys.exit("--3d needs --hexagons")
    if a.swap and not a.three_d:
        sys.exit("--swap needs --hexagons --3d")
    if a.bivariate and (not a.hexagons or a.three_d):
        sys.exit("--bivariate needs --hexagons, without --3d")
    if a.bivariate and a.palette:
        sys.exit("--bivariate has its own nine colours: change them in hexagons_bivariate.colors, not with --palette")
    cfg["show_biv"] = a.bivariate
    cfg["swap"], cfg["own_palette"] = a.swap, bool(a.palette)
    cfg["show_waves"], cfg["show_hex"], cfg["show_3d"] = a.waves, a.hexagons, a.three_d
    if a.hexagons:
        cfg["panels"] = [{"show": "hex", "type": (cfg.get("hexagons") or {}).get("type", cfg["all_label"])}]
        cfg["style"]["panel_height_in"] = 15
        cfg["labels"].update({"title": "Where the City Opens Its Doors",
                              "subtitle": "Airbnb listings by neighborhood, {period}",
                              "how_to_read": "Stronger colour = more listings.",
                              "limits": "Listings from Airbnb pages gathered by hand: the ones captured, not all that exist.",
                              **(cfg.get("hexagons") or {}).get("labels", {})})
    if a.bivariate:
        hb = cfg.get("hexagons_bivariate") or {}
        cfg["panels"][0]["type"] = hb.get("type", "Apartment")   # one type, as in 3D
        cfg["labels"].update({"title": "Many Doors, Many Prices",
                              "subtitle": "Airbnb apartments by neighborhood: how many and how much, {period}",
                              "how_to_read": "Darker = more listings. Green = lower, purple = middle, orange = higher median price per night. "
                                             "Next to each name: listings and price.",
                              "limits": "Asking prices from Airbnb pages gathered by hand: the listings captured, not all that exist.",
                              **hb.get("labels", {})})
    if a.three_d:
        h3 = cfg.get("hexagons_3d") or {}
        cfg["panels"][0]["type"] = h3.get("type", "Apartment")   # one type: mixing rooms and houses would change the price
        cfg["style"]["panel_height_in"] = 13
        cfg["labels"].update({"title": "The Skyline of a Night in Tegucigalpa",
                              "subtitle": "Airbnb apartments by neighborhood, {period}",
                              "how_to_read": "Height and number on top = median price of a night, in US dollars. Stronger colour = more listings. "
                                             f"Flat = fewer than {cfg['min_listings']} listings, no price.",
                              "limits": "Asking prices from Airbnb pages gathered by hand: the listings captured, not all that exist.",
                              **h3.get("labels", {})})
        if a.swap:
            cfg["labels"].update({"title": "The Towers of Welcome",
                                  "how_to_read": "Taller = more listings. Stronger colour = higher median price of a night, in US dollars. "
                                                 "Numbers on top: listings · price.", **h3.get("labels_swap", {})})
    if a.by_building:
        cfg["by"] = "building"
        b = {"title": "The Buildings Where Tegucigalpa Welcomes Its Guests", "all_row": "All known buildings",
             "subtitle": "Airbnb asking prices by building, {period}", "panels": [{"show": "map", "type": "Apartment"},
                                                                                {"show": "box", "type": "Apartment"}],
             **cfg.get("building", {})}
        cfg["building"], cfg["panels"] = b, b["panels"]
        cfg["labels"].update({k: b[k] for k in ("title", "subtitle", "all_row")})
    if a.waves:
        cfg["panels"], cfg["style"]["panel_height_in"] = [{"show": "map", "type": "Apartment"}], 11.5
        cfg["labels"].update({"title": "Ripples Between the Towers",
                              "subtitle": "How close the buildings with Airbnb apartments are to each other"
                                          + (" and what they ask" if V.settings(cfg)["boxplot"] else "") + ", {period}",
                              "how_to_read": f"Each building sends out rings, one every {V.settings(cfg)['step_m']:g} m. Where the rings of two "
                                             f"buildings overlap, they are less than {2 * V.settings(cfg)['max_m']:,.0f} m apart. "
                                             "Bigger circle = more listings.",
                              "limits": "Asking prices and listings from Airbnb pages gathered by hand, not bookings.", **(cfg.get("waves") or {}).get("labels", {})})
    translate_labels(cfg, a, T.load(ROOT, a.lang))
    if a.three_d and (step := H3.every(H3.settings(cfg), a.swap)):
        text = "Each line on a column = {n:g} listings." if a.swap else "Each line on a column = ${n:g}."
        cfg["labels"]["how_to_read"] += " " + tr(text).format(n=step)
    if a.panels:
        cfg["panels"] = [dict(zip(("show", "type"), p.partition(":")[::2])) for p in a.panels]
    bad = [p for p in cfg["panels"] if p["show"] not in ("map", "hex", "box", "bar", "trend") or not p.get("type")]
    if bad or not cfg["panels"]:
        sys.exit(f"panels must look like map:House (map, box, bar or trend). Not understood: {bad}")
    for k in ("folder", "file", "join_column", "source"):
        if not cfg["gis"].get(k) or "TO FILL IN" in cfg["gis"][k]:
            sys.exit(f"Fill in gis.{k} in {a.config} first")
    for x in cfg["gis"].get("extra_layers", []):
        if not (x.get("file") and x.get("name") and x.get("source")):
            sys.exit("every gis.extra_layers entry needs file, name and source")
    return a, cfg


def main():
    a, cfg = read_args()
    lang = T.load(ROOT, a.lang)
    gis = cfg["gis"]
    poly_path = D.gis_path(ROOT, cfg, gis["file"])
    logo = logo_path(ROOT, cfg["signature"])
    src = Source(ROOT, cfg)
    use_city(ROOT, src.city, cfg)
    prices, labels, excluded = src.prices, src.labels, src.excluded

    everyone, home, known_report = prices, {}, None
    if a.by_building:
        prices, home, known_report = src.buildings(prices)
        low = B.complexes(src.points, src.names) if a.waves else []
        low = [b for b in low if b in set(prices["uid"])]
        if low:                                      # a complex of low buildings is not a tower: not in the ripples
            id_col = next(c for c in D.ID_NAMES if c in prices.columns)
            everyone = everyone[~everyone[id_col].isin(prices.loc[prices["uid"].isin(low), id_col])]
            prices = prices[~prices["uid"].isin(low)]
            print(f"not in the ripples, because kind = complex: {low}")
    else:
        low = []
    have = set(prices["type"].dropna())
    wanted = {p["type"] for p in cfg["panels"]} - {cfg["all_label"]}
    if wanted - have:
        print(f"WARNING: no listings of type {sorted(wanted - have)}; those panels are left out. Types: {sorted(have)}")
    panels = [p for p in cfg["panels"] if p["type"] in have | {cfg["all_label"]}]
    if not panels:
        sys.exit("no panels left to draw")
    types = list(dict.fromkeys(p["type"] for p in panels))
    order = {t: next((p["show"] for p in panels if p["type"] == t and p["show"] in ("box", "bar")), "box") for t in types}

    polys = D.load_polygons(poly_path, cfg)
    urban, urban_file = L.city_layer(ROOT, cfg, polys)
    layers, layer_files = [], []
    for x in gis.get("extra_layers", []):
        path = D.gis_path(ROOT, cfg, x["file"])
        layers.append((x, D.read_gis(path, x.get("layer"), cfg["map"]["metric_crs"])))
        layer_files.append({"path": str(path), "sha256": sha256(path), "source": x["source"]})

    posters, lost, place = {}, set(), None
    if a.by_building:
        id_col = next(c for c in D.ID_NAMES if c in prices.columns)
        counts = prices.groupby("uid")[id_col].nunique().sort_values(ascending=False)
        place = B.positions(src.points, counts, home, labels, src.names)
    for name, months in D.periods(prices, cfg):
        data = {}
        for t in types:
            d = D.of_type(prices, t, cfg)
            ls = D.listing_prices(d, months, cfg)
            tab = D.summary(ls, {} if a.by_building else labels, cfg, "n" if order[t] == "bar" else "price")
            shape = B.to_points(tab, place, home, polys) if a.by_building else D.join(polys, tab)
            lost |= set(tab["uid"]) - set(shape["uid"])
            data[t] = {"listings": ls, "table": tab, "map": shape, "by_month": D.by_month(d, months)}
        posters[name] = (months, data)
    if lost:
        print(f"WARNING: with listings but not on the map: {sorted(lost)}")
    maps = [d["map"] for _, data in posters.values() for d in data.values()]
    located = pd.concat([m[m["n_listings"] > 0] for m in maps])
    if located.empty:
        sys.exit(f"no {gis['join_column']} value matches the listings' SDG11UID; check gis.join_column")
    medians = pd.concat([d["table"]["median"] for _, data in posters.values() for d in data.values()]).dropna()
    if medians.empty:
        sys.exit(f"no neighborhood has {cfg['min_listings']} listings; add months or lower min_listings")
    library = ROOT / cfg["palette"]["library"]
    try:
        scale = Scale(medians, int(located["n_listings"].max()), cfg, library)
    except (KeyError, ValueError, ImportError) as exc:
        sys.exit(f"Error: {exc.args[0] if exc.args else exc}")
    gap = cfg["map"].get("close_gaps_m", 15)
    for _, data in posters.values():
        for d in data.values():
            d["drawn"] = d["map"] if a.by_building else D.close_gaps(d["map"], gap)
    far = []
    if a.by_building and not a.waves:                # a building far from the rest goes in a small map of its own
        far = F.find(pd.concat(maps), F.settings(cfg))
        for _, data in posters.values():
            for d in data.values():
                d["far"] = d["map"][d["map"]["uid"].isin(far) & d["map"]["price_shown"]]
                d["drawn"] = d["map"][~d["map"]["uid"].isin(far)]
        maps = [m[~m["uid"].isin(far)] for m in maps]
        if far:
            print(f"in a small map of its own, because it is far from the rest: {', '.join(far)}")
    base = polys if a.hexagons else None
    if a.by_building:
        base = D.close_gaps(polys.assign(n_listings=polys["uid"].isin(set(home.values())).astype(int)), gap)
    extent = D.frame(maps, cfg["map"]["pad_share"])
    if a.waves:                                      # room for the outer rings and the names
        m_ = V.settings(cfg)["max_m"]
        extent = (extent[0] - m_ * 0.6, extent[1] - m_ * 0.6, extent[2] + m_ * 1.6, extent[3] + m_ * 0.6)
    hex_colors = None
    if a.hexagons:
        h = H.settings(cfg)
        try:
            hex_colors = H.colors(h, a.palette, library)
        except (KeyError, ValueError, ImportError) as exc:
            sys.exit(f"Error: {exc.args[0] if exc.args else exc}")
        for _, data in posters.values():
            for d in data.values():
                d["cells"] = H.assign(d["drawn"], extent, h)
                d["cells"]["median"] = d["cells"]["uid"].map(d["table"].set_index("uid")["median"]).astype(float)
        inches = cfg["style"]["width_in"] - 1.8      # panel as tall as the map, without empty bands
        h3 = H3.settings(cfg)
        cells = [d["cells"] for _, data in posters.values() for d in data.values()]
        cfg["style"]["panel_height_in"] = H3.panel_height(
            extent, max(H3.top_y(c, extent, h, h3, a.swap) for c in cells), h3, inches) if a.three_d else (
            (extent[3] - extent[1]) / (extent[2] - extent[0]) * inches + 0.6)
    biv = HB.settings(cfg) if a.bivariate else None
    biv_edges = HB.price_edges(medians, biv) if biv else None
    if biv:
        for _, data in posters.values():
            for d in data.values():
                d["table"] = HB.class_columns(d["table"], biv, biv_edges)

    urban_text = [f"{tr('Locator')}: {tr(urban_file['source'], mine=True)}."] if urban_file else []
    credit = palette_credit(cfg["palette"]["spec"], library)
    sources = [T.airbnb_credit(months, lang, period_text(months)), f"{tr('Neighborhoods')}: {tr(gis['source'], mine=True)}."] + [f"{tr(x['name'], mine=True)}: {tr(x['source'], mine=True)}." for x, _ in layers] + urban_text
    sources += [f"{tr('Colours')}: {credit}."] if credit and not a.waves and (a.palette or not a.hexagons) else []
    wage_path = ROOT / cfg.get("wages", "config/wages.json")
    cite, city, uid = citation(cfg, ROOT), src.city, src.uid_name
    out = ROOT / cfg["output"]["dir"].format(city=city)
    out.mkdir(parents=True, exist_ok=True)
    tag = ("_buildings" if a.by_building else "") + ("_waves" if a.waves else "") + ("_hexagons" if a.hexagons else "") + ("_3d" if a.three_d else "") + ("_swap" if a.swap else "") + ("_bivariate" if a.bivariate else "") + (
        "_" + slug("-".join(f"{p['show']}-{p['type']}" for p in panels)) if a.panels else "") + ("" if a.lang == "en" else f"_{a.lang}")
    skipped = [m for m in cfg["period"].get("skip_months", []) if m in set(prices["month"])]
    for name, (months, data) in posters.items():
        if a.by_building:
            total = {t: len(D.listing_prices(D.of_type(everyone, t, cfg), months, cfg)) for t in data}
            off = {t: total[t] - len(d["listings"]) for t, d in data.items()}
        else:
            total = {t: len(d["listings"]) for t, d in data.items()}
            off = {t: int((~d["listings"]["uid"].isin(polys["uid"]) | (d["listings"]["uid"] == "")).sum())
                   for t, d in data.items()}
        approx = sorted({b for d in data.values() for b in d["map"].loc[d["map"]["position"].eq("approximate")
                         & d["map"]["price_shown"], "uid"]}) if a.by_building else []
        types_l = cfg["labels"]["types"]
        plain = [b for b in B.complexes(src.points, src.names) if any(b in set(d["table"].loc[d["table"]["price_shown"], "uid"]) for d in data.values())] if a.by_building else []
        gone = [m for m in skipped if m not in months and m[:4] == months[0][:4]] if len(months) > 1 else []
        wage = W.load_wages(wage_path, months[0][:4])
        if wage and lang.get("wages"):
            wage = {**wage, "wage_name": lang["wages"].get("wage_name", wage["wage_name"]), "labels": {**wage["labels"], **lang["wages"]["labels"]}}
        gone_l = [f"{n} ({types_l.get(t, t).lower()})" for t, d in data.items()
                  for n in d["table"].loc[d["table"]["price_shown"] & ~d["table"]["uid"].isin(d["map"]["uid"]), "neighborhood"]]
        text = {"hex_colors": hex_colors, "biv": biv, "biv_edges": biv_edges, "city": urban, "lost_text": f"{tr('Missing from this map, no position known' if a.waves or a.hexagons else 'In the graph but not on the map')}: {', '.join(gone_l)}." if gone_l else "",
                "wages": wage, "period_text": T.period(months, lang, period_text(months)), "sources": sources + ([W.source_text(wage)] if wage and not a.waves and not a.hexagons else []), "cite": cite,
                "base": base,
                "off_text": (tr("Listings with no known building, not shown") if a.by_building
                             else tr("Without a neighborhood on the map")) + ": " + ", ".join(
                    tr("{n} of {total} ({type})").format(n=f"{off[t]:,}", total=f"{total[t]:,}", type=types_l.get(t, t).lower()) for t in data) + "."
                + (" " + tr("{n} building, with a white edge, is placed only by neighborhood, not at its exact position." if len(approx) == 1 else
                             "{n} buildings, with a white edge, are placed only by neighborhood, not at their exact position.").format(n=len(approx))
                   if approx else "")
                + (" " + tr("Not shown, because they are complexes of low buildings, not towers: {names}.").format(names=", ".join(low)) if low else "")
                + (" " + V.note(V.settings(cfg), bool(approx)) if a.waves else "") + (" " + H.note(H.settings(cfg)) if a.hexagons else "")
                + (" " + tr("Tall columns can hide what is behind them, to the north.") if a.three_d else "")
                + (" " + tr("A wider block is a bigger neighborhood, not more listings: compare the heights.") if a.swap else ""),
                "frame_text": "; ".join(tr(("{n} building with few listings is outside the frame ({type})" if n == 1 else "{n} buildings with few listings are outside the frame ({type})") if a.by_building
                                                  else "{n} neighborhood with few listings is outside the frame ({type})" if n == 1 else "{n} neighborhoods with few listings are outside the frame ({type})").format(n=n, type=types_l.get(t, t).lower())
                                      for t, d in data.items() if (n := D.outside(d["map"][~d["map"]["uid"].isin(far)], extent))),
                "complex_text": tr("{names}: a complex of low buildings, not a tower.").format(names=", ".join(plain)) if plain else "",
                "skip_text": f"{tr('Not used')}: {', '.join(T.period([m], lang, period_text([m])) for m in gone)} ({tr(cfg['period']['skip_reason'], mine=True)})."
                if gone else ""}
        fig = draw(panels, data, layers, extent, scale, text, cfg, logo)
        draw_place(fig, ROOT, src.city, cfg["style"])
        stem = cfg["output"]["stem"].format(city=city, period=name) + tag
        outputs = [out / f"{stem}.{f}" for f in cfg["output"]["formats"]]
        for p in outputs:
            fig.savefig(p, dpi=cfg["style"]["dpi"], facecolor=cfg["style"]["surface"])
        fig.clear()
        out_names = {"neighborhood": "name", "uid": "building"} if a.by_building else {"uid": uid}
        csv, gpkg = out / f"{stem}.csv", out / f"{stem}.gpkg"
        pd.concat([d["table"].assign(**({"min_wage_days": W.days(d["table"]["median"], wage)} if wage else {}), type=t, on_map=d["table"]["uid"].isin(d["map"]["uid"])) for t, d in data.items()]
                  ).rename(columns=out_names).round(2).to_csv(csv, index=False, encoding=cfg["output"]["encoding"])
        for d in data.values():
            if wage:
                d["map"]["min_wage_days"] = W.days(d["map"]["median"], wage).round(2)
        gpkg.unlink(missing_ok=True)
        for t, d in data.items():
            d["map"].rename(columns=out_names).to_file(gpkg, layer=slug(t), driver="GPKG")
        outputs += [csv, gpkg]
        if a.hexagons:
            for t, d in data.items():
                d["cells"].rename(columns=out_names).to_file(gpkg, layer=f"hexagons_{slug(t)}", driver="GPKG")
        if a.waves:
            for t, d in data.items():
                dist = V.distances(d["map"], V.settings(cfg))
                outputs.append(out / f"{stem}_{slug(t)}_distances.csv")
                dist.to_csv(outputs[-1], index=False, encoding=cfg["output"]["encoding"])
                near = dist.dropna(subset=["distance_m"]).head(5)
                print(f"{t}: {len(dist)} pairs of buildings, {int((dist['position'] == 'exact').sum())} with exact positions; the nearest:"
                      + "".join(f"\n    {r.distance_m:>5} m  {r.building_a} - {r.building_b} ({r.position})" for r in near.itertuples()))
        rec = base_record(SCRIPT, SCRIPT_VERSION, src)
        rec.update({"language": a.lang, "poster_config_file": a.config,
                    "poster_config_sha256": sha256(ROOT / a.config), "settings_used": cfg, "months_used": months,
                    "gis": [{"path": str(poly_path), "sha256": sha256(poly_path), "source": gis["source"]}] + layer_files
                    + ([{**urban_file, "sha256": sha256(Path(urban_file["path"]))}] if urban_file else []),
                    "wages": {k: v for k, v in (wage or {}).items() if k != "labels"}, "wages_file": str(wage_path),
                    "buildings": known_report, "buildings_approximate": approx, "complexes_left_out": low, "in_a_small_map": far, "exclusions": excluded, "uids_without_polygon": sorted(lost),
                    "scale": {"palette": scale.spec, "colors": scale.cols, "price_edges_usd": [float(e) for e in scale.edges],
                              "largest_circle_listings": scale.max_n},
                    "bivariate": {**biv, "price_edges_usd": biv_edges} if biv else None,
                    "line_on_columns": H3.every(H3.settings(cfg), a.swap) if a.three_d else None,
                    "counts": {t: {"listings": len(d["listings"]), "off_map": off[t],
                                   "places_with_price": int(d["table"]["price_shown"].sum())} for t, d in data.items()},
                    "outputs": [str(p) for p in outputs]})
        outputs.append(write_provenance(rec, out, stem))
        print(f"{SCRIPT} {SCRIPT_VERSION}: {name}, months {', '.join(months)}")
        for p in outputs:
            print("  wrote", Path(p).relative_to(ROOT))


if __name__ == "__main__":
    main()
