"""Draw the poster: the map on top, the table of dots below. The page is as tall as its table."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager
from matplotlib.collections import LineCollection
from shapely.ops import substring

from inplot.language import tr

from .map_labels import place

INK, GREY, MALL = "#191919", "#666666", "#f6c945"
WIDTHS = {"motorway": 2, "trunk": 2, "primary": 1.7, "secondary": 1.4, "tertiary": 1}
W, H = 16, 21.2                                      # inches; H is only the usual height
HEAD, MAP_W, ROW = 2.75, 14.6, .56
HALO = [pe.withStroke(linewidth=4, foreground="white")]


def xy(line):
    return np.array(line.coords)[:, :2]


def map_frame(cfg, blds, marks):
    """The part of the city to draw: every building with its reach, and the landmarks. The counts do not depend on it."""
    x, y = blds.geometry.x, blds.geometry.y
    r, m = max(cfg["reach_m"]) + 150, 250
    x0, x1 = min(x.min() - r, marks.geometry.x.min() - m), max(x.max() + r, marks.geometry.x.max() + m)
    y0, y1 = min(y.min() - r, marks.geometry.y.min() - m), max(y.max() + r, marks.geometry.y.max() + m)
    low = .5 * (x1 - x0) - (y1 - y0)                 # never a very flat strip
    if low > 0:
        y0, y1 = y0 - low / 2, y1 + low / 2
    return x0, y0, x1, y1


def reached(net, reaches, limit):
    """Pieces of street within the limit, cut where the limit falls."""
    out = []
    for (a, b, length), line in zip(net.edges, net.streets.geometry):
        fa = max([limit - d[a] for d in reaches if a in d] + [0])
        fb = max([limit - d[b] for d in reaches if b in d] + [0])
        if fa + fb >= length and fa + fb > 0:
            out.append(xy(line))
            continue
        if fa > 5:
            out.append(xy(substring(line, 0, fa)))
        if fb > 5:
            out.append(xy(substring(line, length - fb, length)))
    return out


def mark_name(m):
    return f"{m.label}\n{tr('{n} stores').format(n=int(m.stores))}" if m.stores == m.stores and m.stores else m.label


def draw_labels(ax, blds, marks, sides, dots, bounds):
    """The names of the buildings and landmarks, placed so that none hides a square."""
    x0, y0, x1, y1 = bounds
    k = MAP_W * 72 / (x1 - x0)                       # points in a metre
    high = (y1 - y0) * k
    renderer = ax.figure.canvas.get_renderer()

    def size(text, **font):
        t = ax.text(x0, y0, text, **font)
        box = t.get_window_extent(renderer)
        t.remove()
        return box.width * 72 / ax.figure.dpi, box.height * 72 / ax.figure.dpi
    font = dict(fontsize=16, fontweight="bold")
    star = dict(fontsize=14)
    names = [(p, s / 2, n, font) for p, s, n in zip(blds.geometry, sides, blds.label)] + [(m.geometry, 11, mark_name(m), star) for m in marks.itertuples()]
    items = [((p.x - x0) * k, (p.y - y0) * k, h, *size(n, **f)) for p, h, n, f in names]
    taken = [(MAP_W * 72 - 1250 * k - 8, 0, MAP_W * 72, 130 * k + 30)]                      # the scale
    for (cx, cy, line), (_, _, n, f) in zip(place(items, taken, (dots - (x0, y0)) * k, (6, 6, MAP_W * 72 - 6, high - 6)), names):
        if line:
            ax.plot([x0 + line[0] / k, x0 + line[2] / k], [y0 + line[1] / k, y0 + line[3] / k], c=INK, lw=1.4, zorder=7, path_effects=HALO)
        ax.text(x0 + cx / k, y0 + cy / k, n, ha="center", va="center", color=INK, zorder=9, path_effects=HALO, **f)


def draw_map(ax, cfg, net, use, blds, marks, reaches, nearest, bounds):
    x0, y0, x1, y1 = bounds
    near, far = cfg["reach_m"]
    ax.set(xlim=(x0, x1), ylim=(y0, y1), xticks=[], yticks=[], facecolor=cfg["poster"]["map_background"])
    for s in ax.spines.values():
        s.set_visible(False)
    lw = [WIDTHS.get(str(c).split("_")[0], 0.55) for c in net.streets.c]
    ax.add_collection(LineCollection([xy(l) for l in net.streets.geometry], colors="#d5d1c6", linewidths=lw, zorder=1))
    colors = cfg["poster"]["reach_colors"]
    for limit, color, width, z in ((far, colors[1], 3.2, 2), (near, colors[0], 3.6, 3)):
        ax.add_collection(LineCollection(reached(net, reaches, limit), colors=color, linewidths=width,
                                         zorder=z, capstyle="round"))
    x, y, inside = use.geometry.x, use.geometry.y, nearest <= far
    ax.scatter(x[~inside], y[~inside], s=9, c="#aaa69b", lw=0, zorder=4)
    for g in cfg["groups"].values():
        m = inside & use["column"].isin(g["columns"]).to_numpy()
        ax.scatter(x[m], y[m], s=46, c=g["color"], ec="white", lw=0.8, zorder=5)
    n = blds.n_listings
    size = np.full(len(blds), 260.) if n.isna().any() else (110 + 330 * n / n.max()).to_numpy(float)   # by listings once all have them
    order = np.argsort(-size, kind="stable")         # the small ones on top
    ax.scatter(x=blds.geometry.x.iloc[order], y=blds.geometry.y.iloc[order], s=size[order], marker="s", c=INK, ec="white", lw=2, zorder=8)
    for m in marks.itertuples():
        ax.scatter(m.geometry.x, m.geometry.y, marker="D" if m.mall else "*", s=170 if m.mall else 420, c=MALL if m.mall else "white", ec=INK, lw=1.8, zorder=8)
    draw_labels(ax, blds, marks, np.sqrt(size), np.c_[x[inside], y[inside]], bounds)
    sx, sy = x1 - 1250, y0 + 130
    ax.plot([sx, sx + 1000], [sy, sy], c=INK, lw=3, zorder=9)
    ax.text(sx + 500, sy + 50, "1 km", ha="center", fontsize=13, zorder=9, path_effects=HALO)


def draw_header(ax, cfg, n, high):
    p = cfg["poster"]
    ax.text(.7, high - .62, p["place"].upper(), fontsize=14.5, fontweight="bold", color=GREY)
    ax.text(.7, high - 1.35, p["title"], fontsize=46, fontweight="bold", color=INK)
    ax.text(.7, high - 1.85, p["subtitle"].format(n=n), fontsize=18.5, color=GREY)
    x, y = .8, high - 2.42
    for name, g in cfg["groups"].items():
        ax.plot(x, y + .07, "o", ms=11, c=g["color"], mec="white")
        name = p["names"].get(name, name)
        ax.text(x + .2, y, name, fontsize=14.5, color=INK)
        x += .55 + len(name) * .125
    for metres, color in zip(cfg["reach_m"], p["reach_colors"]):
        ax.plot([x, x + .4], [y + .07] * 2, c=color, lw=6)
        ax.text(x + .52, y, tr("up to {m} m (about {t:.0f} min)").format(m=metres, t=metres / 80), fontsize=14.5, color=INK)
        x += 3.75


def draw_table(ax, cfg, table, base, top):
    cols = list(cfg["columns"])
    color = {c: g["color"] for g in cfg["groups"].values() for c in g["columns"]}
    xs = [4.35 + i * 9.54 / len(cols) for i in range(len(cols))]
    ax.text(.7, top, tr("Places within {m} m of each building").format(m=max(cfg["reach_m"])), fontsize=20, fontweight="bold", color=INK)
    y = top - .75
    for c, x in zip(cols, xs):
        ax.text(x, y, cfg["poster"]["names"].get(c, c).replace(" ", "\n", 1), fontsize=12.5, color=GREY, ha="center", linespacing=1.05)
    ax.text(14.35, y, tr("Total"), fontsize=13, fontweight="bold", ha="center", color=INK)
    y, step, biggest = y - .5, ROW, max(table[cols].to_numpy().max(), 1)
    rows = [(r["label"], r, r["total"], False) for r in table.to_dict("records")]
    rows.append((tr("Typical street here*"), base[cols].median(), base.total.median(), True))
    for name, values, total, is_base in rows:
        ax.plot([.7, 15.3], [y - step / 2] * 2, c="#e4e0d6", lw=1)
        ax.text(.7, y - .07, name, fontsize=15.5, fontweight="normal" if is_base else "bold", color=GREY if is_base else INK)
        for c, x in zip(cols, xs):
            v = values[c]
            if v > 0:
                ax.scatter(x - .17, y, s=700 * v / biggest, c="#b9b5aa" if is_base else color[c], lw=0)
            ax.text(x + .12, y - .06, f"{v:.0f}", fontsize=13, color=INK if v else "#aaa69b")
        ax.text(14.35, y - .07, f"{total:.0f}", fontsize=17, fontweight="bold", ha="center", color=INK)
        y -= step
    return y - .04


def draw_notes(fig, ax, cfg, stats, sized, malls, y, high):
    p = cfg["poster"]
    lines = [(tr("This is the digital presence of businesses, as recorded in Overture Maps, not every business in the area. "
                 "New ones may not appear yet, and others may have closed."), INK, "bold"),
             (tr("Coverage changes from one area to another, so the totals do not say which building has more around it. Only places with a confidence of {c} or more in Overture.").format(c=cfg["inputs"]["places"].get("confidence_from", .5)), INK, "normal"),
             (tr("* Median of {n} random street points in the study area; columns are separate medians, "
                 "so they do not add up to the total.").format(n=cfg["baseline"]["points"]), GREY, "normal"),
             (tr("{n} places pinned to a shared default point were left out in the whole city.").format(n=stats["left_out_default_point"]), GREY, "normal"),
             (tr("It shows what surrounds the buildings, not what Airbnb brought.") + (" " + tr("Bigger square = more apartments.") if sized else ""), GREY, "normal"),
             (tr("Distances follow the streets for cars; stairs and footbridges are not included, so a walk can be shorter."), GREY, "normal"),
             (tr("It shows distances only: always take precautions and plan ahead."), INK, "bold")]
    if malls:
        lines.insert(1, (tr("Yellow diamond = a mall, with the number of stores in its own directory ({when}). They are not in the table: Overture has only a part of them.").format(when=malls), INK, "normal"))
    for i, (text, color, weight) in enumerate(lines):
        ax.text(.7, y - .27 * i, text, fontsize=11.5, color=color, fontweight=weight)
    draw_foot(fig, ax, p, y - .27 * len(lines) - .05, high)


def draw_foot(fig, ax, p, y, high):
    """A thin line; at the left the sources and how to cite, in two columns; at the right the logo over the author."""
    ax.plot([.7, 15.3], [y, y], c="#d5d1c6", lw=1)
    parts = [x.strip(" .") for x in p["sources"].split(". ") if x.strip(" .")]             # "Places: ...", "Streets: ..."
    rows = [x.split(": ", 1) if ": " in x else [tr("Source"), x] for x in parts]
    rows.append([tr("Cite as"), p["cite"]])
    for i, (name, text) in enumerate(rows):
        ax.text(.7, y - .38 - .3 * i, name, fontsize=11.5, fontweight="bold", color=INK)
        ax.text(max(1.65, .7 + .1 * max(len(n) for n, _ in rows)), y - .38 - .3 * i, text, fontsize=11.5, color=GREY)
    ax.text(15.3, y - .38 - .3 * (len(rows) - 1), f"{p["author"]} · ORCID {p["orcid"]}", fontsize=11.5, color=INK, ha="right")
    if p.get("logo"):
        la = fig.add_axes([13.3 / W, (y - .38 - .3 * (len(rows) - 1) + .22) / high, 2 / W, .62 / high])
        la.imshow(plt.imread(p["logo"]))
        la.set_anchor("SE")
        la.axis("off")


def draw(cfg, net, use, blds, marks, table, reaches, nearest, base, stats, path):
    have = {f.name for f in font_manager.fontManager.ttflist}
    font = next((f for f in cfg["poster"]["fonts"] if f in have), "DejaVu Sans")
    plt.rcParams["font.family"] = font
    malls = ", ".join(sorted(set(marks.loc[marks.stores.notna(), "read_on"])))
    x0, y0, x1, y1 = bounds = map_frame(cfg, blds, marks)
    mh = MAP_W * (y1 - y0) / (x1 - x0)
    high = HEAD + mh + .55 + 1.25 + ROW * (len(table) + 1) + 3.53 + (.57 if malls else 0)
    fig = plt.figure(figsize=(W, high), facecolor=cfg["poster"]["background"])
    top = high - HEAD
    draw_map(fig.add_axes([.7 / W, (top - mh) / high, MAP_W / W, mh / high]), cfg, net, use, blds, marks, reaches, nearest, bounds)
    page = fig.add_axes([0, 0, 1, 1])
    page.set(xlim=(0, W), ylim=(0, high))
    page.axis("off")
    draw_header(page, cfg, len(blds), high)
    y = draw_table(page, cfg, table, base, top - mh - .55)
    draw_notes(fig, page, cfg, stats, not blds.n_listings.isna().any(), malls, y, high)
    fig.savefig(path, dpi=cfg["poster"]["dpi"], facecolor=cfg["poster"]["background"])
    plt.close(fig)
    return font
