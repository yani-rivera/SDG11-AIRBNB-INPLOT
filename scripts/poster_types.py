#!/usr/bin/env python3
"""poster_types.py — places side by side: apartments, houses, rooms and hotels, or apartments by bedrooms.

Usage (from the project root):
    python scripts/poster_types.py               # by kind of place
    python scripts/poster_types.py --beds        # apartments by number of bedrooms
    python scripts/poster_types.py --lang es
    python scripts/poster_types.py --months 2026_08 --palette custom:burdeos_crema

The kinds are the groups of catalogs/property_type_groups.csv; config/poster_types.json says which ones.
The bedrooms are the ones on the card (config/poster_beds.json); one value per listing, the most common.
Outputs: PNG/PDF, a CSV and a GeoPackage by neighborhood and kind, and a provenance JSON.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path = [p for p in sys.path if Path(p or ".").resolve() != Path(__file__).resolve().parent]
sys.path.insert(0, str(ROOT))
sys.path.append(str(ROOT / "scripts"))

from inplot.provenance import base_record, write_provenance  # noqa: E402
from inplot import bedrooms as B  # noqa: E402
from inplot import hexagons as H  # noqa: E402
from inplot import hexagons3d as H3  # noqa: E402
from inplot import language as T  # noqa: E402
from inplot import locator as L  # noqa: E402
from inplot import map_data as D  # noqa: E402
from inplot.signature import draw_place, logo_path, use_city  # noqa: E402
from inplot.source import Source, poster_config, sha256, slug  # noqa: E402
from inplot.poster_map import Scale  # noqa: E402
from inplot.poster_types import draw, frame  # noqa: E402
from poster_map import citation, palette_credit, period_text  # noqa: E402

SCRIPT, SCRIPT_VERSION = "poster_types.py", "2.0.0"


def read(path):
    if not path.exists():
        sys.exit(f"missing {path.relative_to(ROOT)}")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config")
    ap.add_argument("--beds", action="store_true", help="apartments by number of bedrooms")
    ap.add_argument("--city")
    ap.add_argument("--months", nargs="+", metavar="YYYY_MM")
    ap.add_argument("--palette", help="source:name, e.g. custom:burdeos_crema")
    ap.add_argument("--lang", default="en", help="language of the poster: en, or a file in config/languages, e.g. es")
    a = ap.parse_args()
    cfg = read(ROOT / (a.config or f"config/poster_{'beds' if a.beds else 'types'}.json"))
    if not 1 <= len(cfg["types"]) <= 4:
        sys.exit("types must have 1 to 4 groups")
    pcfg, lang = poster_config(ROOT, cfg["poster_config"], a.city), T.load(ROOT, a.lang)
    for k in ("folder", "file", "source"):
        if "TO FILL IN" in str(pcfg["gis"][k]):
            sys.exit(f"fill in gis.{k} in {cfg['poster_config']} first")
    mine_es = lang.get(cfg["language_section"])
    if a.lang != "en" and not mine_es:
        print(f"WARNING: no {cfg['language_section']} in the {a.lang} language file; that part stays in English")
    if mine_es:
        cfg["labels"].update(mine_es["labels"])
        cfg["names"] = mine_es.get("names", cfg.get("names", {}))
        pcfg["labels"].update(lang.get("poster_map", {}).get("labels", {}))
        if pcfg.get("locator") is not False:
            loc = pcfg.get("locator")
            pcfg["locator"] = {**(loc if isinstance(loc, dict) else {}), "label": lang["locator"]}
    lab = cfg["labels"]
    pcfg["labels"]["types"] = {**pcfg["labels"]["types"], **cfg.get("names", {})}
    pcfg["period"] = {**pcfg["period"], "by": "year", **({"only_months": a.months} if a.months else {})}
    if a.palette:
        pcfg["palette"]["spec"] = a.palette

    src = Source(ROOT, pcfg)
    use_city(ROOT, src.city, cfg, pcfg)
    prices, labels, excluded = src.prices, src.labels, src.excluded
    period, months = D.periods(prices, pcfg)[0]
    if cfg["by"] == "bedrooms":
        prices = B.split(prices[prices["type"] == cfg["of_type"]], src.cards, ROOT, months, src.columns, cfg["top_bedrooms"])
    poly_path = D.gis_path(ROOT, pcfg, pcfg["gis"]["file"])
    polys = D.load_polygons(poly_path, pcfg)
    urban, urban_file = L.city_layer(ROOT, pcfg, polys)

    data, off = {}, 0
    have = prices.loc[prices["month"].isin(months) & prices["price"].notna(), "type"]
    for k in cfg["types"]:
        if k not in set(have):
            print(f"note: no listings of {k}, so it has no map; there are: {sorted(set(have.dropna()))}")
            continue
        ls = D.listing_prices(D.of_type(prices, k, pcfg), months, pcfg)
        tab = D.summary(ls, labels, pcfg, "price")
        data[k] = {"listings": ls, "table": tab, "map": polys.merge(tab, on="uid", how="inner")}
        off += int((~ls["uid"].isin(polys["uid"]) | (ls["uid"] == "")).sum())
    if not data:
        sys.exit("none of the types in the config has listings")
    id_col = next(x for x in D.ID_NAMES if x in prices.columns)
    rest = prices[prices["month"].isin(months) & prices["price"].notna() & ~prices["type"].isin(list(data))][id_col].nunique()
    total = sum(len(d["listings"]) for d in data.values())
    twice = total - len(set().union(*(d["listings"]["listing_id"] for d in data.values())))
    if twice:
        print(f"note: {twice} listings changed kind between months and count in both")
    m = pd.concat([d["map"] for d in data.values()])
    if m.empty:
        sys.exit("no neighborhood matches the polygons; check gis.join_column")
    p = m.geometry.representative_point()
    pts = pd.DataFrame({"x": p.x.to_numpy(), "y": p.y.to_numpy(), "n": m["n_listings"].to_numpy()})
    box = frame(pts)
    outside = int(pts.loc[~(pts["x"].between(box[0], box[2]) & pts["y"].between(box[1], box[3])), "n"].sum())
    wide = pd.concat([d["table"].assign(kind=k) for k, d in data.items()])
    counts = wide.pivot_table(index="uid", columns="kind", values="n_listings", aggfunc="sum", fill_value=0)
    big = counts.sum(axis=1).sort_values(ascending=False, kind="stable").head(int(cfg["table_rows"]))
    order = pd.DataFrame({"name": [(labels.get(u) or u).split(" | ")[0] for u in big.index], "total": big.to_numpy(),
                          "counts": [counts.loc[u].to_dict() for u in big.index]})

    library = ROOT / pcfg["palette"]["library"]
    medians = pd.concat([wide["median"], pd.Series([d["listings"]["price"].median() for d in data.values() if len(d["listings"]) >= pcfg["min_listings"]])]).dropna()
    if medians.empty:
        sys.exit(f"no kind has {pcfg['min_listings']} listings; add months")
    while np.ptp(medians) / pcfg["class_step_usd"] > 7:      # more classes could not be told apart
        pcfg["class_step_usd"] *= 2
    try:
        sc = Scale(medians, int(wide["n_listings"].max()), pcfg, library)
        colours = H3.price_colors(sc, H.colors(H.settings(pcfg), None, library), bool(a.palette))
    except (KeyError, ValueError, ImportError) as exc:
        sys.exit(f"Error: {exc.args[0] if exc.args else exc}")

    def mine(s):
        return T.tr(s, mine=True)
    sources = [T.airbnb_credit(months, lang, period_text(months)), f"{T.tr('Neighborhoods')}: {mine(pcfg['gis']['source'])}."]
    sources += [f"{T.tr('Locator')}: {mine(urban_file['source'])}."] if urban_file else []
    credit = palette_credit(a.palette, library) if a.palette else ""
    sources += [f"{T.tr('Colours')}: {credit}."] if credit else []
    skipped = [x for x in pcfg["period"].get("skip_months", []) if x in set(prices["month"]) and x not in months]
    if skipped and not a.months:
        sources.insert(0, f"{T.tr('Not used')}: {', '.join(T.period([x], lang, period_text([x])) for x in skipped)} ({mine(pcfg['period']['skip_reason'])}).")
    logo = logo_path(ROOT, pcfg["signature"])
    pcfg["labels"]["title"] = lab["title"]
    text = {"city": urban, "box": box, "total": total, "sources": sources, "cite": citation(pcfg, ROOT), "logo": logo,
            "subtitle": lab["subtitle"].format(n=f"{total:,}", period=T.period(months, lang, period_text(months))),
            "limits": lab["limits"].format(off=off, outside=outside) + (" " + T.pick(lab, "others", rest).format(n=rest) if rest else "")}
    fig = draw(polys, data, order, sc, colours, text, cfg, pcfg)
    draw_place(fig, ROOT, src.city, pcfg["style"])

    city, enc, uid = src.city, pcfg["output"]["encoding"], src.uid_name
    out = ROOT / pcfg["output"]["dir"].format(city=city)
    out.mkdir(parents=True, exist_ok=True)
    stem = cfg["output"]["stem"].format(city=city, period=period) + ("" if a.lang == "en" else f"_{a.lang}")
    outputs = [out / f"{stem}.{f}" for f in pcfg["output"]["formats"]]
    for f in outputs:
        fig.savefig(f, dpi=pcfg["style"]["dpi"], facecolor=pcfg["style"]["surface"])
    csv, gpkg = out / f"{stem}.csv", out / f"{stem}.gpkg"
    wide.drop(columns="number").rename(columns={"uid": uid}).round(2).to_csv(csv, index=False, encoding=enc)
    gpkg.unlink(missing_ok=True)
    for k, d in data.items():
        d["map"].rename(columns={"uid": uid}).to_file(gpkg, layer=slug(k), driver="GPKG")
    outputs += [csv, gpkg]
    rec = base_record(SCRIPT, SCRIPT_VERSION, src)
    rec.update({"language": a.lang, "settings_used": cfg, "months_used": months, "exclusions": excluded,
                "gis": [{"path": str(poly_path), "sha256": sha256(poly_path), "source": pcfg["gis"]["source"]}]
                + ([{**urban_file, "sha256": sha256(Path(urban_file["path"]))}] if urban_file else []),
                "scale": {"colors": colours, "price_edges_usd": [float(e) for e in sc.edges]},
                "counts": {**{k: len(d["listings"]) for k, d in data.items()}, "other_types": rest, "off_map": off, "outside_frame": outside},
                "outputs": [str(f) for f in outputs]})
    outputs.append(write_provenance(rec, out, stem))
    print(f"{SCRIPT} {SCRIPT_VERSION}: {total} listings, months {', '.join(months)}")
    for k, d in data.items():
        v = d["listings"]["price"]
        print(f"  {k:<10} {len(v):>5}   median {'$' + format(v.median(), '.0f') if len(v) >= pcfg['min_listings'] else '-'}")
    if rest:
        print(f"  other      {rest:>5}   {prices.loc[~prices['type'].isin(list(data)), 'type'].value_counts().to_dict()} (listing-months)")
    for f in outputs:
        print("  wrote", Path(f).relative_to(ROOT))


if __name__ == "__main__":
    main()
