#!/usr/bin/env python3
"""make_gallery.py — draw every poster and put a small picture of each one in the README.

Usage (from the project root):
    python scripts/make_gallery.py                       # all of them
    python scripts/make_gallery.py --only story petals   # only those whose name contains one of these words
    python scripts/make_gallery.py --readme              # only write the README again, without drawing

The list, its texts and the size of the pictures are in config/gallery.json. The pictures go to docs/images, which is part of
the repository; output/ is not. The README changes only between the two gallery marks.
"""
import argparse
import json
import shlex
import subprocess
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
START, END = "<!-- gallery: written by scripts/make_gallery.py -->", "<!-- end of the gallery -->"


def draw(item: dict, folder: Path, width: int) -> str | None:
    """Runs one poster and saves its small picture. Returns what went wrong, or None."""
    r = subprocess.run([sys.executable, *shlex.split(item["command"])], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        return (r.stderr.strip() or r.stdout.strip() or "no message").splitlines()[-1]
    pngs = [x.split("wrote", 1)[1].strip() for x in r.stdout.splitlines() if x.strip().startswith("wrote") and x.rstrip().endswith(".png")]
    if not pngs:
        return 'it made no PNG: add "png" to output.formats in config/poster_map.json'
    with Image.open(ROOT / pngs[0]) as im:
        im = im.convert("RGB")
        im.thumbnail((width, width * 4), Image.LANCZOS)
        im.quantize(256, dither=Image.Dither.NONE).save(folder / f"{item['name']}.png")      # 256 colours: a light file
    return None


def gallery(cfg: dict) -> str:
    folder, out = cfg["folder"], []
    for group in cfg["groups"]:
        out += [f"### {group['title']}", ""]
        for x in group["posters"]:
            has = (ROOT / folder / f"{x['name']}.png").exists()
            out += [f"#### {x['title']}", "", x["text"], "", f"**How to read it.** {x['read']}", "", "```", f"python {x['command']}", "```", ""]
            out += [f"[![{x['title']}]({folder}/{x['name']}.png)]({folder}/{x['name']}.png)" if has else "*Picture not made yet: `python scripts/make_gallery.py`*", ""]
    return "\n".join(out).rstrip()


def write_readme(cfg: dict) -> None:
    path = ROOT / "README.md"
    text = path.read_text(encoding="utf-8")
    if text.count(START) != 1 or text.count(END) != 1:
        sys.exit(f"README.md needs these two lines, once each, around the gallery:\n{START}\n{END}")
    before, after = text.split(START)[0], text.split(END)[1]
    path.write_text(f"{before}{START}\n\n{gallery(cfg)}\n\n{END}{after}", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", nargs="+", metavar="WORD")
    ap.add_argument("--readme", action="store_true")
    a = ap.parse_args()
    cfg = json.loads((ROOT / "config/gallery.json").read_text(encoding="utf-8"))
    folder = ROOT / cfg["folder"]
    folder.mkdir(parents=True, exist_ok=True)
    items = [x for g in cfg["groups"] for x in g["posters"] if not a.only or any(w in x["name"] for w in a.only)]
    if not items:
        sys.exit("no poster has that in its name: " + ", ".join(x["name"] for g in cfg["groups"] for x in g["posters"]))
    failed = []
    for k, x in enumerate([] if a.readme else items, 1):
        print(f"{k:>2}/{len(items)}  {x['title']} ... ", end="", flush=True)
        problem = draw(x, folder, cfg["width_px"])
        print(f"NOT MADE\n       {problem}" if problem else "ok")
        failed += [x["name"]] if problem else []
    write_readme(cfg)
    print("README.md written" + (f"; not made: {', '.join(failed)}. Any earlier picture of them stays" if failed else ""))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
