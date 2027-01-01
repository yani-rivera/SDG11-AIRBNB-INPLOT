"""Draw the story poster: the city runs off the page, one hexagon per neighborhood, a column of text and boxes."""

import math
import textwrap

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.patheffects as pe  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import to_rgb  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

from inplot.palettes.chart_style import contrast  # noqa: E402
from inplot import locator as L_  # noqa: E402
from inplot import price_rows as R_  # noqa: E402
from inplot import story_names as N  # noqa: E402
from inplot.language import tr  # noqa: E402
from inplot.poster_map import draw_layer, spread  # noqa: E402
from inplot.price_rows import ink  # noqa: E402
from inplot.story import short  # noqa: E402
from inplot.signature import draw_logo  # noqa: E402

LEFT, BOX_W = 7.7, 4.0                               # inches: text column, story boxes
MARGIN = 0.8


def hexagon(ax, x, y, d, **k):
    """x, y in inches from the top left; d = width in points."""
    a = np.radians(np.arange(30, 390, 60))
    r = d / 72 / math.sqrt(3)
    ax.fill(x + r * np.cos(a), y + r * np.sin(a), **{"lw": 1.2, **k})


def crosses(p, q, a, b):
    def side(o, u, v):
        return (u[0] - o[0]) * (v[1] - o[1]) - (u[1] - o[1]) * (v[0] - o[0])
    return side(p, q, a) * side(p, q, b) < 0 and side(a, b, p) * side(a, b, q) < 0


def route(starts, uid, spots, names, boxes, done, area):
    """The clearest way from a box to its hexagon, straight or with one bend: it avoids the other hexagons, the names, the
    boxes and the lines already drawn. Returns the points of the line."""
    hx, hy, d = spots[uid]
    r = d / 144
    circles = np.array([(x, y, e / 144 + 0.06) for u, (x, y, e) in spots.items() if u != uid]).reshape(-1, 3)
    rects = np.array([*names, *boxes]).reshape(-1, 4)

    old = np.array([(x, y) for line in done for a, b in zip(line, line[1:]) for x, y in np.linspace(a, b, 60)]).reshape(-1, 2)

    def cost(path):
        total = 0.0
        for a, b in zip(path, path[1:]):
            n = max(int(np.hypot(b[0] - a[0], b[1] - a[1]) / 0.05), 2)
            p = np.array(a) + np.linspace(0, 1, n)[:, None] * (np.array(b) - a)
            if len(circles):
                hit = np.hypot(p[:, None, 0] - circles[None, :, 0], p[:, None, 1] - circles[None, :, 1]) < circles[None, :, 2]
                total += hit.any(1).sum() + 20 * hit.any(0).sum()
            if len(rects):
                hit = (p[:, None, 0] > rects[:, 0]) & (p[:, None, 0] < rects[:, 2]) & (p[:, None, 1] > rects[:, 1]) & (p[:, None, 1] < rects[:, 3])
                total += hit.any(1).sum() + 20 * hit.any(0).sum()
            if len(old):                             # two lines that touch look like one
                total += 15 * (np.hypot(p[:, None, 0] - old[None, :, 0], p[:, None, 1] - old[None, :, 1]) < 0.22).any(1).sum()
            total += 60 * sum(crosses(a, b, u, v) for line in done for u, v in zip(line, line[1:]))
            total += 4 * np.hypot(b[0] - a[0], b[1] - a[1])      # short and straight, unless it would cover something
        return total + 8 * (len(path) - 2)

    def end(p):
        v = np.array(p) - (hx, hy)
        return tuple(np.array([hx, hy]) + v / max(np.hypot(*v), 1e-6) * (r + 0.04))      # on the edge, clear of the price
    paths = [[a, end(a)] for a in starts]
    x0, y0, x1, y1 = area
    paths += [[a, (x, y), end((x, y))] for a in starts for x in np.arange(x0, x1, 0.4) for y in np.arange(y0, y1, 0.4)
              if np.hypot(x - hx, y - hy) > r + 0.25]
    return min(paths, key=cost)


def place_boxes(boxes, spots, W, H, st):
    """Position of each box: a column at the right edge; "at": "bottom left" or "top left" puts it beside the text column."""
    fs = st["font_size"]
    per = int((BOX_W - 0.5) * 72 / (fs * 0.92 * 0.53))
    for b in boxes:
        b["lines"] = textwrap.wrap(b["text"].replace(": $", ":\u00a0$"), per)      # the price stays with its words
        b["h"] = 1.15 + len(b["lines"]) * fs * 0.92 * 1.4 / 72
        b["x"] = W - MARGIN - BOX_W if b["at"] == "right" else MARGIN + LEFT + 1.5
    low, high = H - 2.75, 1.0
    for b in boxes:
        if b["at"] == "bottom left":
            low -= b["h"]
            b["y"], low = low, low - 0.3
        elif b["at"] == "top left":
            b["y"], high = high, high + b["h"] + 0.3
    order = sorted((b for b in boxes if b["at"] == "right"), key=lambda b: spots[b["uid"]][1])
    top, bottom = 1.0, H - 1.9
    gap = 0.35

    def stack():
        """Each text beside its hexagon, as near as the others let it."""
        y = top
        for b in order:
            b["y"] = max(spots[b["uid"]][1] - b["h"] / 2, y)
            y = b["y"] + b["h"] + gap
        y = bottom
        for b in reversed(order):
            b["y"] = max(min(b["y"], y - b["h"]), top)
            y = b["y"] - gap
    stack()
    x = W - MARGIN - BOX_W
    for _ in range(10):                              # an order without crossing lines
        swapped = False
        for i in range(len(order)):
            for j in range(i + 1, len(order)):
                p, q = order[i], order[j]
                if crosses((x, p["y"] + p["h"] / 2), spots[p["uid"]][:2], (x, q["y"] + q["h"] / 2), spots[q["uid"]][:2]):
                    order[i], order[j] = q, p
                    stack()
                    swapped = True
        if not swapped:
            break


def draw_boxes(ax, boxes, spots, names, W, H, st, soft, border=False):
    """The texts, with or without a border, each with a line that ends in a dot on its hexagon. names: rectangles of the names on the map."""
    fs = st["font_size"]
    rects = [(b["x"] - 0.1, b["y"] - 0.1, b["x"] + BOX_W + 0.1, b["y"] + b["h"] + 0.1) for b in boxes]
    area, done = (MARGIN + LEFT + 1.2, 0.8, W - MARGIN - BOX_W - 0.2, H - 2.2), []
    for i, b in enumerate(boxes):
        x, y, h = b["x"], b["y"], b["h"]
        starts = [(x, y + h / 2)] if b["at"] == "right" else [(x + BOX_W, y + h / 2), (x + BOX_W / 2, y), (x + BOX_W / 2, y + h), (x + 0.6, y)]
        line = route(starts, b["uid"], spots, names, rects[:i] + rects[i + 1:] + [(x + 0.05, y + 0.05, x + BOX_W - 0.05, y + h - 0.05)], done, area)
        done.append(line)
        ax.plot(*zip(*line), color=st["text_primary"], lw=1.2, zorder=6, solid_joinstyle="round",      # in front, with a light edge
                path_effects=[pe.withStroke(linewidth=4.5, foreground=st["surface"])])
        ax.plot(*line[-1], "o", ms=9, mfc=st["surface"], mec=st["text_primary"], mew=2, zorder=9)      # hollow: the small black dots are something else
        halo = [] if border else [pe.withStroke(linewidth=5, foreground=st["surface"])]     # the streets never cut the letters
        if border:
            ax.add_patch(Rectangle((x, y), BOX_W, h, fc=st["surface"], ec=soft, lw=1.4, alpha=0.95, zorder=7))
        ax.text(x + 0.25, y + 0.24, b["kicker"].upper(), va="top", fontsize=fs * 0.78, fontweight="bold", color=soft, path_effects=halo, zorder=8)
        ax.text(x + 0.25, y + 0.5, b["name"], va="top", fontsize=fs * 1.2, fontweight="bold", color=st["text_primary"], path_effects=halo, zorder=8)
        ax.text(x + 0.25, y + 0.9, "\n".join(b["lines"]), va="top", fontsize=fs * 0.92, color=st["text_secondary"],
                linespacing=1.4, path_effects=halo, zorder=8)


def draw_graph(ax, listings, rows, city, colour, whis, st, unit, up_to):
    fs = st["font_size"]
    data = [(city, listings["price"], st["outline"])] + [
        (r.short, listings.loc[listings["uid"] == r.uid, "price"], colour(r.median)) for r in rows.itertuples()]
    R_.draw(ax, [(v, c) for _, v, c in data], st, whis, up_to, size=fs * 0.82, median_line=2.6)
    ax.axvline(listings["price"].median(), color=st["text_secondary"], lw=1.1, ls=(0, (4, 4)), zorder=0)
    ax.set_yticks(range(len(data)), [f"{n}  (n={len(v):,})" for n, v, _ in data], color=st["text_primary"],
                  fontsize=fs * min(0.86, 0.86 * 16 / len(data)))
    ax.set_ylim(len(data) - 0.4, -0.6)
    ax.set_xlabel(unit, fontsize=fs * 0.82, color=st["text_secondary"], labelpad=4)
    ax.grid(axis="x", color=st["grid"], lw=1)
    ax.set_axisbelow(True)
    ax.set_facecolor("none")
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0)
    ax.tick_params(axis="x", labelsize=fs * 0.82, colors=st["text_secondary"])


def draw(polys, m, listings, extent, layers, sc, colours, boxes, info, cfg, pcfg):
    """m: neighborhoods with a price; sc: price classes; colours: one per class."""
    st, lab, fs = pcfg["style"], cfg["labels"], pcfg["style"]["font_size"]
    plt.rcParams.update({"font.family": "sans-serif", "text.parse_math": False})
    W, H = cfg["size_in"]
    fig = plt.figure(figsize=(W, H), facecolor=st["surface"])

    def colour(v):
        return colours[sc.cols.index(sc.color(v))] if len(set(sc.cols)) == len(sc.cols) else sc.color(v)

    # the map fills the page; the neighborhoods stay in the clear part, between the column and the boxes
    cx0, cx1, cy0, cy1 = MARGIN + LEFT + 0.9, W - MARGIN - (BOX_W + 0.5 if boxes else 0), 0.9, H - 1.9
    k = max((extent[2] - extent[0]) / (cx1 - cx0), (extent[3] - extent[1]) / (cy1 - cy0))      # metres per inch
    ox, oy = (extent[0] + extent[2]) / 2 - (cx0 + cx1) / 2 * k, (extent[1] + extent[3]) / 2 + (cy0 + cy1) / 2 * k
    bg = fig.add_axes([0, 0, 1, 1])
    bg.add_patch(Rectangle((ox, oy - H * k), W * k, H * k, fc=st["no_data"], lw=0, zorder=0))      # also past the last neighborhood of the city
    polys.plot(ax=bg, color=st["no_data"], linewidth=0, zorder=1)
    for spec, g in layers:
        draw_layer(bg, g, spec, st, fs)
    bg.set_xlim(ox, ox + W * k)
    bg.set_ylim(oy - H * k, oy)
    bg.set_aspect("auto")
    bg.axis("off")
    ax = fig.add_axes([0, 0, 1, 1])                 # everything else, in inches from the top left
    ax.set_xlim(0, W)
    ax.set_ylim(H, 0)
    ax.axis("off")
    fade = np.zeros((1, 256, 4))
    fade[..., :3] = to_rgb(st["surface"])
    f0, f1 = MARGIN + LEFT + 0.1, MARGIN + LEFT + 2.0
    fade[0, :, 3] = 1 - np.clip((np.linspace(0, f1, 256) - f0) / (f1 - f0), 0, 1)
    ax.imshow(fade, extent=(0, f1, H, 0), aspect="auto", zorder=2, interpolation="bilinear")
    low = np.zeros((256, 1, 4))
    low[..., :3] = to_rgb(st["surface"])
    low[:, 0, 3] = np.clip(np.linspace(0, 2.2, 256), 0, 1)
    ax.imshow(low, extent=(0, W, H, H - 1.9), aspect="auto", zorder=2, interpolation="bilinear")
    ax.set_xlim(0, W)
    ax.set_ylim(H, 0)

    # one hexagon per neighborhood: area = listings
    m = m.sort_values("n_listings", ascending=False)
    big, small = cfg["largest_hexagon_pt"], fs * 0.95
    top_n = int(m["n_listings"].max())

    def size(n):
        return max(big * math.sqrt(n / top_n), small)
    p = m.geometry.representative_point()
    at = np.c_[(p.x - ox) / k, (oy - p.y) / k]
    sizes = [size(n) for n in m["n_listings"]]
    pos = spread(at * 72, [d * 1.1 for d in sizes]) / 72
    spots, named, moved, nameless = {}, [], 0, 0
    boxed, must = {b["uid"] for b in boxes}, set()
    graph = m[m["n_listings"] >= cfg["graph_from"]]
    must |= set(graph["uid"])                        # every row of the graph can be found on the map
    for (x0, y0), (x, y), d, r in zip(at, pos, sizes, m.itertuples()):
        c = colour(r.median)
        if np.hypot(x - x0, y - y0) > d / 144:
            ax.plot([x0, x], [y0, y], color=st["text_primary"], lw=1, zorder=4)
            ax.plot(x0, y0, "o", ms=3.5, color=st["text_primary"], zorder=4)
            moved += 1
        hexagon(ax, x, y, d, fc=c, ec=st["surface"], zorder=5)
        if getattr(r, "position", "exact") == "approximate":
            hexagon(ax, x, y, d, fc="none", ec=st["text_primary"], lw=1.3, ls=(0, (3, 2)), zorder=5.2)
        inside = d > fs * 2.2
        if inside:
            ax.text(x, y, f"${r.median:.0f}", ha="center", va="center_baseline", fontsize=min(fs * 1.05, d * 0.3), fontweight="bold",
                    color=ink(c, st), zorder=8)
        spots[r.uid] = (x, y, d)
        if r.uid in boxed:                           # its name is in its text
            continue
        nameless += r.n_listings < cfg["name_from"] and r.uid not in must
        if r.n_listings >= cfg["name_from"] or r.uid in must:
            named.append((x, y, d, short(r.neighborhood, cfg["short_names"]) + ("" if inside else f"  ${r.median:.0f}")))
    halo = [pe.withStroke(linewidth=4, foreground=st["surface"])]
    place_boxes(boxes, spots, W, H, st)
    taken = [(b["x"], b["y"], b["x"] + BOX_W, b["y"] + b["h"]) for b in boxes]
    rects = []
    for x, y, name, line, rect in N.place(named, list(spots.values()), fs * 0.9, (cx0 - 0.5, 0.5, cx1 + 0.3, H - 2.6), taken):
        if line:                                     # no free place beside the hexagon
            ax.plot(*zip(*line), color=st["text_primary"], lw=1, zorder=7, path_effects=halo)
        rects.append(rect)
        ax.text(x, y, name, ha="center", va="center", fontsize=fs * 0.9, fontweight="bold", color=st["text_primary"], path_effects=halo, zorder=8)
    accent = min(colours, key=lambda c: contrast(c, "#000000"))
    draw_boxes(ax, boxes, spots, rects, W, H, st, accent, cfg.get("box_border", False))

    # the text column
    X, y = MARGIN, 0.75
    fit = fs * 2.6
    title = textwrap.wrap(lab["title"], 22)
    t = ax.text(X, y, "\n".join(title), va="top", fontsize=fit, fontweight="bold", color=st["text_primary"], linespacing=1.15, zorder=8)
    wide = t.get_window_extent(fig.canvas.get_renderer()).width / fig.dpi
    fit *= min(1, LEFT / wide)
    t.set_fontsize(fit)
    y += len(title) * fit * 1.38 / 72 + 0.12
    sub = textwrap.wrap(lab["subtitle"].format(period=info["period"]), int(LEFT * 72 / (fs * 1.12 * 0.55)))
    ax.text(X, y, "\n".join(sub), va="top", fontsize=fs * 1.12, color=accent, fontweight="bold", linespacing=1.3, zorder=8)
    y += len(sub) * fs * 1.12 * 1.45 / 72 + 0.35

    head = dict(va="top", fontsize=fs * 0.84, fontweight="bold", color=st["text_secondary"], zorder=8)
    ax.text(X, y, lab["colour"], **head)
    for i, (c, name) in enumerate(zip(colours, sc.names())):
        hexagon(ax, X + 0.17, y + 0.52 + i * 0.36, fs * 1.5, fc=c, ec="none", zorder=8)
        ax.text(X + 0.42, y + 0.52 + i * 0.36, name, va="center", fontsize=fs * 0.86, color=st["text_primary"], zorder=8)
    ax.text(X + 1.95, y, lab["size"], **head)
    yy = y + 0.32
    for n in sorted({top_n, max(round(top_n / 4), pcfg["min_listings"]), pcfg["min_listings"]}, reverse=True):
        d = size(n)
        yy += d / 144 * 1.16
        hexagon(ax, X + 1.95 + big / 144, yy, d, fc="none", ec=st["text_primary"], zorder=8)
        ax.text(X + 2.05 + big / 72, yy, f"{n}", va="center", fontsize=fs * 0.86, color=st["text_primary"], zorder=8)
        yy += d / 144 * 1.16 + 0.1
    legend_h = max(0.52 + len(colours) * 0.36, yy - y)
    loc = L_.settings(pcfg)
    if loc["show"]:
        ax.text(X + 4.3, y, lab["locator"], **head)
        lh = 2.35
        la = fig.add_axes([(X + 4.3) / W, 1 - (y + 0.28 + lh) / H, (LEFT - 4.3) / W, lh / H], zorder=9)
        L_.draw(la, info["city"], extent, [(q.x, q.y) for q in p], loc, st)
        la.set_anchor("NW")
        legend_h = max(legend_h, lh + 0.3)
    y += legend_h + 0.4

    rows = m[m["n_listings"] >= cfg["graph_from"]].sort_values("median", ascending=False)
    rows = rows.assign(short=[short(n, cfg["short_names"]) for n in rows["neighborhood"]])
    fill = {"places": len(m), "min_n": pcfg["min_listings"], "apartments": f"{int(m['n_listings'].sum()):,}", "graph_from": cfg["graph_from"],
            "whis": pcfg["whisker_iqr"], "off": f"{info['off']:,}", "no_place": info.get("no_place", 0),
            "named": min(cfg["name_from"], cfg["graph_from"]),
            "few": len(listings) - info["off"] - info.get("no_place", 0) - int(m["n_listings"].sum())}
    extra = [lab["moved"] if moved else "", lab["no_place"].format(**fill) if fill["no_place"] else "", lab["few"].format(**fill) if fill["few"] else "",
             lab["points"].format(n=pcfg.get("points_up_to", R_.UP_TO)) if (rows["n_listings"] <= pcfg.get("points_up_to", R_.UP_TO)).any() else "", info.get("more", "")]
    foot = [" ".join([lab["limits"].format(**fill), *(x for x in extra if x)]), " ".join(info["sources"]), f"{tr('How to cite')}: {info['cite']}"]
    per = int((W - 2 * X - 5) * 72 / (fs * 0.72 * 0.52))
    foot = ax.text(X, H - 0.4, "\n".join("\n".join(textwrap.wrap(s, per)) for s in foot), va="bottom", fontsize=fs * 0.72, color=st["text_secondary"],
                   linespacing=1.4, zorder=8)
    foot_h = foot.get_window_extent(fig.canvas.get_renderer()).height / fig.dpi
    rule = min(H - 1.5, H - 0.4 - foot_h - 0.12)      # the line goes above the small text, however long it is
    end = textwrap.wrap(lab["conclusion"].format(**fill) + (" " + lab["named"].format(**fill) if nameless else ""), int(LEFT * 72 / (fs * 1.02 * 0.53)))
    end_h = len(end) * fs * 1.02 * 1.45 / 72
    note = textwrap.wrap(lab["graph_note"].format(**fill), int(LEFT * 72 / (fs * 0.76 * 0.52)))
    ax.text(X, y, lab["graph"], va="top", fontsize=fs * 1.2, fontweight="bold", color=st["text_primary"], zorder=8)
    ax.text(X, y + 0.36, "\n".join(note), va="top", fontsize=fs * 0.76, color=st["text_secondary"], linespacing=1.4, zorder=8)
    y += 0.36 + len(note) * fs * 0.76 * 1.45 / 72 + 0.1
    gh = rule - 0.25 - end_h - 0.75 - y
    draw_graph(fig.add_axes([(X + 2.75) / W, 1 - (y + gh) / H, (LEFT - 2.8) / W, gh / H], zorder=9), listings, rows, lab["city"], colour,
               pcfg["whisker_iqr"], st, pcfg["labels"].get("usd_axis", "USD per night"), pcfg.get("points_up_to", R_.UP_TO))
    ax.text(X, rule - 0.22, "\n".join(end), va="bottom", fontsize=fs * 1.02, color=st["text_primary"], linespacing=1.4, zorder=8)

    ax.plot([X, W - X], [rule] * 2, color=st["outline"], lw=1.2, zorder=8)
    sig = pcfg["signature"]
    ax.text(W - X, H - 0.4, f"{tr('Map')}: {sig['author']} · ORCID {sig['orcid']}", ha="right", va="bottom", fontsize=fs * 0.75,
            color=st["text_secondary"], zorder=8)
    # scale and north, above the footer
    km = next(v for v in (5000, 2000, 1000, 500) if v / k < 2.6)
    sx, sy = cx0 + 0.9, rule - 0.35
    ax.plot([sx, sx + km / k], [sy, sy], color=st["text_primary"], lw=2.4, zorder=8, solid_capstyle="butt", path_effects=halo)
    ax.text(sx + km / k + 0.12, sy, f"{km / 1000:g} km", va="center", fontsize=fs * 0.82, color=st["text_primary"], path_effects=halo, zorder=8)
    ax.annotate("", (sx - 0.3, sy - 0.32), (sx - 0.3, sy + 0.1), arrowprops=dict(arrowstyle="-|>", color=st["text_primary"], lw=1.4), zorder=8)
    ax.text(sx - 0.3, sy - 0.36, "N", ha="center", va="bottom", fontsize=fs * 0.76, fontweight="bold", color=st["text_primary"], path_effects=halo, zorder=8)
    draw_logo(fig, info.get("logo"), MARGIN)
    return fig
