#!/usr/bin/env python3
"""poster_lures.py — what hosts promise in the titles of their Airbnb apartments, by neighborhood.

Usage (from the project root):
    python scripts/poster_lures.py
    python scripts/poster_lures.py --type House --months 2026_08
    python scripts/poster_lures.py --lang es                       # in Spanish (config/languages/es.json)

The words come only from catalogs/attractors.csv (extract_attractors.py uses the same). Outputs: PNG/PDF, a CSV
for the city, a CSV and a GeoPackage by neighborhood, and a provenance JSON. No titles are written anywhere.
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
from inplot import language as T  # noqa: E402
from inplot import locator as L  # noqa: E402
from inplot import lures as U  # noqa: E402
from inplot import map_data as D  # noqa: E402
from inplot.poster_lures import draw  # noqa: E402
from inplot.signature import draw_place, logo_path, use_city  # noqa: E402
from inplot.source import Source, poster_config, sha256  # noqa: E402
from poster_map import citation, period_text  # noqa: E402

SCRIPT, SCRIPT_VERSION = "poster_lures.py", "2.0.0"


def read(path):
    if not path.exists():
        sys.exit(f"missing {path.relative_to(ROOT)}"
                 + ("; it comes with extract_attractors.py" if "attractors" in path.name else ""))
    return json.loads(path.read_text(encoding="utf-8-sig"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="config/poster_lures.json")
    ap.add_argument("--city")
    ap.add_argument("--type")
    ap.add_argument("--months", nargs="+", metavar="YYYY_MM")
    ap.add_argument("--lang", default="en", help="language of the poster: en, or a file in config/languages, e.g. es")
    a = ap.parse_args()
    cfg = read(ROOT / a.config)
    lang = T.load(ROOT, a.lang)
    say, mine = T.words(lang), lang.get("poster_lures", {})
    cfg["labels"].update(mine.get("labels", {}))
    for k, v in mine.get("kinds", {}).items():
        if k in cfg["kinds"]:
            cfg["kinds"][k]["label"] = v
    pcfg = poster_config(ROOT, cfg["poster_config"], a.city)
    cfg["type"] = a.type or cfg["type"]
    if "TO FILL IN" in "".join(str(pcfg["gis"][k]) for k in ("folder", "file", "source")):
        sys.exit(f"fill in the gis section of {cfg['poster_config']} first")
    pcfg["period"] = {**pcfg["period"], "by": "year", "skip_months": cfg["skip_months"], **({"only_months": a.months} if a.months else {})}

    src = Source(ROOT, pcfg)
    use_city(ROOT, src.city, cfg, pcfg)
    prices, labels, excluded = src.prices, src.labels, src.excluded
    period, months = D.periods(prices, pcfg)[0]
    t, kinds, no_title = U.listing_lures(prices, src, months, cfg)
    city_t, s = U.shares(t, kinds, labels, cfg)

    poly_path = D.gis_path(ROOT, pcfg, pcfg["gis"]["file"])
    polys = D.load_polygons(poly_path, pcfg)
    urban, urban_file = L.city_layer(ROOT, pcfg, polys)
    m = polys.merge(s, on="uid", how="inner")
    if m.empty:
        sys.exit("no neighborhood matches the polygons; check gis.join_column")
    lost = sorted(set(s["uid"]) - set(m["uid"]))
    if lost:
        print(f"WARNING: neighborhoods in the table but not on the map: {lost}")
    drawn = D.close_gaps(m, pcfg["map"].get("close_gaps_m", 15))
    extent = D.frame([drawn.assign(price_shown=True)], pcfg["map"]["pad_share"])
    pcfg["labels"]["title"] = cfg["labels"]["title"]
    loc = pcfg.get("locator")
    if lang.get("locator") and loc is not False:
        pcfg["locator"] = {**(loc if isinstance(loc, dict) else {}), "label": lang["locator"]}
    text = {"data": T.airbnb_credit(months, lang, period_text(months)), "city": urban, "city_source": f"{say['locator']}: {T.tr(urban_file['source'], mine=True)}. " if urban_file else "", "gis_source": T.tr(pcfg["gis"]["source"], mine=True), "period": T.period(months, lang, period_text(months)), "skipped": ", ".join(cfg["skip_months"]), "no_title": no_title,
            "off_map": int((~t["uid"].isin(polys["uid"]) | (t["uid"] == "")).sum()), "cite": citation(pcfg, ROOT), "logo": logo_path(ROOT, pcfg["signature"])}
    fig = draw(polys, drawn, s, city_t, len(t), extent, text, cfg, pcfg, say, T.promise_names(kinds, lang))
    draw_place(fig, ROOT, src.city, pcfg["style"])

    city = src.city
    out = ROOT / pcfg["output"]["dir"].format(city=city)
    out.mkdir(parents=True, exist_ok=True)
    stem = cfg["output"]["stem"].format(city=city, period=period) + ("" if cfg["type"] == "Apartment" else f"_{cfg['type']}") + ("" if a.lang == "en" else f"_{a.lang}")
    outputs = [out / f"{stem}.{f}" for f in pcfg["output"]["formats"]]
    for p in outputs:
        fig.savefig(p, dpi=pcfg["style"]["dpi"], facecolor=pcfg["style"]["surface"])
    enc, uid = pcfg["output"]["encoding"], src.uid_name
    c1, c2, gp = out / f"{stem}_city.csv", out / f"{stem}_neighborhoods.csv", out / f"{stem}.gpkg"
    city_t.rename_axis("promise").reset_index().round(3).to_csv(c1, index=False, encoding=enc)
    s.assign(tied=s["tied"].str.join("; ")).rename(columns={"uid": uid}).round(3).to_csv(c2, index=False, encoding=enc)
    gp.unlink(missing_ok=True)
    m.rename(columns={"uid": uid}).to_file(gp, layer="promises", driver="GPKG")
    outputs += [c1, c2, gp]
    rec = base_record(SCRIPT, SCRIPT_VERSION, src)
    rec.update({"language": a.lang, "settings_used": cfg, "months_used": months, "exclusions": excluded,
                "gis": {"path": str(poly_path), "sha256": sha256(poly_path), "source": pcfg["gis"]["source"]},
                "counts": {"listings_with_title": len(t), "without_title": no_title, "off_map": text["off_map"],
                           "neighborhoods": len(s)}, "outputs": [str(p) for p in outputs]})
    outputs.append(write_provenance(rec, out, stem))
    print(f"{SCRIPT} {SCRIPT_VERSION}: {len(t)} listings, {len(s)} neighborhoods, months {', '.join(months)}")
    for name, r in city_t.head(12).iterrows():
        print(f"  {r['listings']:>5}  {r['share'] * 100:>4.0f} in 100  {name}")
    for p in outputs:
        print("  wrote", Path(p).relative_to(ROOT))


if __name__ == "__main__":
    main()
