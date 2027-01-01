#!/usr/bin/env python3
"""rate.py — Everything Within Reach: a rating from 0 to 100 of what is within reach of each building.

NOT TO PUBLISH: it ranks the buildings, and Overture covers some areas much less than others. Use scripts/poster_on_foot.py.

Usage (from the project root), after run_downstairs.py:
    python scripts/rate.py                 # the latest folder of output/downstairs/
    python scripts/rate.py --lang es
    python scripts/rate.py --run 20261222T140000

The price of a night comes from the table of poster_ratings.py; without it the poster has no prices.
Settings: config/rating.yaml. Writes a poster, a CSV and a provenance JSON in that same folder.
"""
import argparse
import sys
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.append(str(ROOT / "scripts"))

from inplot import language as T  # noqa: E402
from inplot.downstairs import rating, rating_poster  # noqa: E402
from inplot.downstairs.config import load, resolve  # noqa: E402
from inplot.provenance import base_record, write_provenance  # noqa: E402
from inplot.source import Source, poster_config, sha256  # noqa: E402
from run_downstairs import dress  # noqa: E402

SCRIPT, SCRIPT_VERSION = "rate.py", "2.1.0"


def folder(output: Path, run: str | None, stem: str) -> Path:
    if run:
        f = output / run
        if not (f / f"{stem}_baseline.csv").exists():
            raise SystemExit(f"{f} has no {stem}_baseline.csv")
        return f
    done = sorted(p.parent for p in output.glob(f"*/{stem}_baseline.csv"))
    if not done:
        raise SystemExit("run this first: python scripts/run_downstairs.py")
    return done[-1]


def price_table(settings: dict, pcfg: dict) -> Path | None:
    p = settings.get("prices")
    if not p or p == "none":
        return None
    if p == "auto":
        p = f"{pcfg['output']['dir']}/poster_{pcfg['city']}_{pcfg['period']['year']}_ratings_buildings.csv"
    file = resolve(p.format(city=pcfg["city"]))
    if not file.exists():
        print(f"no prices: {file} is not there. To have them: python scripts/poster_ratings.py")
        return None
    return file


def add_prices(r: pd.DataFrame, settings: dict, file: Path | None) -> pd.DataFrame:
    if not file:
        return r
    p = pd.read_csv(file, encoding="utf-8-sig")
    if not {"building", settings["price_column"]} <= set(p.columns):
        raise SystemExit(f"{file.name} needs the columns building and {settings['price_column']}")
    r = r.assign(price=r["building"].map(p.drop_duplicates("building").set_index("building")[settings["price_column"]]))
    none = r.loc[r["price"].isna(), "building"].tolist()
    if none:
        print(f"no price for: {', '.join(none)}")
    return r


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="config/downstairs.yaml")
    ap.add_argument("--rating", default="config/rating.yaml")
    ap.add_argument("--run", help="a folder of output/downstairs")
    ap.add_argument("--city")
    ap.add_argument("--lang", default="en")
    a = ap.parse_args()
    pcfg = poster_config(ROOT, "config/poster_map.json", a.city)
    src = Source(ROOT, pcfg)
    cfg, settings = load(a.config, src.city), yaml.safe_load(resolve(a.rating).read_text(encoding="utf-8"))
    if a.lang not in settings["texts"]:
        raise SystemExit(f"no texts in {a.lang!r}; there are: {list(settings['texts'])}")
    t = settings["texts"][a.lang]
    cfg["poster"]["own_title"] = t["title"]
    dress(cfg, pcfg, T.load(ROOT, a.lang))
    f = folder(resolve(cfg["output"]), a.run, f"downstairs_{src.city}")
    files = [f / f"downstairs_{src.city}_buildings.csv", f / f"downstairs_{src.city}_baseline.csv"]
    table, base = (pd.read_csv(x, encoding="utf-8-sig") for x in files)
    r = rating.rate(table, base, cfg, settings)
    prices = price_table(settings, pcfg)
    r = add_prices(r, settings, prices)

    w = rating.shares(settings["weights"], cfg["groups"])
    city = cfg["poster"]["place"].split(",")[0]
    fill = {"n": len(r), "streets": len(base), "far": max(cfg["reach_m"]),
            "weights": ", ".join(f"{t['groups'].get(g, g)} {v * 100:.0f}" for g, v in w.items())}
    text = {k: v.format(**fill).replace("Tegucigalpa", city) if isinstance(v, str) else v for k, v in t.items()}
    text["cite"] = f"{'Cómo citar' if a.lang == 'es' else 'How to cite'}: {cfg['poster']['cite']}"

    stem = f"rating_{src.city}" + ("" if a.lang == "en" else f"_{a.lang}")
    png, csv = f / f"{stem}.png", f / f"rating_{src.city}.csv"
    rating_poster.draw(r, w, cfg, settings, text, png)
    r.round(1).to_csv(csv, index=False, encoding="utf-8-sig")
    rec = base_record(SCRIPT, SCRIPT_VERSION, src)
    rec.update({"language": a.lang, "settings": settings, "tables": {x.name: sha256(x) for x in [*files, *([prices] if prices else [])]}})
    print(r[["label", "rating", "place_low", "place_high", *(["price"] if "price" in r else [])]].round(0).to_string(index=False))
    print("NOT TO PUBLISH: Overture covers some areas much less than others, so the order is not fair. Use scripts/poster_on_foot.py")
    for x in (png, csv, write_provenance(rec, f, stem)):
        print("  wrote", x.relative_to(ROOT) if x.is_relative_to(ROOT) else x)


if __name__ == "__main__":
    main()
