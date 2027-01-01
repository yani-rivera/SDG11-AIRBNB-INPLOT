#!/usr/bin/env python3
"""check_public.py — run before publishing: is there anything private in what goes to the repository?

Usage (from the project root):
    python scripts/check_public.py

It looks at the files that git would publish (or, without git, at everything except the folders of .gitignore) for: tables of
listings, the Airbnb number of any listing, and folders of your computer. It changes nothing.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from inplot.private_ids import listing_numbers  # noqa: E402

PRIVATE = ("data/input/", "data/places/", "output/", "tables/")
HOME = re.compile(r"(?:/Users/|/home/|/Volumes/|[A-Z]:\\\\?Users)[^\s\"',]*")
NUMBER = re.compile(r"(?<![\d.])\d{5,}(?![\d.])")


def published() -> tuple[list[Path], str]:
    r = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if r.returncode == 0 and Path(top.stdout.strip()).resolve() == ROOT:
        return [ROOT / x for x in r.stdout.splitlines() if (ROOT / x).is_file()], "git"
    every = [p for p in ROOT.rglob("*") if p.is_file() and "__pycache__" not in p.parts and ".git" not in p.parts and p.name != ".DS_Store"]
    return [p for p in every if not p.relative_to(ROOT).as_posix().startswith(PRIVATE) or p.name == ".gitkeep"], "no git here, so the folders of .gitignore were left out"


def main():
    files, how = published()
    ids, coded = listing_numbers(ROOT)
    found = []
    for p in files:
        name = p.relative_to(ROOT).as_posix()
        if name.startswith(PRIVATE) and p.name != ".gitkeep":
            found.append(f"{name}: this folder is private")
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue                                 # a picture
        hit = sorted(ids & set(NUMBER.findall(text)))
        found += [f"{name}: {len(hit)} listing numbers, e.g. {hit[0]}"] if hit else []
        if p != Path(__file__).resolve():
            found += [f"{name}: a folder of your computer, {m}" for m in sorted(set(HOME.findall(text)))]
    print(f"{len(files)} files looked at ({how}), {len(ids):,} listing numbers searched")
    if not ids:
        print("WARNING: the listing numbers were not searched, because the list of them was not found: "
              + ("the registry of the codes (private/ in SDG11-TGU-AIRBNB)" if coded else "there are no exported tables"))
    for x in found:
        print("  PRIVATE  " + x)
    print("Do not publish yet." if found else "Nothing private found.")
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()
