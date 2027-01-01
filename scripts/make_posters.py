#!/usr/bin/env python3
"""make_posters.py — every poster and chart, in one folder for each language.

Usage (from the project root):
    python scripts/make_posters.py                      # every language: output/posters/TGU/en, output/posters/TGU/es
    python scripts/make_posters.py --lang es            # only Spanish
    python scripts/make_posters.py --lang es --only story ratings buildings
    python scripts/make_posters.py --list               # the names, without drawing

The posters are those of config/gallery.json: groups (one file each) and sets (one file per building or neighborhood, in a
folder of their own). index.csv says which command made each file. Each script also writes its tables where it always does.
"""
import argparse
import csv
import json
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PICTURES = (".png", ".pdf", ".svg")


def languages() -> list[str]:
    return ["en", *sorted(p.stem for p in (ROOT / "config/languages").glob("*.json"))]


def items(cfg: dict) -> list[dict]:
    """In the order of the gallery: some need a table that an earlier one writes."""
    one = [x for g in cfg["groups"] for x in g["posters"]]
    return [{**x, "file": f"{k:02}_{x['name']}"} for k, x in enumerate(one, 1)] + [{**x, "set": True} for x in cfg.get("sets", [])]


def run(command: str, lang: str, city: str | None) -> tuple[list[Path], str]:
    """The pictures it wrote, or why it could not."""
    line = [sys.executable, *shlex.split(command), "--lang", lang, *(["--city", city] if city else [])]
    r = subprocess.run(line, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        return [], (r.stderr.strip() or r.stdout.strip() or "no message").splitlines()[-1]
    files = [ROOT / x.split("wrote", 1)[1].strip() for x in r.stdout.splitlines() if x.strip().startswith("wrote")]
    files = [f for f in files if f.suffix in PICTURES]
    return files, "" if files else "it made no picture"


def keep(x: dict, files: list[Path], folder: Path) -> list[Path]:
    """Copies the pictures; those of an earlier run are replaced."""
    if x.get("set"):
        folder = folder / x["name"]
        shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True, exist_ok=True)
    out = []
    for f in files:
        to = folder / (f.name if x.get("set") else x["file"] + f.suffix)
        shutil.copyfile(f, to)
        out.append(to)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lang", nargs="+", metavar="LANG", help=f"one or more of: {', '.join(languages())}. Without it, all")
    ap.add_argument("--only", nargs="+", metavar="WORD", help="only those whose name contains one of these words")
    ap.add_argument("--city", help="another city, e.g. SPS")
    ap.add_argument("--out", default="output/posters")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    cfg = json.loads((ROOT / "config/gallery.json").read_text(encoding="utf-8"))
    todo = [x for x in items(cfg) if not a.only or any(w in x["name"] for w in a.only)]
    if a.list or not todo:
        print("\n".join(f"{x['name']:<22}{x['title']}" for x in items(cfg)))
        for x in cfg.get("held", []):
            print(f"held back: {x['title']}, {x['why']}. By itself: python {x['command']}")
        sys.exit(0 if a.list else "no poster has that in its name")
    langs = a.lang or languages()
    if set(langs) - set(languages()):
        sys.exit(f"there is no language {sorted(set(langs) - set(languages()))}. There are: {', '.join(languages())}")
    settings = ROOT / "config/poster_map.json"
    if not settings.exists():
        sys.exit("config/poster_map.json is not here yet. Run this once: python scripts/setup_from_airbnb.py")
    city = a.city or json.loads(settings.read_text(encoding="utf-8-sig")).get("city", "TGU")
    failed = []
    for lang in langs:
        folder, rows = ROOT / a.out / city / lang, []
        print(f"\n{lang}: {folder}")
        for k, x in enumerate(todo, 1):
            print(f"{k:>3}/{len(todo)}  {x['title']} ... ", end="", flush=True)
            files, problem = run(x["command"], lang, a.city)
            print(f"NOT MADE\n         {problem}" if problem else "ok" if not x.get("set") else f"ok, {len(files)} files")
            if problem:
                failed.append(f"{lang}/{x['name']}")
                continue
            rows += [{"file": f.relative_to(folder).as_posix(), "poster": x["title"], "command": f"python {x['command']} --lang {lang}"} for f in keep(x, files, folder)]
        if rows and not a.only:
            with open(folder / "index.csv", "w", newline="", encoding="utf-8-sig") as f:
                w = csv.DictWriter(f, rows[0])
                w.writeheader()
                w.writerows(rows)
    print(f"\nNot made: {', '.join(failed)}. Any earlier file of them stays" if failed else "\nAll made.")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
