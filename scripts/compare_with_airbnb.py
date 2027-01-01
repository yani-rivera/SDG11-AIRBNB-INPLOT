#!/usr/bin/env python3
"""compare_with_airbnb.py — check that the posters and charts made here have the same numbers as the ones made in the Airbnb project.

Usage (from the project root), after making the same ones in both:
    python scripts/compare_with_airbnb.py
    python scripts/compare_with_airbnb.py --project /path/SDG11-TGU-AIRBNB
"""
import argparse
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from inplot.map_data import fix_code  # noqa: E402


def key(p: Path) -> str:
    return p.stem.lower().replace("-", "_").replace("_private", "")        # --private here = no --public there


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", default="../SDG11-TGU-AIRBNB")
    a = ap.parse_args()
    old = (ROOT / a.project).resolve()

    def tables(root, config, charts):
        cfg = json.loads((root / config).read_text(encoding="utf-8-sig"))
        city = cfg.get("city", "TGU")
        found = [*(root / cfg["output"]["dir"].format(city=city)).glob("poster_*.csv"), *(root / charts.format(city=city)).glob("*.csv")]
        runs = sorted((root / "output/downstairs").glob(f"*/downstairs_{city}_baseline.csv"))
        return {key(p): p for p in [*found, *(runs[-1].parent.glob("*.csv") if runs else [])]}       # the latest run of each project
    here = tables(ROOT, "config/poster_map.json", "output/charts/{city}")
    there = tables(old, "config/aggregate/poster_map.json", "tables/{city}/airbnb/charts")
    both = sorted(set(here) & set(there))
    if not both:
        sys.exit("no poster was made in both projects yet")
    bad = 0
    for k in both:
        x, y = (pd.read_csv(p, encoding="utf-8-sig") for p in (there[k], here[k]))
        if here[k].parent.parent.name == "charts":                  # a chart: its names of neighborhoods are now those of the posters
            x, y = (t.drop(columns="neighborhood", errors="ignore") for t in (x, y))
            for t in (x, y):
                for c in t.columns.intersection(["SDG11UID"]):
                    t[c] = t[c].map(fix_code)
        try:
            pd.testing.assert_frame_equal(x, y, check_dtype=False)
            print(f"same       {here[k].name}  ({len(y)} rows)")
        except AssertionError as e:
            bad += 1
            print(f"DIFFERENT  {here[k].name}")
            if x.shape == y.shape and list(x.columns) == list(y.columns):
                off = ~((x == y) | (x.isna() & y.isna()) | (x.select_dtypes("number") - y.select_dtypes("number")).abs().lt(1e-6).reindex(columns=x.columns, fill_value=False))
                rows = off.any(axis=1)
                print(f"           {int(rows.sum())} of {len(x)} rows, in {', '.join(off.columns[off.any()])}. First ones, before and now:")
                show = [*x.columns[:2], *[c for c in x.columns[2:] if c in off.columns[off.any()] or c == "month"]]
                print("           " + pd.concat({"before": x.loc[rows, show].head(3), "now": y.loc[rows, show].head(3)}).to_string().replace("\n", "\n           "))
            else:
                print("           " + str(e).replace("\n", "\n           "))
    for k in sorted(set(here) - set(there)):
        print(f"only here  {here[k].name}")
    print(f"\n{len(both) - bad} of {len(both)} tables are the same")
    if bad:
        print("Expected: chart_uid_series and chart_box_type_month now leave out the rows of config/exclusions.csv; before, they did not.")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
