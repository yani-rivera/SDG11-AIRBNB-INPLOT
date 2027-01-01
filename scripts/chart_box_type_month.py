#!/usr/bin/env python3
"""chart_box_type_month.py — monthly distribution of Airbnb nightly price
across neighborhoods (SDG11UIDs), one panel per type_group (plus ALL), in
the style of the SDG-6 water Figure 6. Each point in a box is one UID's mean
price that month; box colour classifies the month's median.

Usage (from the project root):
    python scripts/chart_box_type_month.py
    python scripts/chart_box_type_month.py --config config/chart_box_type_month.json --city TGU

The prices are the exported ones, the same as in the posters.
Outputs: <stem>.png / .svg, <stem>_stats.csv (utf-8-sig) and a provenance JSON.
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
from inplot.charts.boxplot import draw, month_stats, uid_values  # noqa: E402
from inplot.provenance import base_record, write_provenance  # noqa: E402
from inplot.source import Source, poster_config, sha256  # noqa: E402
from poster_map import citation  # noqa: E402

SCRIPT, SCRIPT_VERSION = "chart_box_type_month.py", "2.1.0"


def parse_args():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="config/chart_box_type_month.json")
    ap.add_argument("--city", help="override config city (e.g. TGU)")
    ap.add_argument("--lang", default="en", help="language of the chart: en, or a file in config/languages, e.g. es")
    ap.add_argument("--private", action="store_true", help="for yourself, not to publish: also the prices of single listings and small groups")
    ap.add_argument("--public", action="store_true", help=argparse.SUPPRESS)      # it is the default here
    return ap.parse_args()


def main():
    args = parse_args()
    args.public = not args.private
    cfg_path = (ROOT / args.config).resolve()
    with open(cfg_path, encoding="utf-8") as f:
        cfg = json.load(f)
    cfg["labels"].update(T.load(ROOT, args.lang).get("chart_box_type_month", {}).get("labels", {}))
    cfg["classes"]["labels"].update({k: cfg["labels"][k] for k in cfg["classes"]["labels"] if k in cfg["labels"]})
    pcfg = poster_config(ROOT, "config/poster_map.json", args.city)
    src = Source(ROOT, pcfg)
    prices = src.prices
    if args.public:
        cfg["unit"]["min_listings_per_uid"] = pcfg["min_listings"]
        cfg["labels"]["subtitle"] += " " + T.tr("Only neighborhoods with {n} listings or more that month.").format(n=pcfg["min_listings"])
    months = sorted(prices["month"].unique())
    present = set(prices["type"].unique())
    panels = ([cfg["all_label"]] if cfg.get("include_all_panel", True) else []) + \
             [t for t in cfg["types"] if t in present]
    not_shown = sorted(present - set(cfg["types"]))

    values = uid_values(prices, panels, cfg)
    stats = month_stats(values, cfg)
    fig = draw(stats, panels, months, cfg, frame.city_name(ROOT, src.city))
    title = cfg["labels"]["title"]
    frame.finish(fig, ROOT, src.city, pcfg, cfg["style"], citation({**pcfg, "labels": {"title": title}}, ROOT), cfg["labels"]["source"])

    out_dir = ROOT / cfg["output"]["dir"].format(city=src.city)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = cfg["output"]["stem"].format(city=src.city) + ("_public" if args.public else "_private") + ("" if args.lang == "en" else f"_{args.lang}")
    outputs = []
    for fmt in cfg["output"]["formats"]:
        p = out_dir / f"{stem}.{fmt}"
        fig.savefig(p, dpi=cfg["style"]["dpi"], facecolor=cfg["style"]["surface"])
        outputs.append(p)
    if cfg["output"].get("write_stats_csv", True):
        p = out_dir / f"{stem}_stats.csv"
        stats.round(2).to_csv(p, index=False, encoding=cfg["output"]["encoding"])
        outputs.append(p)

    record = base_record(SCRIPT, SCRIPT_VERSION, src)
    record.update({
        "chart_config_file": str(cfg_path),
        "chart_config_version": cfg.get("config_version"),
        "chart_config_sha256": sha256(cfg_path),
        "public": args.public, "exclusions": src.excluded, "counts": {"listing_months": len(prices), "uid_months": len(values), "months": months,
                   "panels": panels, "types_not_shown": not_shown},
        "outputs": [str(p) for p in outputs],
    })
    prov = write_provenance(record, out_dir, stem)

    print(f"{SCRIPT} {SCRIPT_VERSION}: {len(prices)} listing-months, panels {panels}")
    if not_shown:
        print(f"  types in the data but not in the chart config (shown only in ALL): {not_shown}")
    for p in outputs + [prov]:
        print("  wrote", Path(p).relative_to(ROOT))


if __name__ == "__main__":
    main()
