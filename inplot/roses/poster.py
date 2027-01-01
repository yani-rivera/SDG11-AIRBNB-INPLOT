"""Draw the poster of one building: the wheel, a small map of its streets, and the table of groups."""
import math

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager
from matplotlib.collections import LineCollection
from shapely.geometry import box

from inplot.downstairs.poster import GREY, HALO, INK, WIDTHS, draw_foot, reached, xy
from inplot.language import tr

from . import count, wheel

W, LEFT, RIGHT = 16, .7, 15.3                        # inches, the same page as What's Downstairs
MAP, ROW, HEAD, FOOT = 6.2, .44, 2.3, 3.75


def use_font(names) -> str:
    have = {f.name for f in font_manager.fontManager.ttflist}
    font = next((f for f in names if f in have), "DejaVu Sans")
    plt.rcParams.update({"font.family": font, "text.parse_math": False})      # a $ is a dollar, not a formula
    return font


def width(t) -> float:
    return t.get_window_extent(t.figure.canvas.get_renderer()).width / t.figure.dpi


def fit(ax, x, y, text, width, size, smallest=8, **kw):
    """The text, smaller if it does not fit in this width (inches)."""
    t = ax.text(x, y, text, fontsize=size, **kw)
    r = ax.figure.canvas.get_renderer()
    while t.get_window_extent(r).width / ax.figure.dpi > width and size > smallest:
        size -= .5
        t.set_fontsize(size)
    return t


def draw_wheel(ax, cfg, rose, best, levels, words, x, y):
    top = cfg["page"]["wheel_in"] / 2
    radius = top * math.sqrt(rose["tree"]["n"] / best["tree"]["n"])      # area = places, the same scale in every poster
    if radius < top * .97:
        ax.add_patch(plt.Circle((x, y), top, fill=False, ec="#b9b5aa", lw=1.1, ls=(0, (2, 4)), zorder=1))
    pieces = wheel.slices(rose["tree"], cfg["groups"], levels, cfg)
    wheel.draw(ax, pieces, x, y, radius, cfg["background"])
    points = wheel.anchors(pieces, x, y, radius)
    for right in (True, False):
        side = [p for p in points if p[3] == right]
        side = side if right else side[::-1]        # from top to bottom, in the order of the slices: the lines never cross
        heights = wheel.spread([p[5] for p in side], .62, y - top + .1, y + top - .1)
        s, column = (1, x + top + .25) if right else (-1, x - top - .25)
        for (g, px, py, _, rx, ry), h in zip(side, heights):
            ax.plot([px, rx, column - .12 * s, column], [py, ry, h, h], c="#8d897e", lw=.9, zorder=3)
            room = (RIGHT - column - .1) if right else (column - LEFT - .1)
            ha = "left" if right else "right"
            fit(ax, column + .1 * s, h + .03, words.group(g), room, 13, ha=ha, va="bottom", color=INK, zorder=9, path_effects=HALO)
            ax.text(column + .1 * s, h - .02, f"{rose['tree']['kids'][g]['n']:,}", fontsize=13, fontweight="bold", ha=ha, va="top",
                    color=cfg["groups"][g]["color"], zorder=9, path_effects=HALO)


def draw_map(ax, cfg, dcfg, net, rose, marks):
    c, shape = rose["point"], rose["shape"]
    if cfg["mode"] == "neighborhood":
        c = box(*shape.bounds).centroid
    r = cfg["reach_m"] + 70 if cfg.get("reach_m") else (35 if cfg["mode"] == "inside" else 60) + max(abs(v - w) for v, w in zip(shape.bounds, (c.x, c.y, c.x, c.y)))
    ax.set(xlim=(c.x - r, c.x + r), ylim=(c.y - r, c.y + r), xticks=[], yticks=[], facecolor=dcfg["poster"]["map_background"])
    for s in ax.spines.values():
        s.set_visible(False)
    near = net.streets.cx[c.x - r:c.x + r, c.y - r:c.y + r]
    ax.add_collection(LineCollection([xy(l) for l in near.geometry], colors="#d5d1c6", zorder=1,
                                     linewidths=[1.6 * WIDTHS.get(str(k).split("_")[0], .7) for k in near.c]))
    if rose["done"]:
        ax.add_collection(LineCollection(reached(net, [rose["done"]], cfg["reach_m"]), colors=dcfg["poster"]["reach_colors"][1], linewidths=4,
                                         capstyle="round", zorder=2))
    if shape is not None:
        for part in getattr(shape, "geoms", [shape]):
            ax.add_patch(plt.Polygon(xy(part.exterior), fc=dcfg["poster"]["reach_colors"][1], ec=INK, lw=1.6, alpha=.35 if cfg["mode"] == "neighborhood" else .8, zorder=3))
    p = rose["places"]
    ax.scatter(p.geometry.x, p.geometry.y, s=75 if cfg["mode"] == "inside" else 30, c=[cfg["groups"][k[0]]["color"] for k in p.path], lw=.7,
               ec=[INK if w and cfg["mode"] == "building" else "white" for w in p.in_it], zorder=5)
    if shape is None:
        ax.scatter(c.x, c.y, marker="s", s=190, c=INK, ec="white", lw=2, zorder=8)
    for m in marks.itertuples():
        if abs(m.geometry.x - c.x) < r * .9 and abs(m.geometry.y - c.y) < r * .9:
            ax.scatter(m.geometry.x, m.geometry.y, marker="*", s=300, c="white", ec=INK, lw=1.5, zorder=8)
            ax.annotate(m.label, (m.geometry.x, m.geometry.y), (0, 11), textcoords="offset points", ha="center", fontsize=11.5, color=INK, zorder=9, path_effects=HALO)
    bar = 200 if cfg.get("reach_m") else next((b for b in (500, 200, 100, 50, 20) if b < r * .6), 20)
    x1, y0 = c.x + r * .9, c.y - r * .915
    ax.plot([x1 - bar, x1], [y0, y0], c=INK, lw=2.5, zorder=9)
    ax.text(x1 - bar / 2, y0 + r * .03, f"{bar} m", ha="center", fontsize=11, color=INK, zorder=9, path_effects=HALO)


def draw_table(ax, cfg, rose, words, x, top):
    both, home = cfg["mode"] == "building" and rose.get("known", True), count.by_group(rose)
    title = tr("In the building and nearby") if both else tr("What is within reach") if cfg["mode"] in ("around", "building") else tr("What is inside")
    if both:
        for at, word in ((3.35, tr("inside")), (4.15, tr("nearby"))):
            ax.text(x + at, top - .24, word, fontsize=10.5, ha="right", color=GREY)
    ax.text(x, top, title, fontsize=17, fontweight="bold", color=INK)
    y = top - .5
    for g, node in sorted(rose["tree"]["kids"].items(), key=lambda k: -k[1]["n"]):
        ax.add_patch(plt.Rectangle((x, y - .04), .17, .17, fc=cfg["groups"][g]["color"], lw=0))
        fit(ax, x + .3, y, words.group(g), 2.5, 12.5, fontweight="bold", color=INK)
        if both:
            i = home.get(g, 0)
            ax.text(x + 3.35, y, f"{i:,}", fontsize=13, fontweight="bold", ha="right", color=INK if i else "#b9b5aa")
            ax.text(x + 4.15, y, f"{node['n'] - i:,}", fontsize=13, ha="right", color=INK if node["n"] > i else "#b9b5aa")
        else:
            ax.text(x + 3.4, y, f"{node['n']:,}", fontsize=13, fontweight="bold", ha="right", color=INK)
        after = 4.4 if both else 3.6
        names = [f"{words.category(k)} {n}" for k, n in count.commonest(rose["places"], g, cfg["page"]["examples"])]
        while names:                                  # fewer names, before the letters get too small
            t = fit(ax, x + after, y, " · ".join(names), RIGHT - x - after, 11, smallest=10.7, color=GREY)
            if len(names) == 1 or width(t) <= RIGHT - x - after:
                break
            t.remove()
            names.pop()
        y -= ROW


def price_text(price: dict) -> str:
    if price["median"] is None:
        return tr("Airbnb: fewer than {n} apartments, so no price").format(n=price["least"])
    return tr("One night on Airbnb: ${v:.0f} (median of {n:,} apartments). In the whole city, ${c:.0f}.").format(v=price["median"], n=price["n"], c=price["city"])


def draw(cfg, dcfg, p, net, rose, best, levels, marks, words, default_points, path, with_price=True):
    """p: what every poster carries (place, author, logo, sources, cite). with_price=False: for the web page, which has no prices."""
    with_price = with_price and bool(rose.get("price"))
    cfg = {**cfg, "background": dcfg["poster"]["background"]}
    wheel_h = cfg["page"]["wheel_in"] + .5
    low = max(MAP, .5 + ROW * len(rose["tree"]["kids"])) + .45
    head = HEAD + (.36 if with_price else 0)
    foot = FOOT + .3 + (.27 if cfg["mode"] != "inside" else 0) + (.27 if with_price and rose["price"]["median"] is not None else 0)
    high = head + wheel_h + .3 + low + foot
    fig = plt.figure(figsize=(W, high), facecolor=cfg["background"])
    page = fig.add_axes([0, 0, 1, 1])
    page.set(xlim=(0, W), ylim=(0, high))
    page.axis("off")
    page.text(LEFT, high - .62, p["place"].upper(), fontsize=14.5, fontweight="bold", color=GREY)
    fit(page, LEFT, high - 1.38, words.title(rose["building"]) if cfg["mode"] == "neighborhood" else rose["building"], RIGHT - LEFT, 48, fontweight="bold", color=INK)
    fit(page, LEFT, high - 1.88, words.subtitle(rose), RIGHT - LEFT, 19, color=GREY)
    if with_price:
        fit(page, LEFT, high - 2.26, price_text(rose["price"]), RIGHT - LEFT, 17, color=INK, fontweight="bold")
    if rose["tree"]["n"]:
        draw_wheel(page, cfg, rose, best, levels, words, W / 2, high - head - wheel_h / 2)
    top = high - head - wheel_h - .3
    page.text(LEFT, top, tr("The building") if cfg["mode"] == "inside" else tr("The neighborhood") if cfg["mode"] == "neighborhood" else tr("The {m} m along the streets").format(m=cfg["reach_m"]), fontsize=17, fontweight="bold", color=INK)
    ax = fig.add_axes([LEFT / W, (top - .25 - MAP) / high, MAP / W, MAP / high])
    draw_map(ax, cfg, dcfg, net, rose, marks)
    draw_table(page, cfg, rose, words, LEFT + MAP + .5, top)
    if rose["building"] == best["building"]:
        how = tr("Each ring is one level of category, from general to specific; the angle is the number of places. "
                 "This is the building with the most places, and the others are smaller, on the same scale.")
    else:
        how = tr("Each ring is one level of category, from general to specific; the angle is the number of places. "
                 "The dashed circle is the size of {best}, the building with the most places ({n:,}).").format(best=best["building"], n=best["tree"]["n"])
    if cfg["mode"] == "neighborhood":
        how = tr("Each ring is one level of category, from general to specific; the angle is the number of places.") + " " + (
            tr("This is the neighborhood with the most places, and the others are smaller, on the same scale.") if rose["building"] == best["building"]
            else tr("The dashed circle is the size of {best}, the neighborhood with the most places ({n:,}).").format(best=best["building"], n=best["tree"]["n"]))
    if cfg["mode"] != "inside":
        left = [(tr("{n} places pinned to a shared default point were left out in the whole city.").format(n=default_points), "normal", GREY)]
        last = (tr("It shows distances only: always take precautions and plan ahead."), "bold", INK) if cfg["mode"] != "neighborhood" else (
            tr("A bigger neighborhood has room for more places: this one has {d:,} per km².").format(d=rose["extra"]["per_km2"]), "normal", GREY)
    else:
        left = []
        last = (tr("A place counts when its point is inside the building or within {m} m of its wall. "
                   "A point does not say the floor.").format(m=cfg["beside_m"]), "normal", GREY)
    digital = tr("This is the digital presence of businesses, as recorded in Overture Maps, not every business in the area. "
                 "New ones may not appear yet, and others may have closed.")
    notes = [(digital, "bold", INK), (how, "normal", GREY), *left, last]
    if with_price and rose["price"]["median"] is not None:
        notes.append((tr("Prices are asking prices from Airbnb pages gathered by hand, not bookings; one value per apartment (its median)."), "normal", GREY))
    if not rose.get("known", True):
        notes.insert(2, (tr("The outline of this building is not known yet, so its own places are counted with the nearby ones."), "bold", INK))
    elif cfg["mode"] == "building":
        notes.insert(2, (tr("Inside = on the building's outline or within {b} m of its wall (dots with a dark edge). Nearby = up to {m} m along the streets. "
                            "A point does not say the floor.").format(b=cfg["beside_m"], m=cfg["reach_m"]), "normal", GREY))
    y = foot - .3
    for text, weight, color in notes:
        fit(page, LEFT, y, text, RIGHT - LEFT, 11.5, color=color, fontweight=weight)
        y -= .27
    draw_foot(fig, page, p, y - .05, high)
    cite = next(t for t in page.texts if t.get_text() == p["cite"])
    name = next(t for t in page.texts if p["orcid"] in t.get_text())
    room = RIGHT - width(name) - .25 - cite.get_position()[0]
    while width(cite) > room and cite.get_fontsize() > 7.5:       # a long title must not touch the name
        cite.set_fontsize(cite.get_fontsize() - .25)
    fig.savefig(path, dpi=cfg["page"]["dpi"], facecolor=cfg["background"])
    plt.close(fig)
