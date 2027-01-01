#!/usr/bin/env python3
"""poster_on_foot.py — Everything You Need, on Foot: is there at least one place of each kind within reach of each building?

Usage (from the project root), after run_downstairs.py:
    python scripts/poster_on_foot.py                 # the latest folder of output/downstairs/
    python scripts/poster_on_foot.py --lang es
    python scripts/poster_on_foot.py --run 20261229T140000

Yes or no, without a ranking: one pharmacy is enough for a yes, so the places that Overture does not know matter much less.
What was not found goes to catalogs/on_foot_check_<city>.csv. Write yes or no in "answer", and the poster uses it the next time;
your answers are never changed. Settings: config/on_foot.yaml. It takes the place of the rating of scripts/rate.py.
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
from inplot.downstairs import malls as M, on_foot, on_foot_poster  # noqa: E402
from inplot.downstairs.config import buildings, load, resolve  # noqa: E402
from inplot.provenance import base_record, write_provenance  # noqa: E402
from inplot.source import Source, poster_config, sha256  # noqa: E402
from rate import folder  # noqa: E402
from run_downstairs import dress  # noqa: E402

SCRIPT, SCRIPT_VERSION = "poster_on_foot.py", "1.0.0"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="config/downstairs.yaml")
    ap.add_argument("--settings", default="config/on_foot.yaml")
    ap.add_argument("--run", help="a folder of output/downstairs")
    ap.add_argument("--city")
    ap.add_argument("--lang", default="en")
    a = ap.parse_args()
    pcfg = poster_config(ROOT, "config/poster_map.json", a.city)
    src = Source(ROOT, pcfg)
    cfg, settings = load(a.config, src.city), yaml.safe_load(resolve(a.settings).read_text(encoding="utf-8"))
    kinds = settings["kinds"]
    if set(kinds) - set(cfg["columns"]):
        raise SystemExit(f"on_foot.yaml: these kinds are not columns of {Path(a.config).name}: {sorted(set(kinds) - set(cfg['columns']))}")
    if a.lang not in settings["texts"]:
        raise SystemExit(f"no texts in {a.lang!r}; there are: {list(settings['texts'])}")
    text = settings["texts"][a.lang]
    cfg["poster"]["own_title"] = text["title"]
    dress(cfg, pcfg, T.load(ROOT, a.lang))

    f, stem = folder(resolve(cfg["output"]), a.run, f"downstairs_{src.city}"), f"downstairs_{src.city}"
    files = [f / f"{stem}_{n}.csv" for n in ("buildings", "landmarks", "malls")]
    if not files[2].exists():
        raise SystemExit(f"{f.name} was made by an older version. Run this again: python scripts/run_downstairs.py")
    table, walk, malls = (pd.read_csv(x, encoding="utf-8-sig") for x in files)
    if set(kinds) - set(table.columns):
        raise SystemExit(f"{files[0].name} has no column {sorted(set(kinds) - set(table.columns))}. Run this again: python scripts/run_downstairs.py")
    cfg["poster"]["sources"] += M.credit(malls)
    blds, _ = buildings(cfg, src.points)
    raw = pd.read_csv(resolve(cfg["inputs"]["places"]["path"]), encoding="utf-8-sig", low_memory=False)

    check = resolve(settings["checks"].format(city=src.city))
    checks = on_foot.read_checks(check)
    near = on_foot.malls_near(walk, malls, max(cfg["reach_m"]))
    result = on_foot.answers(table, kinds, near, checks)
    _, asked = on_foot.write_checks(check, checks, result, on_foot.low_confidence(cfg, blds, raw, kinds, settings["hints"]))

    city = cfg["poster"]["place"].split(",")[0]
    fill = {"n": len(table), "far": max(cfg["reach_m"])}
    text = {k: v.format(**fill).replace("Tegucigalpa", city) for k, v in text.items()}
    out = f"on_foot_{src.city}" + ("" if a.lang == "en" else f"_{a.lang}")
    png, csv = f / f"{out}.png", f / f"on_foot_{src.city}.csv"
    on_foot_poster.draw(result, near, kinds, cfg, text, png)
    result.to_csv(csv, index=False, encoding="utf-8-sig")
    rec = base_record(SCRIPT, SCRIPT_VERSION, src)
    rec.update({"language": a.lang, "settings": settings, "still_to_check": asked, "tables": {x.name: sha256(x) for x in [*files, check]}})
    print(result.pivot(index="label", columns="kind", values="answer")[kinds].to_string())
    print(f"\n{asked} still to check: write yes or no in {check.relative_to(ROOT) if check.is_relative_to(ROOT) else check}, and run this again" if asked else "\nnothing left to check")
    for x in (png, csv, write_provenance(rec, f, out)):
        print("  wrote", x.relative_to(ROOT) if x.is_relative_to(ROOT) else x)


if __name__ == "__main__":
    main()
