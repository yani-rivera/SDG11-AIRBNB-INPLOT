"""Locator: a small map of the whole city with a box around the part that the main map shows."""

import geopandas as gpd
import numpy as np
from matplotlib.patches import Rectangle

DEFAULTS = {"show": True, "share": 0.96, "city": "#d3cdbf", "box": "#8c4a2f", "label": "In the box: the part of the city on this map"}


def settings(cfg: dict) -> dict:
    v = cfg.get("locator")
    return {**DEFAULTS, **(v if isinstance(v, dict) else {} if v is None else {"show": bool(v)})}


def city_layer(root, cfg: dict, polys):
    """(polygons for the locator, its GIS record). locator.file = a layer of the urban area, in gis.folder; without it, all
    the neighborhoods are used. A layer of its own is shown whole."""
    from inplot.map_data import gis_path, read_gis
    v = cfg.get("locator")
    if not (isinstance(v, dict) and v.get("file")):
        return polys, None
    if not v.get("source"):
        raise SystemExit("locator.source is missing: say where the urban layer comes from, e.g. \"AMDC 2024, urban neighborhoods only\"")
    path = gis_path(root, cfg, v["file"])
    g = read_gis(path, v.get("layer"), polys.crs)
    g = g[g.geom_type.isin(["Polygon", "MultiPolygon"])]
    if g.empty:
        raise SystemExit(f"{path.name} has no polygons")
    urban = gpd.GeoDataFrame({"uid": ["urban"] * len(g)}, geometry=g.geometry.values, crs=g.crs)
    return urban, {"path": str(path), "source": v["source"]}


def city_frame(polys, extent, share: float) -> tuple:
    """The built city: leaves out the few neighborhoods farthest out (villages of the municipality), never the main map."""
    p = polys[polys["uid"] != ""].geometry.representative_point()
    if (polys["uid"] == "urban").all():
        b = polys.total_bounds
        p, share = polys.geometry.representative_point().iloc[:0], 1.0
    q = (1 - share) / 2
    if len(p):
        x0, x1 = np.quantile(p.x, [q, 1 - q])
        y0, y1 = np.quantile(p.y, [q, 1 - q])
    else:
        x0, y0, x1, y1 = b
    pad = 0.04 * max(x1 - x0, y1 - y0)
    return (min(x0 - pad, extent[0] - pad), min(y0 - pad, extent[1] - pad),
            max(x1 + pad, extent[2] + pad), max(y1 + pad, extent[3] + pad))


def draw(ax, polys, extent, places, s: dict, st: dict):
    """places: [(x, y)] of what the main map shows, as small dots."""
    f = city_frame(polys, extent, s["share"])
    polys.plot(ax=ax, color=s["city"], linewidth=0, zorder=1)
    if len(places):
        ax.plot(*np.array(places).T, "o", ms=2.6, color=s["box"], mec="none", zorder=2)
    ax.add_patch(Rectangle((extent[0], extent[1]), extent[2] - extent[0], extent[3] - extent[1], fill=False,
                           ec=s["box"], lw=2, zorder=3))
    ax.set_xlim(f[0], f[2])
    ax.set_ylim(f[1], f[3])
    ax.set_aspect("equal")
    ax.set_anchor("NE")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.set_facecolor(st["surface"])
    for sp in ax.spines.values():
        sp.set_color(st["outline"])


def caption(extent, s: dict) -> str:
    return f"{s['label']}, {(extent[2] - extent[0]) / 1000:.0f} × {(extent[3] - extent[1]) / 1000:.0f} km"
