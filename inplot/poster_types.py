"""Draw the poster of all the kinds of places: a small map of each kind, prices by kind and a table by neighborhood."""

import math
import textwrap

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.patheffects as pe  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.cbook import boxplot_stats  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402

from inplot.palettes.chart_style import contrast  # noqa: E402
from inplot import locator as L_  # noqa: E402
from inplot.hexagons3d import NO_PRICE  # noqa: E402
from inplot.labels import place  # noqa: E402
from inplot.language import tr  # noqa: E402
from inplot.poster_lures import mix  # noqa: E402
from inplot.poster_map import spread  # noqa: E402
from inplot.poster_story import hexagon, ink  # noqa: E402
from inplot.story import short  # noqa: E402
from inplot.signature import draw_logo  # noqa: E402


def frame(points: pd.DataFrame) -> tuple:
    """A square with 96 of every 100 listings. points: x, y, n (listings at that point)."""
    def q(v, share):
        o = points.sort_values(v)
        return o[v].iloc[int(np.searchsorted(o["n"].cumsum() / o["n"].sum(), share).clip(0, len(o) - 1))]
    x0, x1, y0, y1 = q("x", .02), q("x", .98), q("y", .02), q("y", .98)
    side = max(x1 - x0, y1 - y0) * 1.2 + 1000
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    return mx - side / 2, my - side / 2, mx + side / 2, my + side / 2


def draw(polys, data, order, sc, colours, info, cfg, pcfg):
    """data: {kind: {"listings", "table", "map"}}; map = neighborhoods with that kind."""
    st, lab, fs = pcfg["style"], cfg["labels"], pcfg["style"]["font_size"]
    plt.rcParams.update({"font.family": "sans-serif", "text.parse_math": False})
    W, H = cfg["size_in"]
    X, head, gap = 0.9, 2.9, 0.45
    four = (W - 2 * X - gap * 3) / 4                 # size_in is made for four maps; with fewer they are larger and the page taller
    mw = (W - 2 * X - gap * (max(len(data), 3) - 1)) / max(len(data), 3)
    H += mw - four
    fig = plt.figure(figsize=(W, H), facecolor=st["surface"])
    kinds, names, min_n = list(data), pcfg["labels"]["types"], pcfg["min_listings"]

    def rect(x, y, w, h):
        return [x / W, 1 - (y + h) / H, w / W, h / H]

    def text(x, y, s, **k):
        return fig.text(x / W, 1 - y / H, s, **{"va": "top", "color": st["text_primary"], **k})

    def wrap(s, width_in, size):
        return "\n".join(textwrap.wrap(s, int(width_in * 72 / (size * 0.53))))

    def colour(v):
        return colours[sc.index(v)]

    title = text(X, 0.55, lab["title"], fontsize=fs * 2.8, fontweight="bold")
    wide = title.get_window_extent(fig.canvas.get_renderer()).width / fig.dpi
    title.set_fontsize(fs * 2.8 * min(1, (W - 2 * X - 5) / wide))
    text(X, 1.45, info["subtitle"], fontsize=fs * 1.4)
    text(X, 2.0, lab["how_to_read"], fontsize=fs, style="italic", color=st["text_secondary"])
    box, loc = info["box"], L_.settings(pcfg)
    if loc["show"]:
        L_.draw(fig.add_axes(rect(W - X - 4.2, 0.3, 4.2, 2.15)), info["city"], box, [], loc, st)
        text(W - X, 2.52, L_.caption(box, loc), ha="right", fontsize=fs * 0.68, color=st["text_secondary"])

    # a map of each kind
    top = max(int(d["table"]["n_listings"].max()) for d in data.values())
    small = fs * 0.55

    def size(n):
        return max(cfg["largest_hexagon_pt"] * math.sqrt(n / top), small)
    total = info["total"]
    for i, k in enumerate(kinds):
        d, x, y = data[k], X + i * (mw + gap), head + 0.1
        text(x, y, names.get(k, k), fontsize=fs * 1.35, fontweight="bold")
        n = len(d["listings"])
        share = n / total * 100
        text(x, y + 0.42, lab["count"].format(n=f"{n:,}", share=f"{share:.0f}" if share >= 1 else "<1"), fontsize=fs * 0.92, color=st["text_secondary"])
        ax = fig.add_axes(rect(x, y + 0.85, mw, mw))
        polys.plot(ax=ax, color=st["no_data"], linewidth=0, zorder=1)
        ax.set_xlim(box[0], box[2])
        ax.set_ylim(box[1], box[3])
        ax.set_aspect("equal")
        ax.axis("off")
        over = fig.add_axes(rect(x, y + 0.85, mw, mw))          # the hexagons, in inches
        over.set_xlim(0, mw)
        over.set_ylim(mw, 0)
        over.axis("off")
        m = d["map"].sort_values("n_listings", ascending=False)
        p = m.geometry.representative_point()
        inside = p.x.between(box[0], box[2]) & p.y.between(box[1], box[3])
        m, p = m[inside], p[inside]
        if m.empty:
            continue
        at = np.c_[(p.x - box[0]), (box[3] - p.y)] / (box[2] - box[0]) * mw
        sizes = [size(v) for v in m["n_listings"]]
        pos, named = spread(at * 72, [s * 1.08 for s in sizes], gap=0.6) / 72, []
        for (hx, hy), s, r in zip(pos, sizes, m.itertuples()):
            if len(named) < cfg.get("names_per_map", 0) and r.n_listings >= min_n:       # the largest come first
                named.append((hx, hy, s, short(r.neighborhood, cfg["short_names"])))
            c = NO_PRICE if np.isnan(r.median) else colour(r.median)
            hexagon(over, hx, hy, s, fc=c, ec=st["surface"], lw=0.8, zorder=5, clip_on=False)
            if s > fs * 1.75 and r.median == r.median:
                over.text(hx, hy, f"${r.median:.0f}", ha="center", va="center_baseline", fontsize=s * 0.3, fontweight="bold", color=ink(c, st), zorder=6)
        halo = [pe.withStroke(linewidth=3.5, foreground=st["surface"])]
        for nx, ny, name, line in place(named, [(q[0], q[1], s) for q, s in zip(pos, sizes)], fs * 0.8, (0.05, 0.05, mw - 0.05, mw - 0.05)):
            if line:
                over.plot(*zip(*line), color=st["text_primary"], lw=1.2, zorder=7, path_effects=halo)
            over.text(nx, ny, name, ha="center", va="center", fontsize=fs * 0.8, fontweight="bold", color=st["text_primary"], zorder=8, path_effects=halo)

    # the legend, under the maps
    y = head + 0.1 + 0.85 + mw + 0.25
    items = [Patch(fc=c, ec=st["text_secondary"], lw=0.5, label=name) for c, name in zip(colours, sc.names())]
    items.append(Patch(fc=NO_PRICE, ec=st["text_secondary"], lw=0.5, label=lab["no_price"].format(min_n=min_n)))
    text(X, y, lab["colour"], fontsize=fs * 0.9, fontweight="bold")
    fig.legend(handles=items, loc="upper left", bbox_to_anchor=(X / W, 1 - (y + 0.3) / H), ncols=len(items), frameon=False, borderaxespad=0,
               fontsize=fs * 0.86, labelcolor=st["text_primary"], columnspacing=1.4, handletextpad=0.5)
    lx = fig.add_axes(rect(W - X - 4.6, y - 0.1, 4.6, 0.95))
    lx.set_xlim(0, 4.6)
    lx.set_ylim(0.95, 0)
    lx.axis("off")
    lx.text(1.32, 0.47, lab["size"], ha="right", va="center", fontsize=fs * 0.9, fontweight="bold", color=st["text_primary"])
    cx = 1.5
    for v in sorted({top, max(round(top / 4), min_n), min_n}, reverse=True):
        s = size(v)
        hexagon(lx, cx + s / 144, 0.47, s, fc="none", ec=st["text_primary"], clip_on=False)
        lx.text(cx + s / 72 + 0.08, 0.47, str(v), va="center", fontsize=fs * 0.84, color=st["text_primary"])
        cx += s / 72 + 0.75

    # prices by kind
    y += 1.35
    low = H - 1.95
    bw = 9.6
    text(X, y, lab["box"], fontsize=fs * 1.15, fontweight="bold")
    note = wrap(lab["box_note"].format(whis=pcfg["whisker_iqr"], min_n=min_n), bw, fs * 0.82)
    text(X, y + 0.38, note, fontsize=fs * 0.82, color=st["text_secondary"], linespacing=1.35)
    ay = y + 0.38 + (note.count("\n") + 1) * fs * 0.82 * 1.4 / 72 + 0.15
    ax = fig.add_axes(rect(X + 2.6, ay, bw - 2.6, low - ay - 0.6))
    e = dict(color=st["text_secondary"], linewidth=1.4)
    tops = [1]
    for i, k in enumerate(kinds):
        v = data[k]["listings"]["price"].to_numpy(float)
        if len(v) < min_n:
            continue
        s = boxplot_stats(v, whis=pcfg["whisker_iqr"])
        c = colour(s[0]["med"])
        ax.bxp(s, positions=[i], widths=0.6, orientation="horizontal", showfliers=False, patch_artist=True, manage_ticks=False, whiskerprops=e,
               capprops=e, boxprops=dict(facecolor=c, edgecolor=st["text_secondary"], linewidth=1.1), medianprops=dict(color=ink(c, st), linewidth=3))
        ax.annotate(f"${s[0]['med']:.0f}", (s[0]["whishi"], i), xytext=(7, 0), textcoords="offset points", va="center", fontsize=fs,
                    fontweight="bold", color=st["text_primary"])
        tops.append(s[0]["whishi"])
    ax.set_yticks(range(len(kinds)), [f"{names.get(k, k)}  (n={len(data[k]['listings']):,})" for k in kinds], fontsize=fs * 0.95, color=st["text_primary"])
    ax.set_ylim(len(kinds) - 0.45, -0.55)
    ax.set_xlim(0, max(tops) * 1.12)
    ax.set_xlabel(pcfg["labels"].get("usd_axis", "USD per night"), fontsize=fs * 0.86, color=st["text_secondary"], labelpad=4)
    ax.grid(axis="x", color=st["grid"], lw=1)
    ax.set_axisbelow(True)
    ax.set_facecolor("none")
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0)
    ax.tick_params(axis="x", labelsize=fs * 0.84, colors=st["text_secondary"])

    # listings by neighborhood and kind
    tx = X + bw + 1.2
    tw = W - X - tx
    text(tx, y, lab["table"], fontsize=fs * 1.15, fontweight="bold")
    text(tx, y + 0.38, wrap(lab["table_note"].format(rows=len(order)), tw, fs * 0.82), fontsize=fs * 0.82, color=st["text_secondary"], linespacing=1.35)
    ty = y + 1.15
    ax = fig.add_axes(rect(tx + 3.4, ty, tw - 3.4, low - ty - 0.1))
    accent = min(colours, key=lambda c: contrast(c, "#000000"))
    fz = min(fs * 0.88, (low - ty) * 72 / len(order) * 0.62)
    for r, row in enumerate(order.itertuples(index=False)):
        for q, k in enumerate(kinds):
            n = int(row.counts.get(k, 0))
            c = mix(accent, st["surface"], 0.08 + 0.85 * n / row.total) if n else st["surface"]
            ax.add_patch(Rectangle((q, r), 1, 1, fc=c, ec=st["surface"], lw=1.6))
            ax.text(q + 0.5, r + 0.5, str(n) if n else "·", ha="center", va="center", fontsize=fz, color=ink(c, st) if n else st["text_secondary"])
        ax.text(-0.06, r + 0.5, short(row.name, cfg["short_names"]), ha="right", va="center", fontsize=fz, color=st["text_primary"])
    for q, k in enumerate(kinds):
        ax.text(q + 0.5, -0.12, names.get(k, k), ha="center", va="bottom", fontsize=fs * 0.86, fontweight="bold", color=st["text_primary"])
    ax.set_xlim(0, len(kinds))
    ax.set_ylim(len(order), 0)
    ax.axis("off")

    lines = [info["limits"], " ".join(info["sources"]), f"{tr('How to cite')}: {info['cite']}"]
    per = int((W - 2 * X - 4.6) * 72 / (fs * 0.72 * 0.52))
    fig.text(X / W, 0.35 / H, "\n".join("\n".join(textwrap.wrap(s, per)) for s in lines), fontsize=fs * 0.72, va="bottom",
             color=st["text_secondary"], linespacing=1.4)
    sig = pcfg["signature"]
    fig.text(1 - X / W, 0.35 / H, f"{tr('Map')}: {sig['author']} · ORCID {sig['orcid']}", ha="right", va="bottom", fontsize=fs * 0.75, color=st["text_secondary"])
    draw_logo(fig, info.get("logo"), X)
    return fig
