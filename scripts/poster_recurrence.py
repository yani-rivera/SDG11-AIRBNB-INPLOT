#!/usr/bin/env python3
"""poster_recurrence.py — which apartments are new, which stay and which are not available again: when, where and at what price.

Usage (from the project root):
    python scripts/poster_recurrence.py
    python scripts/poster_recurrence.py --lang es

The rules (comparable_from, gap) are in config/poster_recurrence.json.
Outputs: PNG/PDF, CSVs by month, by neighborhood and by building, a GeoPackage and a provenance JSON. No table has listing numbers.
"""
import argparse
import calendar
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path = [p for p in sys.path if Path(p or ".").resolve() != Path(__file__).resolve().parent]
sys.path.insert(0, str(ROOT))
sys.path.append(str(ROOT / "scripts"))

from inplot.provenance import base_record, write_provenance  # noqa: E402
from inplot import language as T  # noqa: E402
from inplot import locator as L  # noqa: E402
from inplot import map_data as D  # noqa: E402
from inplot import recurrence as RC  # noqa: E402
from inplot.signature import draw_place, logo_path, use_city  # noqa: E402
from inplot.source import Source, poster_config, sha256  # noqa: E402
from inplot.poster_recurrence import draw  # noqa: E402
from inplot.poster_types import frame  # noqa: E402
from inplot.story import short  # noqa: E402
from poster_map import citation, period_text  # noqa: E402

SCRIPT, SCRIPT_VERSION = "poster_recurrence.py", "1.1.0"


def read(path):
    if not path.exists():
        sys.exit(f"missing {path.relative_to(ROOT)}")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def last_known(rows: pd.DataFrame, id_col: str) -> pd.Series:
    """id -> the last uid that is not empty."""
    d = rows.assign(id=rows[id_col].astype(str).str.strip(), uid=rows["uid"].fillna("").astype(str).str.strip().replace("NO_UID", ""))
    return d[d["uid"] != ""].sort_values("month", kind="stable").groupby("id")["uid"].last()


def rounded(shares: dict) -> dict:
    """Whole numbers that add up to 100."""
    low = {k: int(v) for k, v in shares.items()}
    for k in sorted(shares, key=lambda k: low[k] - shares[k])[:100 - sum(low.values())]:
        low[k] += 1
    return low


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="config/poster_recurrence.json")
    ap.add_argument("--city")
    ap.add_argument("--lang", default="en", help="language of the poster: en, or a file in config/languages, e.g. es")
    a = ap.parse_args()
    cfg = read(ROOT / a.config)
    pcfg, lang = poster_config(ROOT, cfg["poster_config"], a.city), T.load(ROOT, a.lang)
    if lang.get("poster_recurrence"):
        cfg["labels"].update(lang["poster_recurrence"]["labels"])
        pcfg["labels"].update(lang.get("poster_map", {}).get("labels", {}))
        if pcfg.get("locator") is not False:
            loc = pcfg.get("locator")
            pcfg["locator"] = {**(loc if isinstance(loc, dict) else {}), "label": lang["locator"]}
    lab, min_n, gap = cfg["labels"], pcfg["min_listings"], int(cfg["gap"])
    pcfg["period"] = {**pcfg["period"], "by": "year"}

    src = Source(ROOT, pcfg)
    use_city(ROOT, src.city, cfg, pcfg)
    period, months = D.periods(src.prices, pcfg)[0]
    comp = RC.comparable(months, cfg["comparable_from"].get(src.city, months[0]), gap)
    seen = RC.presence(src, cfg["type"], months)
    if seen.empty:
        sys.exit(f"no listings of type {cfg['type']}")
    t = RC.classify(seen, comp, gap)
    prices = src.prices[(src.prices["type"] == cfg["type"]) & src.prices["month"].isin(months)]
    t["price"] = t["id"].map(RC.fair_prices(prices, src.id))
    t["uid"] = t["id"].map(last_known(prices, src.id)).fillna("").map(D.fix_code)
    known, _, _ = src.buildings(prices)
    t["building"] = t["id"].map(last_known(known, src.id)).fillna("")
    by_month = RC.by_month(seen, t, months, comp, gap)
    lost = RC.missed(seen, by_month, comp, gap)
    hoods, blds = RC.places(t, "uid", min_n), RC.places(t, "building", min_n)
    hoods.insert(1, "name", [(src.labels.get(u) or u).split(" | ")[0] for u in hoods["uid"]])
    blds.insert(1, "name", blds["building"])

    poly_path = D.gis_path(ROOT, pcfg, pcfg["gis"]["file"])
    polys = D.load_polygons(poly_path, pcfg)
    urban, urban_file = L.city_layer(ROOT, pcfg, polys)
    m = polys[["uid", "geometry"]].merge(hoods, on="uid", how="inner")
    if m.empty:
        sys.exit("no neighborhood matches the polygons; check gis.join_column")
    p = m.geometry.representative_point()
    box = frame(pd.DataFrame({"x": p.x.to_numpy(), "y": p.y.to_numpy(), "n": m["total"].to_numpy()}))
    off = int((~t["uid"].isin(polys["uid"])).sum())

    n = t["group"].value_counts().reindex(RC.GROUPS, fill_value=0)
    share = rounded({k: 100 * v / len(t) for k, v in n.items()})
    lost.update(RC.by_group(lost, n))
    share["still"] = round(100 * lost["gone_still_there"] / len(t))

    def month(x):
        return T.period([x], lang, period_text([x])).split(" ")[0] if comp[0][:4] == comp[-1][:4] else T.period([x], lang, period_text([x]))

    def mine(s):
        return T.tr(s, mine=True)
    names = [(lang["months"][int(x[5:]) - 1] if lang.get("months") else calendar.month_name[int(x[5:])])[:3] for x in months]
    sources = [T.airbnb_credit(months, lang, period_text(months)), f"{T.tr('Neighborhoods')}: {mine(pcfg['gis']['source'])}."] + ([f"{T.tr('Locator')}: {mine(urban_file['source'])}."] if urban_file else [])
    pcfg["labels"]["title"] = lab["title"]
    rows = cfg["table_rows"]
    tables = [hoods.head(rows).assign(name=lambda d: [short(x, cfg["short_names"]) for x in d["name"]]), blds.head(rows)]
    text = {"city": urban, "box": box, "sources": sources, "cite": citation(pcfg, ROOT), "logo": logo_path(ROOT, pcfg["signature"]), "k": len(comp), "month_names": names,
            "subtitle": lab["subtitle"].format(n=f"{len(t):,}", period=T.period(months, lang, period_text(months))),
            "conclusion": lab["conclusion_still" if share["still"] else "conclusion"].format(**share),
            "definitions": lab["definitions"].format(early=month(comp[gap - 1]), late=month(comp[-gap]), before_late=month(comp[-gap - 1]), new_from=month(comp[gap])) + " " + lab["missed"].format(
                n_gone=f"{n['gone']:,}", still=f"{lost['gone_still_there']:,}", n_new=f"{n['new']:,}", old=f"{lost['new_not_so_new']:,}"),
            "months_note": lab["months_note"].format(start=month(comp[0]), gap=gap), "times_note": lab["times_note"].format(k=len(comp), start=month(comp[0])),
            "table_note": lab["table_note"].format(min_n=min_n), "limits": " ".join([lab["limits"], *([T.pick(lab, "off", off).format(n=f"{off:,}")] if off else [])])}
    fig = draw(polys, m, t, by_month, tables, text, cfg, pcfg)
    draw_place(fig, ROOT, src.city, pcfg["style"])

    out = ROOT / pcfg["output"]["dir"].format(city=src.city)
    out.mkdir(parents=True, exist_ok=True)
    enc, stem = pcfg["output"]["encoding"], cfg["output"]["stem"].format(city=src.city, period=period) + ("" if a.lang == "en" else f"_{a.lang}")
    outputs = [out / f"{stem}.{f}" for f in pcfg["output"]["formats"]]
    for f in outputs:
        fig.savefig(f, dpi=pcfg["style"]["dpi"], facecolor=pcfg["style"]["surface"])
    for name, d in (("months", by_month), ("neighborhoods", hoods.rename(columns={"uid": src.uid_name, "name": "neighborhood"})), ("buildings", blds.drop(columns="name"))):
        outputs.append(out / f"{stem}_{name}.csv")
        d.round(2).to_csv(outputs[-1], index=False, encoding=enc)
    gpkg = out / f"{stem}.gpkg"
    gpkg.unlink(missing_ok=True)
    m.rename(columns={"uid": src.uid_name, "name": "neighborhood"}).to_file(gpkg, layer="recurrence", driver="GPKG")
    outputs.append(gpkg)
    rec = base_record(SCRIPT, SCRIPT_VERSION, src)
    rec.update({"language": a.lang, "settings_used": cfg, "months_used": months, "comparable_months": comp, "exclusions": src.excluded,
                "gis": [{"path": str(poly_path), "sha256": sha256(poly_path), "source": pcfg["gis"]["source"]}]
                + ([{**urban_file, "sha256": sha256(Path(urban_file["path"]))}] if urban_file else []),
                "counts": {"apartments": len(t), **{k: int(v) for k, v in n.items()}, "off_map": off}, "missed": lost, "outputs": [str(f) for f in outputs]})
    outputs.append(write_provenance(rec, out, stem))
    print(f"{SCRIPT} {SCRIPT_VERSION}: {len(t):,} apartments; " + ", ".join(f"{k} {v:,}" for k, v in n.items()))
    print(f"found in a usual month: {100 * lost['found_share']:.0f} of 100. Of those not available again, about {lost['gone_still_there']:,} may still be there; "
          f"of the new ones, about {lost['new_not_so_new']:,} may be older")
    print(by_month.round(0).to_string(index=False, na_rep="-", float_format=lambda v: f"{v:.0f}"))
    for f in outputs:
        print("  wrote", Path(f).relative_to(ROOT))


if __name__ == "__main__":
    main()
