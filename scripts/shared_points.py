#!/usr/bin/env python3
"""shared_points.py — the points where many places share one exact position. Is it a real mall, or a default position?

Usage (from the project root):
    python scripts/shared_points.py

The posters leave these places out, because most of the points are a default position (the center of a colonia or of the city). A
real mall can be one of them. Open each link: if the point is on the mall, copy it to keep_points of your city in
config/downstairs.yaml, in quotes, and its places will count in every poster. This script changes nothing else.
Output: output/shared_points/shared_points_<city>.csv
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from inplot import shared_points as SP  # noqa: E402
from inplot.downstairs import places  # noqa: E402
from inplot.downstairs.config import load  # noqa: E402
from inplot.source import poster_config  # noqa: E402


def common(s: pd.Series, n: int) -> str:
    return ", ".join(f"{k} {v}" for k, v in s[s != ""].value_counts().head(n).items())


def table(d: pd.DataFrame, minimum: int, keep: list[str]) -> pd.DataFrame:
    d = d.assign(point=SP.point_key(d), kind=d["label_path"].fillna("").str.split(" > ").str[-1], name=d["name"].fillna(""))
    rows = []
    for point, g in d.groupby("point"):
        if len(g) >= minimum:
            mall = g.loc[g["kind"].str.contains("shopping_mall|shopping_center|plaza", regex=True), "name"]
            rows.append({"point": point, "places": len(g), "kept": "yes" if point in keep else "", "malls_named_here": "; ".join(mall.head(3)),
                         "examples": "; ".join(g["name"].head(5)), "kinds": common(g["kind"], 4), "link": f"https://www.google.com/maps?q={point}&t=k&z=18"})
    cols = ["point", "places", "kept", "malls_named_here", "examples", "kinds", "link"]
    return pd.DataFrame(rows, columns=cols).sort_values("places", ascending=False, kind="stable")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--city")
    a = ap.parse_args()
    city = poster_config(ROOT, "config/poster_map.json", a.city)["city"]
    cfg = load("config/downstairs.yaml", city)
    d, m, (w, s, e, n) = places.read(cfg), 0.03, cfg["area"]["bbox"]
    lost = SP.missing(d, cfg["keep_points"])
    if lost:
        print(f"WARNING: keep_points has points where no place is: {lost}")
    t = table(d[d["lon"].between(w - m, e + m) & d["lat"].between(s - m, n + m)], cfg["cleaning"]["default_point_min"], cfg["keep_points"])
    out = ROOT / "output/shared_points" / f"shared_points_{city}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    t.to_csv(out, index=False, encoding="utf-8-sig")
    for r in t.itertuples():
        print(f"\n\"{r.point}\"  {r.places} places{'  KEPT' if r.kept else ''}{'  mall: ' + r.malls_named_here if r.malls_named_here else ''}\n  {r.examples}\n  {r.link}")
    print(f"\n{len(t)} points, {int(t['places'].sum()):,} places\n  wrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
