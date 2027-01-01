#!/usr/bin/env python3
"""run_downstairs.py — What's Downstairs: what is within reach of the buildings, measured along the streets.

Usage (from the project root):
    python scripts/run_downstairs.py              # poster and tables, in output/downstairs/<date_time>/
    python scripts/run_downstairs.py --lang es
    python scripts/run_downstairs.py --city SPS

Settings: config/downstairs.yaml. The buildings are those of the exported building_points.csv, the same as in every poster.
"""
import argparse
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.append(str(ROOT / "scripts"))

from inplot import language as T  # noqa: E402
from inplot.downstairs import analysis, malls, places, poster  # noqa: E402
from inplot.downstairs.config import buildings, landmarks, load, resolve  # noqa: E402
from inplot.downstairs.network import Network  # noqa: E402
from inplot.provenance import base_record, write_provenance  # noqa: E402
from inplot.signature import _city, _places, logo_path  # noqa: E402
from inplot.source import Source, poster_config, sha256  # noqa: E402
from poster_map import citation  # noqa: E402

SCRIPT, SCRIPT_VERSION = "run_downstairs.py", "2.2.0"


def dress(cfg: dict, pcfg: dict, lang: dict) -> None:
    """City, author, logo and citation, as in the other posters."""
    p, sig, c = cfg["poster"], pcfg["signature"], _city(_places(ROOT), pcfg["city"])
    own = lang.get("downstairs", {})
    p.update({k: own[k] for k in ("subtitle", "sources") if k in own}, names=own.get("names", {}))
    p["title"] = p.pop("own_title", None) or own.get("title", p["title"])
    p["subtitle"] = p["subtitle"].replace("Tegucigalpa", c["city"])
    p.update(place=f"{c['city']}, {c['country']}", author=sig["author"], orcid=sig["orcid"], logo=logo_path(ROOT, sig),
             cite=citation({**pcfg, "labels": {"title": p["title"]}}, ROOT))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="config/downstairs.yaml")
    ap.add_argument("--city")
    ap.add_argument("--lang", default="en", help="language of the poster: en, or a file in config/languages, e.g. es")
    a = ap.parse_args()
    pcfg = poster_config(ROOT, "config/poster_map.json", a.city)
    src = Source(ROOT, pcfg)
    cfg = load(a.config, src.city)
    dress(cfg, pcfg, T.load(ROOT, a.lang))
    print(f"{SCRIPT} {SCRIPT_VERSION}: {src.city}")

    blds, out_of = buildings(cfg, src.points)
    for line in out_of:
        print("  left out:", line)
    listed = places.read(cfg)
    marks, shops = landmarks(cfg, listed), malls.load(cfg, listed)
    marks = malls.together(marks, shops)
    cfg["poster"]["sources"] += malls.credit(shops)
    net = Network(cfg)
    print(f"streets: {len(net.streets):,}, {net.connected_share:.0%} connected")
    found, stats = places.load(cfg, listed)
    use, stats["left_out_far_from_street"] = analysis.snap_places(cfg, net, found)
    stats["used_in_table_columns"] = len(use)
    for k, v in stats.items():
        print(f"  {k}: {v:,}")

    table, reaches, nearest = analysis.buildings(cfg, net, use, blds)
    base = analysis.baseline(cfg, net, use)
    table["share_of_streets_with_less"] = [round((base.total < t).mean(), 3) for t in table.total]
    table = table.sort_values("label", key=lambda c: c.str.casefold())       # by name: it is not a ranking
    print(table.drop(columns="building").to_string(index=False))
    print(f"typical street: {base.total.median():.0f} places")
    walk = analysis.to_landmarks(net, blds, marks)
    print("\nmetres along the streets to each landmark:")
    print(walk.to_string(index=False))

    out = resolve(cfg["output"]) / datetime.now().strftime("%Y%m%dT%H%M%S")
    out.mkdir(parents=True)
    stem = f"downstairs_{src.city}"
    for name, t in (("buildings", table), ("baseline", base), ("landmarks", walk), ("malls", shops.drop(columns="geometry"))):
        t.to_csv(out / f"{stem}_{name}.csv", index=False, encoding="utf-8-sig")
    png = out / f"Whats_Downstairs_{src.city}{'' if a.lang == 'en' else '_' + a.lang}.png"
    font = poster.draw(cfg, net, use, blds, marks.assign(label=marks.label.replace(cfg["poster"]["names"])), table, reaches, nearest, base, stats, png)
    rec = base_record(SCRIPT, SCRIPT_VERSION, src)
    rec.update({"language": a.lang, "places": {**cfg["inputs"]["places"], "sha256": sha256(resolve(cfg["inputs"]["places"]["path"]))},
                "network": {**cfg["inputs"]["network"], "streets": len(net.streets), "connected_share": round(net.connected_share, 4),
                            "files": {f.name: sha256(f) for f in net.files}},
                "malls": {"file": "config/malls.yaml", "sha256": sha256(ROOT / "config/malls.yaml")} if (ROOT / "config/malls.yaml").exists() else None,
                "settings": {k: v for k, v in cfg.items() if not k.startswith("_")}, "config_sha256": sha256(cfg["_file"]),
                "landmarks": marks.drop(columns="geometry").to_dict("records"), "buildings_left_out": out_of,
                "summary": stats, "typical_street_total": base.total.median(), "font": font})
    files = [png, *(out / f"{stem}_{n}.csv" for n in ("buildings", "baseline", "landmarks", "malls")), write_provenance(rec, out, stem)]
    for f in files:
        print("  wrote", f.relative_to(ROOT) if f.is_relative_to(ROOT) else f)


if __name__ == "__main__":
    main()
