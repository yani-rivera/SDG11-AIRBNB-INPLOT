"""One sheet with the best posters, small: the sampler of the project.

    python scripts/make_sampler.py

It only joins the pictures of docs/images (run make_gallery.py first). Which ones, in which order and with which words: config/sampler.json.
Beside the picture it writes a .json with the version, the date and the pictures used.
"""
import json
import re
import sys
from datetime import datetime
from pathlib import Path

from matplotlib import font_manager
from PIL import Image, ImageDraw, ImageFont

__version__ = "1.1.0"
ROOT = Path(__file__).resolve().parents[1]
PAPER, INK, GREY, EDGE = "#fbfaf5", "#1b1a17", "#56544e", "#d8d4c8"


def font(px, bold=False):
    f = font_manager.findfont(font_manager.FontProperties(family="DejaVu Sans", weight="bold" if bold else "normal"))
    return ImageFont.truetype(f, int(px))


def citation():
    """Version and year, from CITATION.cff."""
    s = (ROOT / "CITATION.cff").read_text(encoding="utf-8-sig")
    version = re.search(r"(?m)^version:\s*[\"']?([^\"'\s]+)", s)
    year = re.search(r"(?m)^date-released:\s*[\"']?(\d{4})", s)
    return (version.group(1) if version else "?"), (year.group(1) if year else str(datetime.now().year))


def find_logo(cfg):
    """The one in sampler.json; if empty, the one of the other posters (poster_map.json)."""
    names = [cfg.get("logo", "")]
    shared = ROOT / "config/poster_map.json"
    if shared.exists():
        names += re.findall(r'"([^"]*logo[^"]*\.(?:png|jpg))"', shared.read_text(encoding="utf-8-sig"), re.I)
    for n in filter(None, names):
        for p in (Path(n).expanduser(), ROOT / n, ROOT / "config" / n):
            if p.is_file():
                return p


def wrap(d, text, f, width):
    lines = [""]
    for w in text.split():
        t = f"{lines[-1]} {w}".strip()
        if d.textlength(t, font=f) <= width:
            lines[-1] = t
        else:
            lines.append(w)
    return "\n".join(lines)


def load(cfg):
    folder, found = ROOT / cfg["images"], []
    for p in cfg["posters"]:
        if (folder / p["file"]).is_file():
            found.append((folder / p["file"], p["text"]))
        else:
            print(f"not found, left out: {cfg['images']}/{p['file']}")
    if not found:
        sys.exit("No pictures. Run first: python scripts/make_gallery.py")
    changed = (ROOT / "CITATION.cff").stat().st_mtime
    old = [f.name for f, _ in found if f.stat().st_mtime < changed]
    if old:
        print("drawn before the last change of version, draw them again:", ", ".join(old))
    return found


def draw(cfg, posters, version, year):
    W, cols = cfg["width_px"], cfg["columns"]
    u = W / 100                                       # all sizes are a part of the width
    m, gap = 3.2 * u, 1.8 * u
    pics = []
    for f, text in posters:
        with Image.open(f) as im:
            im = im.convert("RGBA")
            flat = Image.new("RGB", im.size, PAPER)
            flat.paste(im, mask=im.getchannel("A"))
            pics.append((flat, text))
    # the posters of a row have the same height and fill the width, so a tall one is not left tiny
    rows, y = [], 11.2 * u
    for i in range(0, len(pics), cols):
        part = pics[i:i + cols]
        room = W - 2 * m - (len(part) - 1) * gap
        high = min(room / sum(im.width / im.height for im, _ in part), cfg["tallest"] * W)
        rows.append((part, y, high))
        y += high + 4.6 * u
    page = Image.new("RGB", (W, int(y + 6.6 * u)), PAPER)
    d = ImageDraw.Draw(page)
    d.text((m, 2.6 * u), cfg["title"], font=font(3.7 * u, True), fill=INK)
    d.text((m, 7.7 * u), cfg["subtitle"].format(n=len(pics)), font=font(1.35 * u), fill=GREY)
    for part, yy, high in rows:
        x = m
        for im, text in part:
            im = im.resize((round(high * im.width / im.height), round(high)), Image.LANCZOS)
            px, py = round(x), round(yy)
            page.paste(im, (px, py))
            d.rectangle((px - 1, py - 1, px + im.width, py + im.height), outline=EDGE, width=max(2, round(u / 18)))
            d.multiline_text((px, py + im.height + 0.6 * u), wrap(d, text, font(1.15 * u, True), im.width), font=font(1.15 * u, True), fill=INK, spacing=0.3 * u)
            x += im.width + gap
    d.line((m, y, W - m, y), fill=EDGE, width=max(2, round(u / 14)))
    right, logo = W - m, find_logo(cfg)
    if logo:
        with Image.open(logo) as im:
            im = im.convert("RGBA")
            im.thumbnail((int(6.2 * u), int(3.6 * u)), Image.LANCZOS)
            page.paste(im, (round(right - im.width), round(y + 0.8 * u)), im)
            right -= im.width + 1.5 * u
    else:
        print('no logo found: write its path in "logo", in config/sampler.json')
    f = font(0.82 * u)
    words = "\n".join(wrap(d, t, f, right - m) for t in (cfg["note"], cfg["cite"].format(version=version, year=year), cfg["author"]))
    d.multiline_text((m, y + 1 * u), words, font=f, fill=GREY, spacing=0.45 * u)
    return page


def main():
    cfg = json.loads((ROOT / "config/sampler.json").read_text(encoding="utf-8-sig"))
    version, year = citation()
    posters = load(cfg)
    out = ROOT / cfg["output"]
    out.parent.mkdir(parents=True, exist_ok=True)
    page = draw(cfg, posters, version, year)
    page.save(out, optimize=True)
    info = {"script": f"make_sampler.py {__version__}", "project_version": version, "made": datetime.now().isoformat(timespec="seconds"),
            "pictures": [f.name for f, _ in posters]}
    out.with_suffix(".json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(posters)} posters -> {out.relative_to(ROOT)} ({page.width} x {page.height})")


if __name__ == "__main__":
    main()
