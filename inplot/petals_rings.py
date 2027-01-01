"""The rose in real kilometres: each piece is one direction and one distance. Its colour says how many apartments and at what price,
with the nine colours of the bivariate hexagon map."""
import math

import matplotlib.patheffects as pe
import numpy as np
import pandas as pd
from matplotlib.patches import Wedge

from inplot import hexagons_bivariate as HB
from inplot.poster_map import draw_layer


def settings(cfg: dict, pcfg: dict) -> dict:
    b = HB.settings({**pcfg, "hexagons_bivariate": {**(pcfg.get("hexagons_bivariate") or {}), **(cfg.get("rings") or {})}})
    if b["price_edges"] is None:
        raise SystemExit("rings.price_edges needs two prices going up, e.g. [45, 60]")
    return b


def cells(d: pd.DataFrame, n_petals: int, limits: list, min_n: int) -> tuple[pd.DataFrame, int]:
    """One row for each direction and distance; and how many apartments are beyond the last ring."""
    p = d[d["petal"].ge(0).fillna(False)]
    far = int((p["km"] >= limits[-1]).sum())
    p = p[p["km"] < limits[-1]].assign(ring=lambda x: np.searchsorted(limits, x["km"], side="right"))
    t = p.groupby(["petal", "ring"])["price"].agg(n="size", median="median")
    t = t.reindex(pd.MultiIndex.from_product([range(n_petals), range(len(limits))], names=["petal", "ring"])).reset_index()
    t["n"] = t["n"].fillna(0).astype(int)
    t.loc[t["n"] < min_n, "median"] = np.nan
    return t, far


def colour_of(b: dict, usd: float) -> str:
    """The middle tone of the price class, for the graph beside the map."""
    return b["colors"][int(np.searchsorted(b["price_edges"], float(f"{usd:.0f}"), side="right"))][1]


def dark(colour: str) -> bool:
    r, g, b = (int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.299 * r + 0.587 * g + 0.114 * b < 0.55


def draw_map(ax, polys, homes, layers, c, t, total, limits, b, spots, cfg, st):
    fs, lab, k = st["font_size"], cfg["labels"], len(total)
    last, w = limits[-1] * 1000, 360 / k
    half = last * cfg.get("rings", {}).get("room", 1.42)
    inch = 2 * half / (ax.get_position().width * ax.figure.get_figwidth())             # metres in an inch of the page
    halo = [pe.withStroke(linewidth=4, foreground=st["surface"])]
    polys.plot(ax=ax, color=st["no_data"], linewidth=0, zorder=1)
    homes.plot(ax=ax, color=st["outline"], linewidth=0, alpha=0.7, zorder=1.5)
    for spec, g in layers:
        draw_layer(ax, g, spec, st, fs)
    edges = [0, *(x * 1000 for x in limits)]
    for r in t.itertuples():
        mid, a, z = 90 - r.petal * w, edges[r.ring], edges[r.ring + 1]
        if not r.n:
            ax.add_patch(Wedge((c.x, c.y), z, mid - w / 2, mid + w / 2, width=z - a, fc="none", ec=st["outline"], lw=0.9, zorder=3))
            continue
        cls = HB.classes(r.n, r.median, b, b["price_edges"])
        fill = b["colors"][cls[0]][cls[1]] if cls else b["few"]
        ax.add_patch(Wedge((c.x, c.y), z, mid - w / 2, mid + w / 2, width=z - a, fc=fill, ec=st["surface"], lw=2, alpha=0.93, zorder=4))
        u, v = math.cos(math.radians(mid)), math.sin(math.radians(mid))
        at = (a + z) / 2 if a else z * 0.66
        room = min(2 * at * math.tan(math.radians(w / 2)), 1.25 * (z - a)) / inch * 72               # points across the piece
        size = min(fs * 0.98, room / 2.9)
        text = f"{r.n}\n${r.median:.0f}" if cls else f"{r.n}"
        ax.text(c.x + u * at, c.y + v * at, text, ha="center", va="center", fontsize=size, fontweight="bold", linespacing=1.1,
                color="#ffffff" if dark(fill) else st["text_primary"], zorder=8,
                path_effects=[pe.withStroke(linewidth=3, foreground=fill)])
    if spots:
        ax.scatter(*zip(*spots), marker="s", s=(fs * 0.45) ** 2, color=st["text_primary"], ec=st["surface"], lw=1.1, zorder=7)
    line = math.radians(90 - w / 2)                    # the names of the rings, on the line between the first two directions
    for x in limits:
        ax.text(c.x + math.cos(line) * x * 1000, c.y + math.sin(line) * x * 1000, f"{x:g} km", ha="center", va="center", fontsize=fs * 0.72,
                color=st["text_primary"], path_effects=halo, zorder=9)
    names = lab["directions_long"] if k == 8 and lab.get("directions_long") else lab["directions"][:: 16 // k]
    for i, r in enumerate(total.itertuples()):
        mid = math.radians(90 - i * w)
        u, v = math.cos(mid), math.sin(mid)
        lines = [(names[i], 1.05, "bold", "normal"), *[(q, 0.76, "normal", "normal" if r.of_buildings else "italic") for q in r.names]]
        tall = sum(z for _, z, _, _ in lines) * fs * 1.4 / 72 * inch
        x, y = c.x + u * (last + 0.14 * inch), c.y + v * (last + 0.14 * inch) + tall * (0.5 + 0.5 * v)
        for q, z, weight, style in lines:
            step = z * fs * 1.4 / 72 * inch
            ax.text(x, y - step / 2, q, ha="center" if abs(u) < 0.3 else "left" if u > 0 else "right", va="center", fontsize=fs * z, fontweight=weight,
                    style=style, color=st["text_primary"], path_effects=halo, zorder=9)
            y -= step
    ax.plot(c.x, c.y, "o", ms=fs * 0.8, color=st["text_primary"], mec=st["surface"], mew=1.6, zorder=9)
    ax.set_xlim(c.x - half, c.x + half)
    ax.set_ylim(c.y - half, c.y + half)
    ax.set_aspect("equal")
    ax.axis("off")
