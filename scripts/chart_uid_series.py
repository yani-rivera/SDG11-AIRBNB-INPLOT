#!/usr/bin/env python3
"""chart_uid_series.py — median Airbnb nightly price by month for selected
neighborhoods (SDG11UIDs), one small panel each, with the city reference
line (median across neighborhoods).

Usage (from the project root):
    python scripts/chart_uid_series.py
    python scripts/chart_uid_series.py --type Apartment
    python scripts/chart_uid_series.py --uids UID1 UID2 UID3

Neighborhoods: the SDG11UIDs listed in the config, or the top_n with most
listings. The prices are the exported ones, the same as in the posters. Outputs: PNG/SVG, <stem>_values.csv (utf-8-sig) and a
provenance JSON.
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
from inplot.charts.uid_series import draw, reference_line, select_uids, uid_month_values  # noqa: E402
from inplot.provenance import base_record, write_provenance  # noqa: E402
from inplot.source import Source, poster_config, sha256, slug  # noqa: E402
from poster_map import citation  # noqa: E402

SCRIPT, SCRIPT_VERSION = "chart_uid_series.py", "2.2.0"


def parse_args():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="config/chart_uid_series.json")
    ap.add_argument("--city", help="override config city (e.g. TGU)")
    ap.add_argument("--type", help="override config type (ALL or a type_group)")
    ap.add_argument("--lang", default="en", help="language of the chart: en, or a file in config/languages, e.g. es")
    ap.add_argument("--private", action="store_true", help="for yourself, not to publish: also the prices of single listings and small groups")
    ap.add_argument("--public", action="store_true", help=argparse.SUPPRESS)      # it is the default here
    ap.add_argument("--uids", nargs="*", help="override config selection with these SDG11UIDs")
    return ap.parse_args()


def main():
    args = parse_args()
    args.public = not args.private
    cfg_path = (ROOT / args.config).resolve()
    with open(cfg_path, encoding="utf-8") as f:
        cfg = json.load(f)
    cfg["labels"].update(T.load(ROOT, args.lang).get("chart_uid_series", {}).get("labels", {}))
    if args.type:
        cfg["type"] = args.type
    if args.uids:
        cfg["selection"]["uids"] = args.uids
    pcfg = poster_config(ROOT, "config/poster_map.json", args.city)
    src = Source(ROOT, pcfg)
    prices, labels = src.prices, src.labels
    months = sorted(prices["month"].unique())
    values = uid_month_values(prices, cfg)
    ref = reference_line(values, cfg)
    uids = select_uids(values, cfg)
    if not uids:
        sys.exit(f"no SDG11UIDs to chart for type {cfg['type']}")
    if args.public:
        values = values.assign(value=values["value"].where(values["n_listings"] >= pcfg["min_listings"]))
        cfg["labels"]["subtitle"] += " " + T.tr("No point under {n} listings.").format(n=pcfg["min_listings"])
    fig = draw(values, ref, uids, months, labels, cfg, frame.city_name(ROOT, src.city))
    title = cfg["labels"]["title"]
    frame.finish(fig, ROOT, src.city, pcfg, cfg["style"], citation({**pcfg, "labels": {"title": title}}, ROOT), cfg["labels"]["source"])

    out_dir = ROOT / cfg["output"]["dir"].format(city=src.city)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = cfg["output"]["stem"].format(city=src.city, type=slug(cfg["type"])) + ("_public" if args.public else "_private") + ("" if args.lang == "en" else f"_{args.lang}")
    outputs = []
    for fmt in cfg["output"]["formats"]:
        p = out_dir / f"{stem}.{fmt}"
        fig.savefig(p, dpi=cfg["style"]["dpi"], facecolor=cfg["style"]["surface"])
        outputs.append(p)
    if cfg["output"].get("write_values_csv", True):
        table = values[values["uid"].isin(uids)].copy()
        table["neighborhood"] = table["uid"].map(labels).fillna("")
        table = table.merge(ref.rename("city_reference").reset_index(), on="month", how="left")
        table = table[["uid", "neighborhood", "month", "value", "n_listings", "city_reference"]]
        table = table.rename(columns={"uid": src.uid_name, "value": f"{cfg['uid_stat']}_price"})
        p = out_dir / f"{stem}_values.csv"
        table.round(2).to_csv(p, index=False, encoding=cfg["output"]["encoding"])
        outputs.append(p)

    record = base_record(SCRIPT, SCRIPT_VERSION, src)
    record.update({
        "chart_config_file": str(cfg_path), "chart_config_version": cfg.get("config_version"),
        "chart_config_sha256": sha256(cfg_path), "type": cfg["type"], "uid_stat": cfg["uid_stat"],
        "uids_charted": uids, "selection_mode": "listed" if cfg["selection"].get("uids") else "top_n_by_listings",
        "public": args.public, "exclusions": src.excluded, "counts": {"listing_months": len(prices), "months": months},
        "outputs": [str(p) for p in outputs],
    })
    prov = write_provenance(record, out_dir, stem)
    print(f"{SCRIPT} {SCRIPT_VERSION}: type {cfg['type']}, {len(uids)} neighborhoods charted")
    for p in outputs + [prov]:
        print("  wrote", Path(p).relative_to(ROOT))


if __name__ == "__main__":
    main()
