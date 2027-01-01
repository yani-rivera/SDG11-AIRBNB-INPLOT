#!/usr/bin/env python3
"""poster_roses.py — What Blooms Inside: one poster per building or per neighborhood, with the kinds of places in it and nearby.

Usage (from the project root):
    python scripts/get_footprints.py                    # once: the outlines of the buildings
    python scripts/poster_roses.py                      # one poster per building, in output/roses/<date_time>/
    python scripts/poster_roses.py --by neighborhood    # one poster per neighborhood
    python scripts/poster_roses.py --only Atlas         # only one (it can be repeated)
    python scripts/poster_roses.py --lang es
    python scripts/poster_roses.py --by both --web      # everything, and the two web pages, in both languages (nothing is published)
    python scripts/poster_roses.py --by inside          # only in the building
    python scripts/poster_roses.py --by around          # What Blooms Around: within 400 m along the streets, not in the building

Settings: config/poster_roses.yaml. Buildings, places, streets and cleaning: config/downstairs.yaml, as in What's Downstairs.
"""
import argparse
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.append(str(ROOT / "scripts"))

from inplot.downstairs import malls, places  # noqa: E402
from inplot.downstairs.config import buildings, landmarks, load, resolve  # noqa: E402
from inplot.downstairs.network import Network  # noqa: E402
from inplot.private_ids import listing_numbers  # noqa: E402
from inplot.provenance import base_record, write_provenance  # noqa: E402
from inplot.roses import config, count, in_building, in_neighborhood, outlines, poster, price, web  # noqa: E402
from inplot.signature import _city, _places, logo_path  # noqa: E402
from inplot.source import Source, poster_config, sha256, slug  # noqa: E402
from poster_map import citation  # noqa: E402

SCRIPT, SCRIPT_VERSION = "poster_roses.py", "1.4.1"


def carried(pcfg, dcfg, words, title, cfg, drawn_by_hand=False) -> dict:
    """What every poster carries: city, author, logo, sources and citation."""
    sig, c = pcfg["signature"], _city(_places(ROOT), pcfg["city"])
    sources = words.sources or dcfg["poster"]["sources"]
    if cfg["mode"] == "neighborhood":
        sources = f"{sources.rstrip(' .')}. {config.T.tr('Neighborhoods')}: {pcfg['gis']['source']}."
    if cfg["mode"] in ("building", "inside"):
        sources = f"{sources.rstrip(' .')}. {config.T.tr('Buildings')}: Overture Maps {cfg['release']}, {config.T.tr('© OpenStreetMap contributors and others')}" + (
            f"; {config.T.tr('outlines drawn by {who}').format(who=sig['author'])}." if drawn_by_hand else ".")
    return {"place": f"{c['city']}, {c['country']}", "author": sig["author"], "orcid": sig["orcid"], "logo": logo_path(ROOT, sig),
            "sources": sources, "cite": citation({**pcfg, "labels": {"title": title}}, ROOT)}


def by_hand(rose) -> bool:
    return rose["extra"].get("outline") == "yours"


def chosen(roses, asked):
    if not asked:
        return roses
    out = []
    for name in asked:
        hit = [r for r in roses if name.casefold() in (r["building"].casefold(), r["label"].casefold())]
        if not hit:
            sys.exit(f"nothing is called {name!r} here. There are: {', '.join(r['building'] for r in roses)}")
        out += hit
    return out


def make_page(cfg, dcfg, pcfg, src, net, roses, marks, words, drawn, other):
    folder = resolve(cfg["folder"])
    foot = {}
    for lang, w in words.items():
        config.Words(cfg, lang)                      # its language is the one in use now
        p = carried(pcfg, dcfg, w, w.web_title(), cfg, any(by_hand(r) for r in roses))
        foot[lang] = {"title": w.web_title(), "place": p["place"], "cite": p["cite"], "sources": p["sources"], "who": f"{p['author']} · ORCID {p['orcid']}"}
    html = web.build(web.page_data(cfg, dcfg, net, roses, marks, words, foot, logo_path(ROOT, pcfg["signature"]), other))
    ids, _ = listing_numbers(ROOT)
    if not ids:
        print("WARNING: the list of listing numbers was not found, so they were not searched")
    bad = web.problems(html, ids)
    if bad:
        sys.exit("The page was NOT written, it has something private:\n  " + "\n  ".join(bad))
    (folder / "posters").mkdir(parents=True, exist_ok=True)
    for old in (folder / "posters").glob("*.webp"):   # posters of an earlier run, e.g. of a building that is no longer here
        old.unlink()
    for (building, lang), png in drawn.items():
        web.small_poster(png, folder / "posters", web.poster_name(building, lang), cfg["web"]["poster_width_px"])
    (folder / "index.html").write_text(html, encoding="utf-8")
    print(f"page checked: nothing private found ({len(ids):,} listing numbers searched), {len(html) / 1e6:.1f} MB")
    print("  wrote", folder / "index.html")
    return folder / "index.html"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="config/poster_roses.yaml")
    ap.add_argument("--city")
    ap.add_argument("--by", choices=["building", "neighborhood", "both", "inside", "around"], default="building",
                    help="building = in it and within 400 m; inside = only in it; around = only within 400 m; both = building and neighborhood")
    ap.add_argument("--only", action="append", metavar="NAME", help="one building or neighborhood")
    ap.add_argument("--lang", default="en", help="en, or one of languages in the config, e.g. es")
    ap.add_argument("--web", action="store_true", help="also the web page, with every building and language")
    a = ap.parse_args()
    if a.only and (a.web or a.by == "both"):
        sys.exit("--only makes one poster: leave --web and --by both out")
    for mode in ["building", "neighborhood"] if a.by == "both" else [a.by]:
        run(mode, a)


def run(mode, a):
    cfg = config.load(a.config, mode)
    pcfg = poster_config(ROOT, "config/poster_map.json", a.city)
    src = Source(ROOT, pcfg)
    dcfg = load("config/downstairs.yaml", src.city)
    print(f"\n{SCRIPT} {SCRIPT_VERSION}: {src.city}, by {mode}")

    blds, out_of = (None, []) if mode == "neighborhood" else buildings(dcfg, src.points)
    for line in out_of:
        print("  left out:", line)
    listed = places.read(dcfg)
    marks = malls.together(landmarks(dcfg, listed), malls.load(dcfg, listed))
    net = Network(dcfg)
    notes = []
    if mode in ("building", "around"):
        found, stats = places.load(dcfg, listed)
        use, stats["left_out_far_from_street"] = count.prepare(dcfg, net, found, cfg["groups"], cfg.get("move"))
        stats["used"] = len(use)
        roses = count.around(net, use, blds, cfg["reach_m"])
    if mode in ("building", "inside"):
        near = roses if mode == "building" else None
        roses, more, notes = in_building.load(cfg, dcfg, listed, blds, src.city)
        if near:
            roses = in_building.with_nearby(roses, near, dcfg)
        else:
            stats = more
    if mode == "neighborhood":
        roses, stats, notes = in_neighborhood.load(cfg, dcfg, pcfg, src, ROOT, listed)
    for line in notes:
        print("  CHECK:", line)
    if not roses:
        sys.exit("no building has a known outline: python scripts/building_outlines.py")
    if cfg["price"]["show"]:
        price.add(roses, cfg, pcfg, src, mode)
        for r in roses:
            r["price"]["least"] = pcfg["min_listings"]
    if not any(r["tree"]["n"] for r in roses):
        sys.exit("nothing has places: check config/downstairs.yaml")
    empty = [r["building"] for r in roses if not r["tree"]["n"]]
    if empty:
        print("  without any listed place, so without a poster:", ", ".join(empty))
    for k, v in stats.items():
        print(f"  {k}: {v:,}")
    best, levels = max(roses, key=lambda r: r["tree"]["n"]), max(count.depth(r["tree"]) for r in roses)
    tables = count.tables(roses, cfg["groups"])
    extra = list(dict.fromkeys(k for r in roses for k in r["extra"]))
    print(tables["buildings"][["building", "total", *extra]].to_string(index=False, na_rep="-", float_format=lambda v: f"{v:,.0f}"))

    out = resolve(cfg["output"]) / f"{datetime.now():%Y%m%dT%H%M%S}_{mode}"
    out.mkdir(parents=True)
    stem, files = f"roses_{cfg['mode']}_{src.city}", []
    for name, t in tables.items():
        files.append(out / f"{stem}_{name}.csv")
        t.to_csv(files[-1], index=False, encoding="utf-8-sig")
    font = poster.use_font(dcfg["poster"]["fonts"])
    words, drawn = {}, {}
    for lang in ["en", *cfg["languages"]] if a.web else [a.lang]:
        w = words[lang] = config.Words(cfg, lang)
        own = dcfg["poster"]["names"] = (config.T._now.get("downstairs") or {}).get("names", {})
        for r in chosen(roses, a.only):
            if not r["tree"]["n"]:
                continue
            png = drawn[r["building"], lang] = out / f"Blooms_{cfg['mode']}_{src.city}_{slug(r['building'])}{'' if lang == 'en' else '_' + lang}.png"
            poster.draw(cfg, dcfg, carried(pcfg, dcfg, w, w.title(r["building"]), cfg, by_hand(r)), net, r, best, levels,
                        marks.assign(label=marks.label.replace(own)), w, stats.get("left_out_default_point", 0), png)
            files.append(png)
            if a.web and cfg["price"]["show"] and not cfg["price"]["on_web"]:      # the page gets its own copy, without the price
                drawn[r["building"], lang] = out / "for_the_web" / png.name
                drawn[r["building"], lang].parent.mkdir(exist_ok=True)
                poster.draw(cfg, dcfg, carried(pcfg, dcfg, w, w.title(r["building"]), cfg, by_hand(r)), net, r, best, levels,
                            marks.assign(label=marks.label.replace(own)), w, stats.get("left_out_default_point", 0), drawn[r["building"], lang], with_price=False)
    pair = {"building": "neighborhood", "neighborhood": "building"}.get(mode) if a.by == "both" else None
    other = f"../{Path(cfg[pair]['folder']).name}/index.html" if pair else ""
    page = make_page(cfg, dcfg, pcfg, src, net, roses, marks, words, drawn, other) if a.web else None
    for w in words.values():
        if w.lost:
            print(f"{len(w.lost)} categories without {w.lang} name, left in English. Add them to {cfg['languages'][w.lang]}: {', '.join(sorted(w.lost))}")

    rec = base_record(SCRIPT, SCRIPT_VERSION, src)
    rec.update({"languages": list(words), "places": {**dcfg["inputs"]["places"], "sha256": sha256(resolve(dcfg["inputs"]["places"]["path"]))},
                "network": {**dcfg["inputs"]["network"], "files": {f.name: sha256(f) for f in net.files}}, "settings": cfg,
                "config_sha256": {p: sha256(resolve(p)) for p in (a.config, "config/downstairs.yaml")}, "buildings_left_out": out_of, "to_check": notes,
                "footprints_sha256": sha256(outlines.file_of(cfg, src.city)) if mode in ("building", "inside") else None,
                "own_outlines_sha256": sha256(outlines.own_file(cfg, src.city)) if mode in ("building", "inside") and outlines.own_file(cfg, src.city).exists() else None,
                "summary": stats, "font": font, "page_sha256": sha256(page) if page else None})
    files.append(write_provenance(rec, out, stem))
    for f in files:
        print("  wrote", f.relative_to(ROOT) if f.is_relative_to(ROOT) else f)


if __name__ == "__main__":
    main()
