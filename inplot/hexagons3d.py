"""The hexagon map in 3D: height = median price and colour = number of listings, or the other way round (swap).
Seen from the south, no perspective, so the same value has the same height anywhere on the map."""

import numpy as np
from matplotlib.collections import PolyCollection
from matplotlib.colors import LinearSegmentedColormap, to_hex, to_rgb

from inplot.language import tr

DEFAULTS = {"tilt": 0.62, "metres_per_usd": 9, "metres_per_listing": 5, "label_from": 50, "gap": 0.94,
            "lines": True, "line_usd": 10, "line_listings": 25, "price_on_all": True,
            "short_names": ["Colonia ", "Residencial "]}


NO_PRICE = "#cfcabd"


def settings(cfg: dict) -> dict:
    return {**DEFAULTS, **(cfg.get("hexagons_3d") or {})}


def every(h3: dict, swap: bool) -> float:
    """What one line on the columns is worth: USD, or listings when swapped. 0 = no lines."""
    v = float(h3["line_listings" if swap else "line_usd"]) if h3["lines"] else 0
    if v < 0:
        raise SystemExit("hexagons_3d.line_usd and line_listings must be above 0")
    return v


def top_y(cells, extent, h, h3, swap: bool) -> float:
    """Top of the drawing in metres, with room for the names: the axis and the size of the panel both use it."""
    c = cells[cells["n_listings"] > 0]
    v = c["n_listings"] if swap else c["median"].fillna(0)
    y = c.geometry.centroid.y * h3["tilt"] + v * h3["metres_per_listing" if swap else "metres_per_usd"]
    return max(extent[3] * h3["tilt"], y.max() + h["width_m"] + (extent[2] - extent[0]) * 0.05)


def _shade(c, f):
    return tuple(np.clip(np.array(to_rgb(c)) * f, 0, 1))


def price_colors(sc, soft: list[str], own_palette: bool) -> list[str]:
    """One colour per price class of the scale: the soft colours stretched to that number, or the chosen palette."""
    if own_palette:
        return sc.cols
    ramp = LinearSegmentedColormap.from_list("soft", soft)
    return [to_hex(ramp(x)) for x in np.linspace(0, 1, len(sc.cols))]


def panel_height(extent, top: float, h3: dict, width_in: float) -> float:
    """Inches the map needs, so there is no empty band around it. top: from top_y."""
    return (top - extent[1] * h3["tilt"]) / (extent[2] - extent[0]) * width_in + 0.6


def draw_map(ax, cells, extent, cols, h, h3, st, base, by_price=None):
    """by_price: a function price -> colour; then colour = price and height = listings.
    cells: hexagons with n_listings, median (missing = no price: flat) and neighborhood."""
    import matplotlib.patheffects as pe
    from inplot.hexagons import draw_city
    tilt, k = h3["tilt"], h3["metres_per_listing"] if by_price else h3["metres_per_usd"]
    draw_city(ax, base, h, tilt)
    cells = cells[cells["n_listings"] > 0].reset_index(drop=True)
    step = np.searchsorted(h["classes"], cells["n_listings"], side="right")
    price = (cells["n_listings"] if by_price else cells["median"].fillna(0)).to_numpy(float)      # the height
    line = every(h3, bool(by_price))
    thick = (extent[2] - extent[0]) * 0.00035
    ctr = np.array([(p.x, p.y) for p in cells.geometry.centroid])
    faces, colors = [], []
    for i in np.argsort(-ctr[:, 1], kind="stable"):           # far first, near last
        ring = np.array(cells.geometry.iloc[i].exterior.coords)[:-1]
        ring = ctr[i] + (ring - ctr[i]) * h3["gap"]
        base = ring * [1, tilt]
        z = price[i] * k
        if by_price:
            usd = cells["median"].iloc[i]
            c = NO_PRICE if np.isnan(usd) else by_price(usd)
        else:
            c = cols[step[i] - 1]
        if z > 0:
            for a in range(len(ring)):
                b = (a + 1) % len(ring)
                mid = (ring[a] + ring[b]) / 2 - ctr[i]
                if mid[1] < -1e-6 and abs(mid[0]) < abs(mid[1]) * 3:            # the two faces we can see
                    faces.append([base[a], base[b], base[b] + [0, z], base[a] + [0, z]])
                    colors.append(_shade(c, 0.89 if mid[0] < 0 else 0.79))
                    # lines counted from the ground, like floors; every second one is stronger
                    for m in range(1, int(price[i] / line) + 1 if line else 1):
                        t, strong = thick * (2 if m % 2 == 0 else 1), m % 2 == 0
                        if m * line * k + t < z:
                            up = m * line * k
                            faces.append([base[a] + [0, up - t], base[b] + [0, up - t], base[b] + [0, up + t], base[a] + [0, up + t]])
                            colors.append(_shade(c, 0.45 if strong else 0.62))
        faces.append(base + [0, z])
        colors.append(to_rgb(c))
    ax.add_collection(PolyCollection(faces, facecolors=colors, edgecolors=colors, linewidths=0.25, zorder=2))
    ax.set_xlim(extent[0], extent[2])
    ax.set_ylim(extent[1] * tilt, top_y(cells, extent, h, h3, bool(by_price)))
    ax.set_aspect("equal")
    ax.axis("off")

    fs = st["font_size"]
    halo = [pe.withStroke(linewidth=4, foreground=st["surface"])]
    has = cells[cells["median"].notna()]
    tallest = has.loc[has["n_listings" if by_price else "median"].idxmax(), "uid"] if len(has) else None
    big = has[(has["n_listings"] >= h3["label_from"]) | (has["uid"] == tallest)]      # the tallest one always has its name
    span = extent[2] - extent[0]
    names = []
    for uid, g in big.groupby("uid"):
        c = np.array([(p.x, p.y) for p in g.geometry.centroid])
        i = np.argmin(np.hypot(*(c - np.median(c, axis=0)).T))
        name, usd, n = g["neighborhood"].iloc[0], g["median"].iloc[0], int(g["n_listings"].iloc[0])
        for word in h3["short_names"]:
            name = name.removeprefix(word)
        text = f"{name}  {n} · ${usd:.0f}" if by_price else f"{name}  ${usd:.0f}"
        half = len(text) * fs * 0.9 * 0.33 / (st["width_in"] * 72 * 0.92) * span       # half the width of the text
        names.append((c[i][0], c[i][1] * tilt + (n if by_price else usd) * k, text, half))
    placed = _place_names(names, span)
    for (x, y, text, _), (u, up, _) in zip(names, placed):
        ax.plot([x, u], [y, up], color=st["text_primary"], lw=1, zorder=5)
        ax.plot(x, y, "o", ms=3.5, color=st["text_primary"], zorder=5)
        ax.text(u, up, text, ha="center", va="bottom", fontsize=fs * 0.9, fontweight="bold", color=st["text_primary"], path_effects=halo, zorder=6)
    if h3["price_on_all"]:                           # the others: only the price, where it fits
        small = has[~has["uid"].isin(big["uid"])]
        for uid, g in sorted(small.groupby("uid"), key=lambda v: -v[1]["n_listings"].iloc[0]):
            c = np.array([(p.x, p.y) for p in g.geometry.centroid])
            i = np.argmin(np.hypot(*(c - np.median(c, axis=0)).T))
            usd, n = g["median"].iloc[0], g["n_listings"].iloc[0]
            x, y = c[i][0], c[i][1] * tilt + (n if by_price else usd) * k
            half = (8 if by_price else 3) * fs * 0.8 * 0.33 / (st["width_in"] * 72 * 0.92) * span
            if any(abs(x - a) < half + o and b - span * 0.012 < y < b + span * 0.022 for a, b, o in placed):
                continue
            placed.append((x, y - span * 0.006, half))
            ax.text(x, y, f"{n:.0f} · ${usd:.0f}" if by_price else f"${usd:.0f}", ha="center", va="center", fontsize=fs * 0.8, color=st["text_primary"],
                    path_effects=[pe.withStroke(linewidth=3, foreground=st["surface"])], zorder=5.5)
    ax.set_ylim(top=max([ax.get_ylim()[1]] + [b + span * 0.03 for _, b, _o in placed]))
    _height_scale(ax, extent, h3, k, price.max(), 2 * line or (50 if by_price else 20), "" if by_price else "$", st, halo)


def _place_names(names, span):
    """A place above each point, so that no name covers another name, the point of another one, or the line of another one."""
    tall, step = span * 0.019, span * 0.004

    def cut(line, box):
        t = np.linspace(0, 1, 30)
        px, py = line[0] + (line[2] - line[0]) * t, line[1] + (line[3] - line[1]) * t
        return bool(((px > box[0]) & (px < box[2]) & (py > box[1]) & (py < box[3])).any())
    out, boxes, lines = {}, [], []
    for i in sorted(range(len(names)), key=lambda q: names[q][1]):
        x, y, _, half = names[i]
        points = [(names[q][0], names[q][1]) for q in range(len(names)) if q != i]
        tries = sorted(((u * half, v * step) for u in (0, -0.4, 0.4, -0.8, 0.8, -1.1, 1.1) for v in range(40)), key=lambda q: abs(q[0]) * 0.35 + q[1])
        for dx, dy in [*tries, (0, 0)]:                 # the last one: no clear place
            u, up = x + dx, y + span * 0.018 + dy
            box, line = (u - half - span * 0.003, up - span * 0.002, u + half + span * 0.003, up + tall), (x, y, u, up)
            if not (any(box[0] < b[2] and b[0] < box[2] and box[1] < b[3] and b[1] < box[3] for b in boxes)
                    or any(box[0] - step < a < box[2] + step and box[1] - step < b < box[3] + step for a, b in points)
                    or any(cut(q, box) for q in lines) or any(cut(line, b) for b in boxes)):
                break
        out[i] = (u, up, half)
        boxes.append(box)
        lines.append(line)
    return [out[i] for i in range(len(names))]


def _height_scale(ax, extent, h3, k, top, every, sign, st, halo):
    """A ruler (USD or listings) at the bottom left, in the same scale as the columns."""
    x = extent[0] + (extent[2] - extent[0]) * 0.025
    y = extent[1] * h3["tilt"] + (extent[3] - extent[1]) * h3["tilt"] * 0.05
    t, fs = (extent[2] - extent[0]) * 0.004, st["font_size"]
    marks = np.arange(0, np.ceil(top / every) * every + 1, every)
    kw = dict(color=st["text_primary"], lw=2, path_effects=halo, zorder=7, solid_capstyle="butt")
    ax.plot([x, x], [y, y + marks[-1] * k], **kw)
    ax.text(x - t, y + marks[-1] * k + (extent[2] - extent[0]) * 0.012, tr("Price per night, USD") if sign else tr("Number of listings"), va="bottom",
            fontsize=fs * 0.85, fontweight="bold", color=st["text_primary"], path_effects=halo, zorder=7)
    for m in marks:
        ax.plot([x - t, x + t], [y + m * k] * 2, **kw)
        ax.text(x + 2.2 * t, y + m * k, f"{sign}{m:.0f}", va="center", fontsize=fs * 0.85, color=st["text_primary"],
                path_effects=halo, zorder=7)
