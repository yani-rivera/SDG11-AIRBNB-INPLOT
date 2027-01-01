"""The web page: one file, without outside libraries, and the check that it has nothing private."""
import base64
import hashlib
import io
import json
import re
from pathlib import Path

import numpy as np
from PIL import Image

from inplot.downstairs.poster import map_frame, reached, xy
from inplot.source import slug

from . import count

TEMPLATE = Path(__file__).with_name("page.html")
HOME = re.compile("(?:/(?:" + "|".join(["Users", "home", "Volumes"]) + r")/|[A-Z]:\\+Users)[^\s\"',]*")      # folders of a computer
NUMBER = re.compile(r"(?<![\d.])\d{5,}(?![\d.])")


def poster_name(building: str, lang: str) -> str:
    return f"{slug(building)}_{lang}.webp"


def small_poster(png: Path, folder: Path, name: str, width: int) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    with Image.open(png) as im:
        im = im.convert("RGB")
        im.thumbnail((width, width * 4), Image.LANCZOS)
        im.save(folder / name, "WEBP", quality=86)


def logo_uri(path) -> str:
    if not path:
        return ""
    with Image.open(path) as im:
        im = im.convert("RGBA")
        im.thumbnail((260, 260), Image.LANCZOS)
        out = io.BytesIO()
        im.save(out, "PNG")
    return "data:image/png;base64," + base64.b64encode(out.getvalue()).decode()


def small_tree(node: dict) -> list:
    return [node["n"], {k: small_tree(v) for k, v in node["kids"].items()}]


def page_data(cfg, dcfg, net, roses, marks, words: dict, foot: dict, logo, other: str) -> dict:
    """Only names of buildings, the streets, and points with a category. Coordinates are metres from a corner of the map."""
    x0, y0, x1, y1 = map_frame({"reach_m": [cfg.get("reach_m") or 200]}, _points(roses), marks)
    if cfg["mode"] == "neighborhood":
        b = [r["shape"].bounds for r in roses]
        x0, y0, x1, y1 = min(v[0] for v in b) - 200, min(v[1] for v in b) - 200, max(v[2] for v in b) + 200, max(v[3] for v in b) + 200

    def line(a):
        a = np.round(np.asarray(a) - (x0, y0)).astype(int)
        return a.ravel().tolist()
    box = net.streets.cx[x0:x1, y0:y1]
    main = box[[str(c).split("_")[0] in cfg["web"]["extra_streets"] for c in box.c]]
    close = box[box.intersects(_points(roses).buffer(200).union_all())] if cfg["mode"] == "inside" else box[:0]
    keys = list(cfg["groups"])
    seen = {k for r in roses for path in r["places"].path for k in path} | set(keys)
    items = [{"name": r["building"], "at": line([(r["point"].x, r["point"].y)]), "tree": small_tree(r["tree"]),
              "streets": [line(s) for s in reached(net, [r["done"]], cfg["reach_m"])] if r["done"] else [],
              "inside": [count.by_group(r).get(g, 0) for g in keys] if cfg["mode"] == "building" and r.get("known", True) else [],
              "known": r.get("known", True),
              "shape": [] if r["shape"] is None else [line(xy(g.exterior)) for g in getattr(r["shape"].simplify(1), "geoms", [r["shape"].simplify(1)])],
              "dots": [[round(p.x - x0), round(p.y - y0), keys.index(k[0]), int(w)] for p, k, w in zip(r["places"].geometry, r["places"].path, r["places"].in_it)],
              "poster": {w: "posters/" + poster_name(r["building"], w) for w in words} if r["tree"]["n"] else None} for r in roses]
    return {"close": [line(xy(l)) for l in close.geometry], "other": other, "size": [round(x1 - x0), round(y1 - y0)], "mode": cfg["mode"], "reach": cfg.get("reach_m") or 0, "beside": cfg.get("beside_m", 0), "petal": cfg.get("petal_m", 0), "petal_px": cfg.get("petal_px", 0), "wheel": cfg["wheel"],
            "groups": [{"id": k, "color": v["color"]} for k, v in cfg["groups"].items()], "main": [line(xy(l)) for l in main.geometry],
            "marks": [{"name": m.label, "at": line([(m.geometry.x, m.geometry.y)])} for m in marks.itertuples()], "buildings": items,
            "names": {w: {k: x.category(k) for k in sorted(seen)} for w, x in words.items()}, "foot": foot, "logo": logo_uri(logo)}


def _points(roses):
    import geopandas as gpd
    return gpd.GeoDataFrame({"building": [r["building"] for r in roses]}, geometry=[r["point"] for r in roses])


def build(data: dict) -> str:
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    for ch in "<>&\u2028\u2029":                     # no name can close the script or become HTML
        text = text.replace(ch, f"\\u{ord(ch):04x}")
    html = TEMPLATE.read_text(encoding="utf-8")
    for tag, mark in (("style", "__STYLE__"), ("script", "__SCRIPT__")):      # the browser runs only these exact texts
        body = re.search(rf"<{tag}>(.*?)</{tag}>", html, re.S).group(1)
        html = html.replace(mark, "'sha256-" + base64.b64encode(hashlib.sha256(body.encode()).digest()).decode() + "'")
    return html.replace("__DATA__", text)


def problems(html: str, listing_ids: set) -> list[str]:
    """What must never be in the page."""
    text = re.sub(r"data:image/png;base64,[A-Za-z0-9+/=]+", "", html)
    out = [f"a folder of your computer: {x}" for x in sorted(set(HOME.findall(text)))]
    out += [f"a listing number: {x}" for x in sorted(listing_ids & set(NUMBER.findall(text)))[:3]]
    out += [f"a link to a listing: {x}" for x in sorted(set(re.findall(r"airbnb\.[a-z.]+/[^\s\"']*", text, re.I)))[:3]]
    out += [f"a price: {x}" for x in sorted(set(re.findall(r"(?:US)?\$ ?\d[\d.,]*|\b\d+ ?USD\b", text)))[:3]]
    out += [f"something loaded from outside: {x}" for x in re.findall(r"(?:src|href)\s*=\s*[\"'](?:https?:)?//[^\"']+", text)[:3]]
    out += [f"a private field: {x}" for x in ("listing_id", "n_listings", "median_price") if x in text]
    return out
