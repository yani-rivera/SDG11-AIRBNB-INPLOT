"""Flat hexagon map with two readings in one colour: how many listings (light to dark) and the median price (hue).
Neighborhoods below min_listings are grey: their count is known, their price is withheld."""

import numpy as np
from matplotlib.patches import Rectangle

from inplot.hexagons import draw_city
from inplot.language import tr

# rows = price (low, middle, high); columns = listings (few, some, many)
DEFAULTS = {"listing_classes": [20, 100], "price_edges": [45, 60], "round_usd": 5, "label_from": None, "big_label_from": 50, "few": "#bfb9aa",
            "short_names": ["Colonia ", "Residencial "],
            "colors": [["#9edfd6", "#4fb0a8", "#0f6b69"],
                       ["#cfb4f0", "#9a75cf", "#55308f"],
                       ["#fcc58a", "#ec8a3c", "#a84a10"]]}


def settings(cfg: dict) -> dict:
    b = {**DEFAULTS, **(cfg.get("hexagons_bivariate") or {})}
    b["min_listings"] = cfg["min_listings"]
    b["label_from"] = b["label_from"] or b["min_listings"]      # every neighborhood with a price has its name
    k = [b["min_listings"], *b["listing_classes"]]
    if len(k) != 3 or k != sorted(set(k)):
        raise SystemExit(f"hexagons_bivariate.listing_classes needs two numbers going up, above min_listings: {k}")
    if [len(r) for r in b["colors"]] != [3, 3, 3]:
        raise SystemExit("hexagons_bivariate.colors needs 3 rows (price) of 3 colours (listings)")
    if b["price_edges"] is not None and (len(b["price_edges"]) != 2 or b["price_edges"][0] >= b["price_edges"][1]):
        raise SystemExit("hexagons_bivariate.price_edges needs two prices going up, e.g. [45, 55]")
    return b


def price_edges(medians, b: dict) -> list[float]:
    """The two prices that split the neighborhoods in three groups. From the config, or thirds rounded to round_usd."""
    if b["price_edges"] is not None:
        return [float(x) for x in b["price_edges"]]
    thirds = np.quantile(np.asarray(medians, float), [1 / 3, 2 / 3])
    for step in (b["round_usd"], 1):
        lo, hi = (float(np.round(x / step) * step) for x in thirds)
        if lo < hi:
            return [lo, hi]
    raise SystemExit("the prices are too similar for three groups; set hexagons_bivariate.price_edges")


def classes(n, usd, b: dict, edges) -> tuple[int, int] | None:
    """(price row, listings column), or None when there is no price. Whole dollars, as written on the map: $50 is never "under $50"."""
    if usd is None or np.isnan(usd) or n < b["min_listings"]:
        return None
    return int(np.searchsorted(edges, float(f"{usd:.0f}"), side="right")), int(np.searchsorted(b["listing_classes"], n, side="right"))


def names(edges, b: dict) -> tuple[list[str], list[str]]:
    lo, hi = edges
    a, c = b["listing_classes"]
    price = [tr("under ${a:g}").format(a=lo), tr("${a:g} to under ${b:g}").format(a=lo, b=hi), tr("${a:g} or more").format(a=hi)]
    return price, [f"{b['min_listings']}–{a - 1}", f"{a}–{c - 1}", tr("{n} or more").format(n=c)]


def class_columns(t, b: dict, edges):
    """The table with its two class columns, so the map can be made again from the CSV."""
    p, k = names(edges, b)
    c = [classes(n, usd, b, edges) for n, usd in zip(t["n_listings"], t["median"])]
    return t.assign(price_class=[p[x[0]] if x else "" for x in c], listings_class=[k[x[1]] if x else "" for x in c])


def draw_map(ax, cells, extent, b, edges, h, st, base):
    draw_city(ax, base, h)
    cells = cells[cells["n_listings"] > 0]
    cls = [classes(n, usd, b, edges) for n, usd in zip(cells["n_listings"], cells["median"])]
    cells.plot(ax=ax, color=[b["colors"][c[0]][c[1]] if c else b["few"] for c in cls], edgecolor=st["surface"],
               linewidth=0.7, zorder=2)
    priced = cells[[c is not None for c in cls]]     # a line around each neighborhood: two with the same colour are still two
    if len(priced):
        g = priced[["uid", "geometry"]].copy()
        g["geometry"] = g.geometry.buffer(0.5)
        g.dissolve("uid").boundary.plot(ax=ax, color=st["text_primary"], linewidth=1.3, zorder=2.5)
    ax.set_xlim(extent[0], extent[2])
    ax.set_ylim(extent[1], extent[3])
    ax.set_aspect("equal")
    ax.axis("off")
    _labels(ax, cells, extent, b, st)


def _labels(ax, cells, extent, b, st):
    import matplotlib.patheffects as pe
    fs, W, H = st["font_size"] * 0.85, extent[2] - extent[0], extent[3] - extent[1]
    halo = [pe.withStroke(linewidth=4, foreground=st["surface"])]
    ax.apply_aspect()
    ax.figure.canvas.draw()
    k = W / ax.get_window_extent().width             # metres per pixel
    todo = []
    for _, g in cells[(cells["n_listings"] >= b["label_from"]) & cells["median"].notna()].groupby("uid"):
        c = np.array([(p.x, p.y) for p in g.geometry.centroid])
        i = np.argmin(np.hypot(*(c - np.median(c, axis=0)).T))
        name = g["neighborhood"].iloc[0]
        for word in b["short_names"]:
            name = name.removeprefix(word)
        name = name[:1].upper() + name[1:]
        todo.append((int(g["n_listings"].iloc[0]), c[i][0], c[i][1], c, f"{name}\n{int(g['n_listings'].iloc[0]):,} · ${g['median'].iloc[0]:.0f}"))
    placed, lines = [], []
    every = np.array([(p.x, p.y) for p in cells.geometry.centroid])
    for n, x, y, mine, text in sorted(todo, key=lambda v: (-v[0], v[1])):      # the largest first: they get the best place
        top, big = y, n >= b["big_label_from"]
        t = ax.text(x, top, text, ha="center", va="bottom", fontsize=fs if big else fs * 0.74, fontweight="bold", color=st["text_primary"],
                    linespacing=1.15, path_effects=halo, zorder=6)
        r = t.get_window_extent()
        w, tall = r.width * k / 2 + W * 0.004, r.height * k + H * 0.004
        x_t = min(max(x, extent[0] + w), extent[2] - w)
        free = lambda u, v: v + tall < extent[3] and extent[0] + w <= u <= extent[2] - w and all(  # noqa: E731
            abs(u - a) >= w + ow or v >= o + ot or o >= v + tall for a, o, ow, ot in placed)
        # the nearest free place, first just above the neighborhood
        def hides(s, dots):                          # share of these hexagons under the text
            return ((abs(dots[:, 0] - s[0]) < w) & (dots[:, 1] > s[1] - H * 0.004) & (dots[:, 1] < s[1] + tall)).sum()

        def side(u, v):
            """Where the line meets the text."""
            return (u - np.sign(u - x) * w, min(max(y, v), v + tall)) if abs(u - x) > w else (u, v if v > y else v + tall)

        def crossed(u, v):                           # lines over other names, and names over other lines
            q = np.linspace(0, 1, 25)[:, None] * (np.array(side(u, v)) - (x, y)) + (x, y)
            over = sum(((abs(q[:, 0] - a) < ow) & (q[:, 1] > o) & (q[:, 1] < o + ot)).any() for a, o, ow, ot in placed)
            return over + sum(((abs(l[:, 0] - u) < w) & (l[:, 1] > v) & (l[:, 1] < v + tall)).any() for l in lines)

        spots = sorted(((u, v) for u in x_t + np.linspace(-2.6, 2.6, 21) * w for v in top + H * 0.012 + np.linspace(-0.2, 0.2, 41) * H
                        if free(u, v)), key=lambda s: np.hypot(s[0] - x_t, s[1] - top - H * 0.012) + H * (0.3 * hides(s, mine) / len(mine) + 0.012 * hides(s, every) + 0.1 * crossed(*s)))
        u, v = spots[0] if spots else (x_t, top)
        placed.append((u, v, w, tall))
        t.set_position((u, v))
        ex, ey = side(u, v)
        lines.append(np.linspace(0, 1, 25)[:, None] * (np.array([ex, ey]) - (x, y)) + (x, y))
        ax.plot([x, ex], [y, ey], color=st["text_primary"], lw=1.1 if big else 0.8, zorder=5)
        ax.plot(x, y, "o", ms=4 if big else 3, color=st["text_primary"], zorder=5)


def draw_legend(fig, rect, b, edges, h, st, label_none, across=None):
    """A 3 x 3 square: to the right more listings, upwards a higher price."""
    fs = st["font_size"] * 0.9
    ax = fig.add_axes(rect)
    ax.axis("off")
    W, H = rect[2] * fig.get_figwidth(), rect[3] * fig.get_figheight()          # inches
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    price, count = names(edges, b)
    cw, ch, x0, y0 = (0.95, 0.36, 2.05, 0.62) if across else (1.15, 0.36, W * 0.36, 0.62)       # across: a narrower place
    kw = dict(fontsize=fs, color=st["text_primary"], va="center")
    for i in range(3):
        for j in range(3):
            ax.add_patch(Rectangle(
                (x0 + j * cw, y0 + i * ch), cw, ch, fc=b["colors"][i][j], ec=st["surface"], lw=1.5))
        ax.text(x0 - 0.12, y0 + (i + 0.5) * ch, price[i], ha="right", **kw)
        ax.text(x0 + (i + 0.5) * cw, y0 - 0.17, count[i], ha="center", **kw)
    ax.text(x0 + 1.5 * cw, y0 - 0.45, (across or tr("Listings in the neighborhood")) + " →", ha="center", **{**kw, "fontweight": "bold"})
    ax.text(0 if across else x0 - 0.12, y0 + 3 * ch + 0.2, tr("Median price per night, USD") + " ↑", ha="left" if across else "right", **{**kw, "fontweight": "bold"})
    x1 = x0 + 3 * cw + (0.4 if across else 0.6)
    for i, (c, name) in enumerate([(b["few"], tr("fewer than {n} listings: no price").format(n=b["min_listings"])), (h["city"], label_none)]):
        ax.add_patch(Rectangle(
            (x1, y0 + (1.55 - i) * ch), 0.42, 0.26, fc=c, ec="none"))
        ax.text(x1 + 0.55, y0 + (1.55 - i) * ch + 0.13, name, ha="left", **kw)
