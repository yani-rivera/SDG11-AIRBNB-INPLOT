#!/usr/bin/env python3
"""chart_uid_box.py — boxplots with whiskers of Airbnb nightly price by month:
whole city plus one panel per neighborhood (SDG11UID).

Usage (from the project root):
    python scripts/chart_uid_box.py
    python scripts/chart_uid_box.py --type House
    python scripts/chart_uid_box.py --by building
    python scripts/chart_uid_box.py --by bedrooms
    python scripts/chart_uid_box.py --by building_x_bedrooms
    python scripts/chart_uid_box.py --by building --bedrooms 2      # same size only; 0 = studio
    python scripts/chart_uid_box.py --by building --buildings "Torre Atlas" "Artemisa"
    python scripts/chart_uid_box.py --all-types
    python scripts/chart_uid_box.py --private      # for yourself: single listings too
    python scripts/chart_uid_box.py --uids UID1 UID2 UID3
    python scripts/chart_uid_box.py --y-max 150

Panels adapt to the data: only neighborhoods with enough listings get one.
The prices are the exported ones, the same as in the posters, already without the exclusions.
Outputs: PNG/SVG, <stem>_stats.csv (utf-8-sig) and a provenance JSON.
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.append(str(ROOT / "scripts"))

from inplot import language as T  # noqa: E402
from inplot.charts import frame  # noqa: E402
from inplot.charts.building_grid import SEP, grid_panels, to_grid_rows  # noqa: E402
from inplot.charts.sizes import add_size, size_label, size_order  # noqa: E402
from inplot.charts.uid_box import CITY, analysis_rows, auto_uids, box_table, draw, plt  # noqa: E402
from inplot.provenance import base_record, write_provenance  # noqa: E402
from inplot.source import Source, poster_config, sha256, slug  # noqa: E402
from poster_map import citation  # noqa: E402

SCRIPT = "chart_uid_box.py"
SCRIPT_VERSION = "2.1.0"


def parse_args():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="config/chart_uid_box.json")
    ap.add_argument("--city", help="override config city (e.g. TGU)")
    ap.add_argument("--type", help="override config type (ALL or a type_group)")
    ap.add_argument("--all-types", action="store_true", help="one chart for ALL and for every type in the data")
    ap.add_argument("--by", choices=["neighborhood", "building", "bedrooms", "building_x_bedrooms"], default="neighborhood", help="one panel per...")
    ap.add_argument("--buildings", nargs="*", help="with a building chart: chart only these buildings")
    ap.add_argument("--bedrooms", type=int, help="only listings with this many bedrooms (0 = studio)")
    ap.add_argument("--lang", default="en", help="language of the chart: en, or a file in config/languages, e.g. es")
    ap.add_argument("--private", action="store_true", help="for yourself, not to publish: also the prices of single listings and small groups")
    ap.add_argument("--public", action="store_true", help=argparse.SUPPRESS)      # it is the default here
    ap.add_argument("--uids", nargs="*", help="override config selection with these SDG11UIDs")
    ap.add_argument("--y-max", type=float, help="cut the price axis here")
    return ap.parse_args()


def chart_type(prices, cfg, cfg_path, src, pcfg, info, labels):
    """Chart, stats table and provenance for one property type."""
    rows = analysis_rows(prices, cfg)
    if rows.empty:
        return 0
    months = sorted(rows["month"].unique())
    grid = cfg["by"] == "building_x_bedrooms"
    if grid:
        ref = cfg["labels"]["city_panel"]
        rows = to_grid_rows(rows, ref)
        uids, ncols, too_few = grid_panels(rows, cfg, ref)
        if not uids:
            print(f"{cfg['type']}: too few listings for a building x bedrooms grid, no chart")
            return 1
        cfg = {**cfg, "ncols": ncols}
    else:
        uids, too_few = auto_uids(rows, cfg)
    if cfg["by"] == "bedrooms":
        uids.sort(key=size_order)
    panels = ([CITY] if not grid and (cfg.get("city_panel", True) or not uids) else []) + uids
    fig = draw(rows, panels, months, labels, cfg, frame.city_name(ROOT, src.city))
    title = cfg["labels"]["title"]
    frame.finish(fig, ROOT, src.city, pcfg, cfg["style"], citation({**pcfg, "labels": {"title": title}}, ROOT), cfg["labels"]["source"])

    out_dir = ROOT / cfg["output"]["dir"].format(city=src.city)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = cfg["output"]["stem"].format(city=src.city, type=slug(cfg["type"])) + ("_public" if cfg.get("public") else "_private") + (cfg["lang_mark"])
    outputs = []
    for fmt in cfg["output"]["formats"]:
        p = out_dir / f"{stem}.{fmt}"
        fig.savefig(p, dpi=cfg["style"]["dpi"], facecolor=cfg["style"]["surface"])
        outputs.append(p)
    if cfg["output"].get("write_stats_csv", True):
        table = box_table(rows, panels, months, labels, cfg)
        if grid:
            table = table.drop(columns="neighborhood")
            parts = table.pop("uid").str.split(SEP, regex=False, expand=True)
            table.insert(0, "building", parts[0])
            table.insert(1, "bedrooms", parts[1])
            table.insert(2, "neighborhood", parts[0].map(labels).fillna(""))
        p = out_dir / f"{stem}_stats.csv"
        table.rename(columns={"uid": src.uid_name if cfg["by"] == "neighborhood" else cfg["by"]}).round(2).to_csv(
            p, index=False, encoding=cfg["output"]["encoding"])
        outputs.append(p)

    record = base_record(SCRIPT, SCRIPT_VERSION, src)
    record.update({
        "chart_config_file": str(cfg_path), "chart_config_version": cfg.get("config_version"),
        "chart_config_sha256": sha256(cfg_path), "type": cfg["type"], "panel_by": cfg["by"], "size_filter": cfg["size"], "panels_charted": uids,
        "whisker_iqr": cfg["whisker_iqr"], "min_n_for_box": cfg["min_n_for_box"], "y_max": cfg.get("y_max"),
        "public": bool(cfg.get("public")), "panels_too_few_listings": too_few,
        "exclusions": src.excluded,
        "counts": {**info, "listing_months_charted": len(rows), "months": months},
        "outputs": [str(p) for p in outputs],
    })
    prov = write_provenance(record, out_dir, stem)
    print(f"{SCRIPT} {SCRIPT_VERSION}: type {cfg['type']}, {len(uids)} {cfg['by']} panels charted, {too_few} with too few listings")
    for p in outputs + [prov]:
        print("  wrote", Path(p).relative_to(ROOT))
    plt.close(fig)
    return 1


def main():
    args = parse_args()
    args.public = not args.private
    cfg_path = (ROOT / args.config).resolve()
    with open(cfg_path, encoding="utf-8") as f:
        cfg = json.load(f)
    cfg["labels"].update(T.load(ROOT, args.lang).get("chart_uid_box", {}).get("labels", {}))
    if args.type:
        cfg["type"] = args.type
    if args.uids:
        cfg["selection"]["uids"] = args.uids
    cfg["lang_mark"] = "" if args.lang == "en" else f"_{args.lang}"
    cfg["public"], cfg["by"] = args.public, args.by
    if args.by != "neighborhood":
        cfg["selection"]["uids"] = (args.buildings or []) if "building" in args.by else []
        cfg["labels"]["title"] = cfg["labels"][f"title_{args.by}"]
        cfg["labels"]["city_panel"] = cfg["labels"][f"city_panel_{args.by}"]
        cfg["output"]["stem"] = cfg["output"][f"stem_{args.by}"]
    cfg["size"] = "" if args.bedrooms is None else size_label(str(args.bedrooms), "")
    if cfg["size"]:
        cfg["output"]["stem"] += "_" + cfg["size"].replace(" ", "_")
    if args.y_max:
        cfg["y_max"] = args.y_max
    pcfg = poster_config(ROOT, "config/poster_map.json", args.city)
    src = Source(ROOT, pcfg)
    prices, labels, info = src.prices, src.labels, {}
    if cfg["size"] or "bedrooms" in args.by:
        prices, info["bedrooms"] = add_size(prices, src.cards, ROOT, cfg["bedrooms"])
        if cfg["size"]:
            prices = prices[prices["size"] == cfg["size"]]
    if args.by == "bedrooms":
        prices, labels = prices.assign(uid=prices["size"]), {}
    if "building" in args.by:
        prices, home, info["buildings"] = src.buildings(prices)
        labels = {b: labels.get(u, u) for b, u in home.items()}
    if args.all_types:
        types = [cfg["all_label"]] + sorted(t for t in prices["type"].dropna().unique() if t)
    else:
        types = [cfg["type"]]
    drawn = 0
    for t in types:
        run = {**cfg, "type": t}
        drawn += chart_type(prices, run, cfg_path, src, pcfg, info, labels)
    if not drawn:
        sys.exit(f"no prices for type {cfg['type']}. Types in the data: {sorted(prices['type'].dropna().unique())}")


if __name__ == "__main__":
    main()
