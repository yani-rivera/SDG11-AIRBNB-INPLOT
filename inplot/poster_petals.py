"""Draw the petals poster: how many apartments there are in each direction from one place, and prices by distance."""

import math
import textwrap

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.patheffects as pe  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.cbook import boxplot_stats  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch, Wedge  # noqa: E402

from inplot import hexagons_bivariate as HB  # noqa: E402
from inplot import petals_rings as R  # noqa: E402
from inplot.palettes.chart_style import contrast  # noqa: E402
from inplot import locator as L_  # noqa: E402
from inplot.language import tr  # noqa: E402
from inplot.poster_map import draw_layer  # noqa: E402
from inplot.poster_story import ink  # noqa: E402
from inplot.signature import draw_logo  # noqa: E402


def draw_map(ax, polys, homes, layers, c, box, t, colour, cfg, st, spots=()):
    """The petals, and around them one text for each: direction, apartments and price, main neighborhoods. All the texts are at
    the same distance from the centre, each in the direction of its petal and joined to it by a dotted line."""
    fs, lab, n = st["font_size"], cfg["labels"], len(t)
    half = (box[2] - box[0]) / 2
    inch = (box[2] - box[0]) / (ax.get_position().width * ax.figure.get_figwidth())      # metres in an inch of the page
    halo = [pe.withStroke(linewidth=4.5, foreground=st["surface"])]
    polys.plot(ax=ax, color=st["no_data"], linewidth=0, zorder=1)
    homes.plot(ax=ax, color=st["outline"], linewidth=0, alpha=0.7, zorder=1.5)
    for spec, g in layers:
        draw_layer(ax, g, spec, st, fs)
    hole, w = half * 0.045, 360 / n
    names = lab["directions_long"] if n == 8 and lab.get("directions_long") else lab["directions"][:: 16 // n]
    blocks = []
    for k, r in enumerate(t.itertuples()):
        key = "tip" if not np.isnan(r.median) else "tip_one" if r.n == 1 else "tip_no_price"
        text = lab[key].format(dir="", n=r.n, price=f"{r.median:.0f}").strip()
        blocks.append([(names[k], 1.12, "bold", "normal"), (text, 1.0, "bold", "normal"), *[(q, 0.84, "normal", "normal" if r.of_buildings else "italic") for q in r.names]])
    wide = max(len(q) * z * (0.64 if b == "bold" else 0.55) for m in blocks for q, z, b, _ in m) * fs / 72 * inch
    reach_x = min(box[2] - c.x, c.x - box[0]) - wide - 0.1 * inch
    reach_y = min(box[3] - c.y, c.y - box[1]) - max(sum(z for _, z, _, _ in m) for m in blocks) * fs * 1.4 / 72 * inch - 0.1 * inch
    ring = max(min(reach_x, reach_y), half * 0.3)      # where the texts begin
    longest, top = ring - 0.3 * inch - hole, max(t["n"].max(), 1)
    for k, r in enumerate(t.itertuples()):
        if not r.n:
            continue
        mid = 90 - k * w                             # compass to mathematics
        reach = hole + longest * r.n / top
        empty = np.isnan(r.median)
        kw = dict(width=reach - hole)
        ax.add_patch(Wedge((c.x, c.y), reach, mid - w / 2, mid + w / 2, fc=st["surface"] if empty else colour(r.median), ec=st["outline"], lw=0,
                           hatch="///" if empty else None, alpha=0.88, zorder=4, **kw))
        ax.add_patch(Wedge((c.x, c.y), reach, mid - w / 2, mid + w / 2, fill=False, ec=st["text_primary"], lw=1.6, joinstyle="round", zorder=5, **kw))
        a = math.radians(mid)
        u, v = math.cos(a), math.sin(a)
        if ring - reach > 0.12 * inch:
            ax.plot([c.x + u * reach, c.x + u * (ring - 0.08 * inch)], [c.y + v * reach, c.y + v * (ring - 0.08 * inch)], color=st["text_primary"], lw=1.5,
                    ls=(0, (1, 2.5)), zorder=6, path_effects=[pe.withStroke(linewidth=4, foreground=st["surface"])])
        side = "center" if abs(u) < 0.3 else "left" if u > 0 else "right"
        tall = sum(z for _, z, _, _ in blocks[k]) * fs * 1.4 / 72 * inch
        x, y = c.x + u * ring, c.y + v * ring + tall * (0.5 + 0.5 * v)      # the side of the text that looks at the centre is on the ring
        for q, z, weight, style in blocks[k]:
            line = z * fs * 1.4 / 72 * inch
            ax.text(x, y - line / 2, q, ha=side, va="center", fontsize=fs * z, fontweight=weight, style=style, color=st["text_primary"], path_effects=halo, zorder=9)
            y -= line
    if spots:
        ax.scatter(*zip(*spots), marker="s", s=(fs * 0.62) ** 2, color=st["text_primary"], ec=st["surface"], lw=1.3, zorder=7)
    ax.plot(c.x, c.y, "o", ms=fs * 1.2, color=st["text_primary"], mec=st["surface"], mew=2, zorder=7)
    ax.set_xlim(box[0], box[2])
    ax.set_ylim(box[1], box[3])
    ax.set_aspect("equal")
    ax.axis("off")
    km = next(v for v in (5000, 2000, 1000, 500, 200) if v <= half * 0.45)
    x, y = box[0] + half * 0.05, box[1] + half * 0.05
    ax.plot([x, x + km], [y, y], color=st["text_primary"], lw=2.4, solid_capstyle="butt", path_effects=halo, zorder=9)
    ax.text(x + km + half * 0.02, y, f"{km / 1000:g} km", va="center", fontsize=fs * 0.84, color=st["text_primary"], path_effects=halo, zorder=9)


def draw_bands(ax, rows, colour, whis, min_n, st, unit, city):
    """Upright boxes, nearest first; the last one is the whole city."""
    fs = st["font_size"]
    e = dict(color=st["text_secondary"], linewidth=1.4)
    tops, names = [1], []
    for k, (name, v) in enumerate(rows):
        names.append("\n".join(textwrap.wrap(name, 13)) + f"\nn={len(v):,}")
        if len(v) < min_n:
            continue
        s = boxplot_stats(v.to_numpy(float), whis=whis)
        c = st["outline"] if name == city else colour(s[0]["med"])
        ax.bxp(s, positions=[k], widths=0.6, showfliers=False, patch_artist=True, manage_ticks=False, whiskerprops=e, capprops=e,
               boxprops=dict(facecolor=c, edgecolor=st["text_secondary"], linewidth=1.2), medianprops=dict(color=ink(c, st), linewidth=3))
        ax.text(k + 0.33, s[0]["med"], f"${s[0]['med']:.0f}", va="center", fontsize=fs, fontweight="bold", color=st["text_primary"], zorder=6,
                path_effects=[pe.withStroke(linewidth=4, foreground=st["surface"])])
        tops.append(s[0]["whishi"])
    ax.axhline(rows[-1][1].median(), color=st["text_secondary"], lw=1.2, ls=(0, (4, 4)), zorder=0)
    ax.axvline(len(rows) - 1.4, color=st["outline"], lw=1)
    ax.set_xticks(range(len(names)), names, fontsize=fs * 0.86, color=st["text_primary"])
    ax.set_xlim(-0.6, len(rows) - 0.2)
    ax.set_ylim(0, max(tops) * 1.05)
    ax.set_ylabel(unit, fontsize=fs * 0.86, color=st["text_secondary"])
    ax.grid(axis="y", color=st["grid"], lw=1)
    ax.set_axisbelow(True)
    ax.set_facecolor("none")
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0)
    ax.tick_params(axis="y", labelsize=fs * 0.84, colors=st["text_secondary"])


def draw_sizes(ax, rows, cfg, pcfg, unit):
    """Pairs of boxes, near and far, for all sizes together and for each number of bedrooms."""
    st, lab, whis, min_n = pcfg["style"], cfg["labels"], pcfg["whisker_iqr"], pcfg["min_listings"]
    fs, top = st["font_size"], 1
    e = dict(color=st["text_secondary"], linewidth=1.4)
    for k, r in enumerate(rows):
        for v, dx, c in ((r["near"], -0.2, cfg["near_far_colours"][0]), (r["far"], 0.2, cfg["near_far_colours"][1])):
            ax.text(k + dx, -0.02, f"n={len(v):,}", ha="center", va="top", fontsize=fs * 0.78, color=st["text_secondary"], transform=ax.get_xaxis_transform())
            if len(v) < min_n:
                ax.text(k + dx, 0.03, "–", ha="center", fontsize=fs, color=st["text_secondary"], transform=ax.get_xaxis_transform())
                continue
            s = boxplot_stats(v.to_numpy(float), whis=whis)
            ax.bxp(s, positions=[k + dx], widths=0.24, showfliers=False, patch_artist=True, manage_ticks=False, whiskerprops=e, capprops=e,
                   boxprops=dict(facecolor=c, edgecolor=st["text_secondary"], linewidth=1.1), medianprops=dict(color=ink(c, st), linewidth=3))
            ax.text(k + dx + 0.13, s[0]["med"], f"${s[0]['med']:.0f}", va="center", fontsize=fs * 0.86, fontweight="bold", color=st["text_primary"], zorder=6,
                    path_effects=[pe.withStroke(linewidth=3.5, foreground=st["surface"])])
            top = max(top, s[0]["whishi"])
        name = lab["all_sizes"] if r["size"] is None else lab["sizes"].get(r["size"], r["size"])
        ax.text(k, -0.1, name, ha="center", va="top", fontsize=fs * 0.95, fontweight="bold", color=st["text_primary"], transform=ax.get_xaxis_transform())
    ax.axvline(0.5, color=st["outline"], lw=1)
    ax.set_xlim(-0.5, len(rows) - 0.45)
    ax.set_ylim(0, top * 1.05)
    ax.set_xticks([])
    ax.set_ylabel(unit, fontsize=fs * 0.86, color=st["text_secondary"])
    ax.grid(axis="y", color=st["grid"], lw=1)
    ax.set_axisbelow(True)
    ax.set_facecolor("none")
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0)
    ax.tick_params(axis="y", labelsize=fs * 0.84, colors=st["text_secondary"])


def draw(polys, homes, layers, c, box, t, rows, sc, colours, info, cfg, pcfg):
    st, lab, fs = pcfg["style"], cfg["labels"], pcfg["style"]["font_size"]
    plt.rcParams.update({"font.family": "sans-serif", "text.parse_math": False, "hatch.color": st["outline"]})
    W, H = cfg["size_in"]
    X, head, foot = 0.9, 2.9, 1.75
    side = H - head - foot - 0.25
    H += 6.2 if info["sizes"] else 0                 # the comparison by bedrooms goes under the map
    fig = plt.figure(figsize=(W, H), facecolor=st["surface"])

    def rect(x, y, w, h):
        return [x / W, 1 - (y + h) / H, w / W, h / H]

    def text(x, y, s, **k):
        return fig.text(x / W, 1 - y / H, s, **{"va": "top", "color": st["text_primary"], **k})

    def wrap(s, width_in, size):
        return textwrap.wrap(s, int(width_in * 72 / (size * 0.53)))

    rings = info.get("rings")

    def colour(v):
        return R.colour_of(rings["b"], v) if rings else colours[sc.index(v)]

    title = text(X, 0.55, lab["title"], fontsize=fs * 2.8, fontweight="bold")
    wide = title.get_window_extent(fig.canvas.get_renderer()).width / fig.dpi
    title.set_fontsize(fs * 2.8 * min(1, (W - 2 * X - 5) / wide))
    accent = rings["b"]["colors"][1][2] if rings else min(colours, key=lambda k: contrast(k, "#000000"))
    text(X, 1.45, lab["subtitle"], fontsize=fs * 1.4)
    text(X, 2.0, lab["how_to_read"], fontsize=fs, style="italic", color=st["text_secondary"])
    ax = fig.add_axes(rect(X, head, side, side))
    if rings:
        R.draw_map(ax, polys, homes, layers, c, rings["cells"], t, cfg["distance_km"], rings["b"], info["spots"], cfg, st)
        box = (*ax.get_xlim(), *ax.get_ylim())
        box = (box[0], box[2], box[1], box[3])
    else:
        draw_map(ax, polys, homes, layers, c, box, t, colour, cfg, st, info["spots"])
    loc = L_.settings(pcfg)
    if loc["show"]:
        L_.draw(fig.add_axes(rect(W - X - 4.2, 0.3, 4.2, 2.15)), info["city"], box, [(c.x, c.y)], loc, st)
        text(W - X, 2.52, L_.caption(box, loc), ha="right", fontsize=fs * 0.68, color=st["text_secondary"])

    x, y = X + side + 0.8, head + 0.1
    w = W - X - x
    big = wrap(info["conclusion"], w, fs * 1.25 * 1.16)     # bold is wider
    text(x, y, "\n".join(big), fontsize=fs * 1.25, fontweight="bold", color=accent, linespacing=1.35)
    y += len(big) * fs * 1.25 * 1.42 / 72 + 0.45
    if info["lure"]:
        y -= 0.1
        text(x, y, lab["lure_title"], fontsize=fs * 1.05, fontweight="bold")
        more = wrap(info["lure"], w, fs * 0.98)
        text(x, y + 0.34, "\n".join(more), fontsize=fs * 0.98, linespacing=1.4)
        y += 0.34 + len(more) * fs * 0.98 * 1.45 / 72 + 0.4
    text(x, y, lab["distance"], fontsize=fs * 1.15, fontweight="bold")
    note = wrap(lab["distance_note"].format(whis=pcfg["whisker_iqr"]), w, fs * 0.84)
    text(x, y + 0.38, "\n".join(note), fontsize=fs * 0.84, color=st["text_secondary"], linespacing=1.35)
    y += 0.38 + len(note) * fs * 0.84 * 1.42 / 72 + 0.2
    legend_h = 2.2
    gh = head + side - legend_h - 1.05 - y
    draw_bands(fig.add_axes(rect(x + 0.75, y, w - 0.75, gh)), rows, colour, pcfg["whisker_iqr"], pcfg["min_listings"], st,
               pcfg["labels"].get("usd_axis", "USD per night"), lab["city"])
    items = [Patch(fc=k, ec=st["text_secondary"], lw=0.5, label=name) for k, name in zip(colours, sc.names())]
    if t.loc[t["n"] > 0, "median"].isna().any():
        items.append(Patch(fc=st["surface"], ec=st["outline"], hatch="///", label=lab["no_price"].format(min_n=pcfg["min_listings"])))
    items += [Patch(fc=st["outline"], label=lab["homes"]),
              Line2D([], [], ls="none", marker="o", ms=fs * 0.8, color=st["text_primary"], label=info["focus"][:1].upper() + info["focus"][1:])]
    if info["spots"]:
        items.append(Line2D([], [], ls="none", marker="s", ms=fs * 0.62, color=st["text_primary"], label=lab["spots"]))
    if rings:
        HB.draw_legend(fig, rect(x, head + side - legend_h - 0.1, w, legend_h + 0.1), rings["b"], rings["b"]["price_edges"], {"city": st["outline"]}, st, lab["homes"], lab["rings_across"])
    else:
        fig.legend(handles=items, loc="upper left", bbox_to_anchor=(x / W, 1 - (head + side - legend_h + 0.25) / H), ncols=2, title=lab["colour"], alignment="left",
                   frameon=False, borderaxespad=0, fontsize=fs * 0.88, labelcolor=st["text_primary"], columnspacing=2.2,
                   title_fontproperties={"weight": "bold", "size": fs * 0.92})

    if info["sizes"]:
        y = head + side + 0.55
        text(X, y, lab["size_title"], fontsize=fs * 1.3, fontweight="bold")
        text(X, y + 0.45, "\n".join(wrap(info["size_note"], side, fs * 0.84)), fontsize=fs * 0.84, color=st["text_secondary"], linespacing=1.35)
        gw = side + 0.4
        draw_sizes(fig.add_axes(rect(X + 0.75, y + 1.2, gw - 0.75, 3.8)), info["sizes"], cfg, pcfg, pcfg["labels"].get("usd_axis", "USD per night"))
        x, w = X + side + 0.8, W - X - (X + side + 0.8)
        fig.legend(handles=[Patch(fc=k, ec=st["text_secondary"], lw=0.5, label=s) for k, s in zip(cfg["near_far_colours"], info["near_far"])],
                   loc="upper left", bbox_to_anchor=(x / W, 1 - (y + 0.45) / H), ncols=2, frameon=False, borderaxespad=0, fontsize=fs * 0.92,
                   labelcolor=st["text_primary"], columnspacing=2)
        y += 1.1
        for s, k in info["size_text"]:
            body = wrap(s, w, fs * k.get("size", 1) * (1.16 if k.get("bold") else 1))
            text(x, y, "\n".join(body), fontsize=fs * k.get("size", 1), fontweight="bold" if k.get("bold") else "normal",
                 color=accent if k.get("accent") else st["text_primary"], linespacing=1.4)
            y += len(body) * fs * k.get("size", 1) * 1.47 / 72 + 0.22

    lines = [info["limits"], " ".join(info["sources"]), f"{tr('How to cite')}: {info['cite']}"]
    per = int((W - 2 * X - 4.6) * 72 / (fs * 0.72 * 0.52))
    fig.text(X / W, 0.35 / H, "\n".join("\n".join(textwrap.wrap(s, per)) for s in lines), fontsize=fs * 0.72, va="bottom",
             color=st["text_secondary"], linespacing=1.4)
    sig = pcfg["signature"]
    fig.text(1 - X / W, 0.35 / H, f"{tr('Map')}: {sig['author']} · ORCID {sig['orcid']}", ha="right", va="bottom", fontsize=fs * 0.75,
             color=st["text_secondary"])
    draw_logo(fig, info.get("logo"), X)
    return fig
