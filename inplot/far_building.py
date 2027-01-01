"""A building far from all the others makes a map mostly empty. It gets its own small map in a corner."""

import math

import matplotlib.patheffects as pe
import numpy as np

from inplot.language import tr
from inplot.price_rows import ink

WAYS = ("north", "northeast", "east", "southeast", "south", "southwest", "west", "northwest")
DEFAULTS = {"show": True, "saves": 0.3, "min_km": 2.5, "size": 0.25}      # saves: share of the map that is not needed without it


def settings(cfg: dict) -> dict:
    own = cfg.get("far_building")
    return {**DEFAULTS, **(own if isinstance(own, dict) else {} if own is None else {"show": bool(own)})}


def find(points, f: dict) -> list[str]:
    """uid of the buildings (two at most) without which the map is much smaller."""
    p, out = points[points["price_shown"]].drop_duplicates("uid"), []
    if not f["show"]:
        return out

    def area(g):
        x0, y0, x1, y1 = g.total_bounds
        return max(x1 - x0, 1) * max(y1 - y0, 1)
    while len(p) >= 4 and len(out) < 2:
        less = {u: 1 - area(p[p["uid"] != u]) / area(p) for u in p["uid"]}
        u = max(less, key=less.get)
        one = p.loc[p["uid"] == u].geometry.iloc[0]
        if less[u] < f["saves"] or p[p["uid"] != u].distance(one).min() < f["min_km"] * 1000:
            break
        out.append(u)
        p = p[p["uid"] != u]
    return out


def where(point, others) -> str:
    """How far and which way from the nearest of the other buildings."""
    away = others.distance(point)
    q = others.geometry.loc[away.idxmin()]
    way = WAYS[round(math.degrees(math.atan2(point.x - q.x, point.y - q.y)) / 45) % 8]
    return tr("{km:.1f} km {way} of the nearest one").format(km=away.min() / 1000, way=tr(way))


def draw(ax, far, near, base, sc, st, f: dict, extent):
    """The small maps, each in a corner of ax without buildings. far, near: with price; both with number."""
    x0, y0, x1, y1 = extent
    fs, s = st["font_size"], f["size"]
    ax.apply_aspect()
    box = ax.get_window_extent()
    tall = s * box.width / box.height                 # square
    at = np.c_[(near.geometry.x - x0) / (x1 - x0), (near.geometry.y - y0) / (y1 - y0)]
    corners = [(0.0, 0.0), (1 - s, 0.0), (0.0, 1 - tall), (1 - s, 1 - tall)]
    halo = [pe.withStroke(linewidth=4, foreground=st["surface"])]
    for r in far.itertuples():
        free = min(corners, key=lambda c: ((at[:, 0] > c[0] - 0.05) & (at[:, 0] < c[0] + s + 0.05) & (at[:, 1] > c[1] - 0.05) & (at[:, 1] < c[1] + tall + 0.05)).sum())
        corners.remove(free)
        a = ax.inset_axes([*free, s, tall], zorder=20)
        p, half = r.geometry, 700
        cut = base.cx[p.x - half:p.x + half, p.y - half:p.y + half]
        a.set_facecolor(st["surface"])
        if len(cut):
            cut.plot(ax=a, color=st["no_data"], linewidth=0)
        a.set(xlim=(p.x - half, p.x + half), ylim=(p.y - half, p.y + half), xticks=[], yticks=[], xlabel="", ylabel="")
        a.set_aspect("equal")
        for side in a.spines.values():
            side.set(color=st["text_secondary"], lw=1.4)
        d, c = sc.size(r.n_listings), sc.color(r.median)
        a.plot(p.x, p.y, "o", ms=d, mfc=c, mec=st["text_primary"], mew=1.6)
        a.text(p.x, p.y, str(r.number), ha="center", va="center_baseline", fontsize=min(fs * 0.85, d * 0.62), fontweight="bold", color=ink(c, st))
        a.text(0.5, 0.95, r.neighborhood, transform=a.transAxes, ha="center", va="top", fontsize=fs * 0.85, fontweight="bold", color=st["text_primary"], path_effects=halo)
        a.text(0.5, 0.05, where(p, near).replace(" of ", "\nof ").replace(" del ", "\ndel "), transform=a.transAxes, ha="center", va="bottom", fontsize=fs * 0.72, color=st["text_secondary"],
               linespacing=1.2, path_effects=halo)
