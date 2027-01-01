"""Make config/ from the templates of config_templates/.

    python scripts/start_config.py            # copies what is missing in config/; it never replaces a file that is there
    python scripts/start_config.py --check    # for the author, before publishing: are the templates complete, and with nothing personal?

config/ is for your computer and is not in the repository. After the first run, write in it your name, your map layers and your places.
"""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

__version__ = "1.0.0"
ROOT = Path(__file__).resolve().parents[1]
FROM, TO = ROOT / "config_templates", ROOT / "config"
KINDS = {".json", ".yaml", ".yml"}


def files(folder):
    return {p.relative_to(folder).as_posix(): p for p in sorted(folder.rglob("*")) if p.suffix in KINDS}


def read(p):
    text = p.read_text(encoding="utf-8-sig")
    return json.loads(text) if p.suffix == ".json" else yaml.safe_load(text)


def start():
    if not FROM.is_dir():
        sys.exit("config_templates/ is not here.")
    new = []
    for name, p in files(FROM).items():
        target = TO / name
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, target)
            new.append(name)
    print(f"{len(new)} files made in config/; {len(files(FROM)) - len(new)} were already there and did not change.")
    if "poster_map.json" in new:
        print("Now write in config/poster_map.json your name (signature) and your map layers (gis, locator).")


def personal():
    """The words of config/ that no template may have: the signature and the folders of the map layers."""
    c = read(TO / "poster_map.json")
    words = [c["signature"].get("author"), c["signature"].get("orcid"), c["gis"].get("folder"), str(Path.home())]
    return [w for w in words if w]


def check():
    wrong, mine, theirs = [], files(TO), files(FROM)
    wrong += [f"no template for config/{n}" for n in mine if n not in theirs]
    wrong += [f"config_templates/{n} has no file in config/" for n in theirs if n not in mine]
    for n in mine.keys() & theirs.keys():
        a, b = read(mine[n]), read(theirs[n])
        if isinstance(a, dict) and isinstance(b, dict):
            wrong += [f"config_templates/{n} does not have the setting: {k}" for k in a if k not in b]
    for p in FROM.rglob("*"):
        if p.is_file() and p.suffix not in KINDS and p.name != ".DS_Store":
            wrong.append(f"not a template: {p.relative_to(ROOT)}")
    for n, p in theirs.items():
        text = p.read_text(encoding="utf-8-sig")
        wrong += [f"config_templates/{n} has something personal: {w}" for w in personal() if w in text]
    if (ROOT / ".git").exists():
        def git(*a):
            return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True)
        if git("ls-files", "config").stdout.strip():
            wrong.append("git is following config/. Take it out with: git rm -r --cached config")
        if git("log", "--all", "--oneline", "--", "config").stdout.strip():
            wrong.append("config/ is in an older commit: ignoring it now does not take it out of the history")
        if git("check-ignore", "-q", "config/poster_map.json").returncode:
            wrong.append("config/ is not ignored: add the line /config/ to .gitignore")
    print("\n".join(wrong) if wrong else "The templates are complete, and nothing of config/ goes to the repository.")
    sys.exit(bool(wrong))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    check() if ap.parse_args().check else start()
