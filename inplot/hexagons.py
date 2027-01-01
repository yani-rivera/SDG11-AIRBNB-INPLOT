"""Hexagon map: the city in equal cells, coloured by the number of listings of each cell's neighborhood."""

import math

import geopandas as gpd
import numpy as np
from shapely.geometry import Polygon

from inplot.palettes import get_palette
from inplot.palettes.chart_style import contrast
from inplot.language import tr

DEFAULTS = {"width_m": 150, "classes": [1, 5, 20, 50, 100], "city": "#ebe7dd",
            "colors": ["#f8dfcd", "#f3c2ad", "#e8a097", "#d58089", "#b4667f"]}


def settings(cfg: dict) -> dict:
    h = {**DEFAULTS, **(cfg.get("hexagons") or {})}
    if h["classes"] != sorted(set(h["classes"])) or h["classes"][0] != 1:
        raise SystemExit("hexagons.classes must start at 1 and go up, e.g. [1, 5, 20, 50, 100]")
    return h


def colors(h: dict, spec: str | None, library) -> list[str]:
    """The soft colours above, or a palette (light = few listings)."""
    n = len(h["classes"])
    if not spec:
        if len(h["colors"]) != n:
            raise SystemExit(f"hexagons.colors needs {n} colours, one per class")
        return h["colors"]
    c = get_palette(spec, library, n=n, ramp_range=(0.05, 0.95)).colors
    return sorted(c, key=lambda x: -contrast(x, "#000000"))


def grid(extent, width: float, crs) -> gpd.GeoDataFrame:
    """Hexagons with a flat side left and right, covering the frame."""
    x0, y0, x1, y1 = extent
    r = width / math.sqrt(3)
    ang = np.radians([30, 90, 150, 210, 270, 330])
    dx, dy = r * np.cos(ang), r * np.sin(ang)
    cells = []
    for j in range(int((y1 - y0) / (1.5 * r)) + 2):
        for i in range(int((x1 - x0) / width) + 2):
            cx, cy = x0 + (i + 0.5 * (j % 2)) * width, y0 + j * 1.5 * r
            cells.append(Polygon(zip(cx + dx, cy + dy)))
    return gpd.GeoDataFrame(geometry=cells, crs=crs)


def assign(shapes: gpd.GeoDataFrame, extent, h: dict) -> gpd.GeoDataFrame:
    """A cell belongs to the neighborhood at its centre. A neighborhood too small to hold a centre gets the cell it is in."""
    g = grid(extent, h["width_m"], shapes.crs)
    with_l = shapes[(shapes["n_listings"] > 0)][["uid", "neighborhood", "n_listings", "geometry"]]
    c = gpd.GeoDataFrame({"cell": g.index}, geometry=g.centroid, crs=g.crs)
    hit = c.sjoin(with_l, predicate="within").sort_values("n_listings", ascending=False).drop_duplicates("cell").set_index("cell")
    for k in ("uid", "neighborhood", "n_listings"):
        g[k] = hit[k].reindex(g.index)
    for r in with_l[~with_l["uid"].isin(set(hit["uid"]))].itertuples():
        near = np.flatnonzero(g.intersects(r.geometry.representative_point()))
        if len(near):
            g.loc[near[0], ["uid", "neighborhood", "n_listings"]] = [r.uid, r.neighborhood, r.n_listings]
    g["n_listings"] = g["n_listings"].fillna(0).astype(int)
    named = shapes[shapes["uid"] != ""]
    city = np.unique(g.sindex.query(named.geometry, predicate="intersects")[1])
    return g[(g.index.isin(city)) | (g["n_listings"] > 0)].reset_index(drop=True)


def draw_city(ax, base, h, tilt: float = 1.0):
    """The real blocks and streets under the hexagons."""
    g = base.geometry if tilt == 1.0 else base.geometry.affine_transform([1, 0, 0, tilt, 0, 0])
    g.plot(ax=ax, color=h["city"], linewidth=0, zorder=0)


def draw_map(ax, cells, extent, cols, h, st, base):
    draw_city(ax, base, h)
    cells = cells[cells["n_listings"] > 0]
    step = np.searchsorted(h["classes"], cells["n_listings"], side="right")      # 0 = no listings
    cells.plot(ax=ax, color=[h["city"] if s == 0 else cols[s - 1] for s in step], edgecolor=st["surface"], linewidth=0.7,
               alpha=0.9, zorder=2)
    ax.set_xlim(extent[0], extent[2])
    ax.set_ylim(extent[1], extent[3])
    ax.set_aspect("equal")
    ax.axis("off")


def draw_legend(fig, rect, cols, h, st, label_none, price=None):
    """price: (colours, names of the classes, label for no price) when the colour is the price."""
    from matplotlib.lines import Line2D
    fs, k = st["font_size"], h["classes"]
    from matplotlib.patches import Patch
    names = [f"{a}–{b - 1}" for a, b in zip(k, k[1:])] + [tr("{n} or more").format(n=k[-1])]
    title = tr("Listings in the neighborhood")
    if price:
        cols, classes, no_price, grey = price
        names = [*classes, no_price]
        cols, title = [*cols, grey], tr("Median price per night, USD")
    kw = dict(ls="none", marker="h", ms=fs * 1.5, mec=st["surface"])
    items = [Patch(fc=h["city"], ec="none", label=label_none)] + [
        Line2D([], [], mfc=c, label=n, **kw) for c, n in zip(cols, names)]
    ax = fig.add_axes(rect)
    ax.axis("off")
    ax.legend(handles=items, loc="upper center", ncols=len(items), frameon=False, fontsize=fs * 0.95,
              labelcolor=st["text_primary"], title=title, columnspacing=1.8, handletextpad=0.3,
              title_fontproperties={"weight": "bold", "size": fs})


def note(h: dict) -> str:
    return tr("Each hexagon is {m:g} m wide and shows the total of its neighborhood, not of that exact spot.").format(m=h["width_m"])
