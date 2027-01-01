"""Draw the poster of guest ratings: hexagons by neighborhood, a strip by building and prices by rating."""

import math
import textwrap

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.patheffects as pe  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.cbook import boxplot_stats  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, to_hex  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

from inplot import locator as L_  # noqa: E402
from inplot.hexagons3d import NO_PRICE  # noqa: E402
from inplot.labels import place  # noqa: E402
from inplot.language import tr  # noqa: E402
from inplot.poster_map import spread  # noqa: E402
from inplot.poster_story import hexagon, ink  # noqa: E402
from inplot.story import short  # noqa: E402
from inplot.signature import draw_logo  # noqa: E402

X, HEAD, MAP = 0.9, 2.9, 10.6                        # inches: margin, header, side of the map


def classes(values, colours) -> tuple[np.ndarray, list[str]]:
    """Edges and colours: steps of 0.05, or 0.1 when the ratings are far apart."""
    v = np.asarray(values, float)
    step = 0.05
    while (v.max() - v.min()) / step > 6:
        step *= 2
    lo, hi = math.floor(v.min() / step + 1e-6), math.ceil(v.max() / step - 1e-6)
    edges = np.round(np.arange(lo, max(hi, lo + 1) + 1) * step, 3)
    ramp = LinearSegmentedColormap.from_list("r", colours)
    n = len(edges) - 1
    return edges, [to_hex(ramp(0.25 + 0.75 * i / max(n - 1, 1))) for i in range(n)]


def draw(polys, m, rated, buildings, groups, info, cfg, pcfg):
    """m: neighborhoods with n_listings and median rating; buildings: list of dicts (name, ratings, median, prices)."""
    st, lab, fs = pcfg["style"], cfg["labels"], pcfg["style"]["font_size"]
    plt.rcParams.update({"font.family": "sans-serif", "text.parse_math": False})
    W, H = cfg["size_in"]
    fig = plt.figure(figsize=(W, H), facecolor=st["surface"])
    min_n, box = pcfg["min_listings"], info["box"]
    edges, colours = classes([*m["median"].dropna(), *[b["median"] for b in buildings]] or [4.8], cfg["colours"])

    def colour(v):
        v = float(f"{v:.2f}")                         # the number people read decides the colour
        return colours[int(np.clip(np.searchsorted(edges, v + 1e-9, side="right") - 1, 0, len(colours) - 1))]

    def rect(x, y, w, h):
        return [x / W, 1 - (y + h) / H, w / W, h / H]

    def text(x, y, s, **k):
        return fig.text(x / W, 1 - y / H, s, **{"va": "top", "color": st["text_primary"], **k})

    def wrap(s, width_in, size):
        return "\n".join(textwrap.wrap(s, int(width_in * 72 / (size * 0.53))))

    text(X, 0.55, lab["title"], fontsize=fs * 2.8, fontweight="bold")
    text(X, 1.45, info["subtitle"], fontsize=fs * 1.4)
    text(X, 2.0, lab["how_to_read"], fontsize=fs, style="italic", color=st["text_secondary"])
    loc = L_.settings(pcfg)
    if loc["show"]:
        L_.draw(fig.add_axes(rect(W - X - 4.2, 0.3, 4.2, 2.15)), info["city"], box, [], loc, st)
        text(W - X, 2.52, L_.caption(box, loc), ha="right", fontsize=fs * 0.68, color=st["text_secondary"])

    # the map
    ax = fig.add_axes(rect(X, HEAD, MAP, MAP))
    polys.plot(ax=ax, color=st["no_data"], linewidth=0, zorder=1)
    ax.set_xlim(box[0], box[2])
    ax.set_ylim(box[1], box[3])
    ax.set_aspect("equal")
    ax.axis("off")
    over = fig.add_axes(rect(X, HEAD, MAP, MAP))      # the hexagons, in inches
    over.set_xlim(0, MAP)
    over.set_ylim(MAP, 0)
    over.axis("off")
    top = int(m["n_listings"].max())

    def size(n):
        return max(cfg["largest_hexagon_pt"] * math.sqrt(n / top), fs * 0.7)
    m = m.sort_values("n_listings", ascending=False)
    p = m.geometry.representative_point()
    inside = p.x.between(box[0], box[2]) & p.y.between(box[1], box[3])
    m, p = m[inside], p[inside]
    at = np.c_[p.x - box[0], box[3] - p.y] / (box[2] - box[0]) * MAP
    sizes = [size(v) for v in m["n_listings"]]
    pos = spread(at * 72, [s * 1.08 for s in sizes], gap=0.6) / 72
    named = []
    for (hx, hy), s, r in zip(pos, sizes, m.itertuples()):
        c = NO_PRICE if np.isnan(r.median) else colour(r.median)
        hexagon(over, hx, hy, s, fc=c, ec=st["surface"], lw=1, zorder=5, clip_on=False)
        if s > fs * 2 and r.median == r.median:
            over.text(hx, hy, f"{r.median:.2f}", ha="center", va="center_baseline", fontsize=min(s * 0.27, fs * 1.2), fontweight="bold", color=ink(c, st), zorder=6)
        if r.n_listings >= cfg["name_from"]:
            named.append((hx, hy, s, short(r.name, cfg["short_names"])))
    for x, y, name, line in place(named, [(x, y, s) for (x, y), s in zip(pos, sizes)], fs * 0.85, (0.1, 0.1, MAP - 0.1, MAP - 0.1), over=30):
        if line:
            over.plot(*zip(*line), color=st["text_primary"], lw=1.3, zorder=7, path_effects=[pe.withStroke(linewidth=3.5, foreground=st["surface"])])
        over.text(x, y, name, ha="center", va="center", fontsize=fs * 0.85, fontweight="bold", color=st["text_primary"], zorder=8,
                  path_effects=[pe.withStroke(linewidth=4, foreground=st["surface"])])

    y = HEAD + MAP + 0.25
    items = [Patch(fc=c, ec=st["text_secondary"], lw=0.5, label=f"{a:.2f}–{b:.2f}") for c, a, b in zip(colours, edges, edges[1:])]
    items.append(Patch(fc=NO_PRICE, ec=st["text_secondary"], lw=0.5, label=lab["few"].format(min_n=min_n)))
    text(X, y, lab["colour"], fontsize=fs * 0.9, fontweight="bold")
    fig.legend(handles=items, loc="upper left", bbox_to_anchor=(X / W, 1 - (y + 0.3) / H), ncols=3, frameon=False, borderaxespad=0,
               fontsize=fs * 0.8, labelcolor=st["text_primary"], columnspacing=1.2, handletextpad=0.5)
    lx = fig.add_axes(rect(X + MAP - 3.3, y - 0.1, 3.3, 1.4))
    lx.set_xlim(0, 3.3)
    lx.set_ylim(1.4, 0)
    lx.axis("off")
    lx.text(0, 0.1, lab["size"], va="top", fontsize=fs * 0.9, fontweight="bold", color=st["text_primary"])
    cx = 0.0
    for v in sorted({top, max(round(top / 4), min_n), min_n}, reverse=True):
        s = size(v)
        hexagon(lx, cx + s / 144, 0.85 if s < 60 else 1.05, s, fc="none", ec=st["text_primary"], clip_on=False)
        lx.text(cx + s / 72 + 0.08, 0.85 if s < 60 else 1.05, str(v), va="center", fontsize=fs * 0.84, color=st["text_primary"])
        cx += s / 72 + 0.5

    # each building: its apartments as dots, and its prices by bedrooms
    bx, bw = X + MAP + 0.9, W - X - (X + MAP + 0.9)
    text(bx, HEAD, lab["buildings"], fontsize=fs * 1.15, fontweight="bold")
    note = wrap(info["buildings_note"], bw, fs * 0.8)
    text(bx, HEAD + 0.38, note, fontsize=fs * 0.8, color=st["text_secondary"], linespacing=1.35)
    ty = HEAD + 0.38 + (note.count("\n") + 1) * fs * 0.8 * 1.4 / 72 + 0.55
    name_w, price_w = 2.7, 2.7
    sx, sw, sh = bx + name_w, bw - name_w - price_w, HEAD + MAP + 0.6 - ty
    ax = fig.add_axes(rect(sx, ty, sw, sh))
    low = cfg["axis_from"]
    rng = np.random.default_rng(1)                    # the same poster every time
    for i, b in enumerate(buildings):
        v = b["ratings"][b["ratings"] >= low]
        ax.scatter(v, i + rng.uniform(-0.26, 0.26, len(v)), s=26, color=colour(b["median"]), edgecolor=st["text_secondary"], lw=0.4, alpha=0.75, zorder=3, clip_on=False)
        ax.plot([b["median"]] * 2, [i - 0.38, i + 0.38], color=st["text_primary"], lw=3, zorder=4)
        fig.text((bx + name_w - 0.15) / W, 1 - (ty + (i + 0.42) / len(buildings) * sh) / H, b["name"], ha="right", va="center", fontsize=fs * 0.9, fontweight="bold", color=st["text_primary"])
        fig.text((bx + name_w - 0.15) / W, 1 - (ty + (i + 0.76) / len(buildings) * sh) / H, lab["rated"].format(n=len(b["ratings"])), ha="right", va="center", fontsize=fs * 0.7, color=st["text_secondary"])
        cells = [(f"{b['median']:.2f}", dict(fontweight="bold")), *[(f"${v:.0f}" if v == v else "–", {}) for v in b["prices"]]]
        for q, (s, k) in enumerate(cells):
            fig.text((sx + sw + 0.35 + q * (price_w - 0.35) / 3.4) / W, 1 - (ty + (i + 0.5) / len(buildings) * sh) / H, s, ha="center", va="center", fontsize=fs * 0.86, color=st["text_primary"], **k)
    heads = [lab["bed_1"], lab["bed_2"], lab["bed_3"].format(top=cfg["top_bedrooms"])]
    for q, s in enumerate(heads, 1):
        fig.text((sx + sw + 0.35 + q * (price_w - 0.35) / 3.4) / W, 1 - (ty - 0.12) / H, s.replace(" ", "\n", 1), ha="center", va="bottom", fontsize=fs * 0.7, fontweight="bold", color=st["text_secondary"], linespacing=1.1)
    ax.set_xlim(low, 5.03)
    ax.set_ylim(len(buildings) - 0.5, -0.5)
    ax.set_yticks([])
    ax.hlines(np.arange(len(buildings) - 1) + 0.5, 0, 1, transform=ax.get_yaxis_transform(), color=st["grid"], lw=0.8)
    ax.grid(axis="x", color=st["grid"], lw=1)

    # price by rating
    y = HEAD + MAP + 2.05
    low_y = H - 2.75
    text(X, y, lab["price"], fontsize=fs * 1.15, fontweight="bold")
    text(X, y + 0.38, info["price_note"], fontsize=fs * 0.8, color=st["text_secondary"])
    gx = fig.add_axes(rect(X + 0.7, y + 0.95, W - 2 * X - 0.7, low_y - y - 0.95))
    e = dict(color=st["text_secondary"], linewidth=1.4)
    tops = [1]
    shades = LinearSegmentedColormap.from_list("groups", cfg["colours"])
    shades = [to_hex(shades(x)) for x in np.linspace(0, 1, len(groups) - 1)]      # one shade for each group, darker = better
    for i, (_, v) in enumerate(groups):
        if len(v) < min_n:
            continue
        s = boxplot_stats(v.to_numpy(float), whis=pcfg["whisker_iqr"])
        c = NO_PRICE if i == len(groups) - 1 else shades[i]
        gx.bxp(s, positions=[i], widths=0.5, showfliers=False, patch_artist=True, manage_ticks=False, whiskerprops=e, capprops=e,
               boxprops=dict(facecolor=c, edgecolor=st["text_secondary"], linewidth=1.1), medianprops=dict(color=ink(c, st), linewidth=3))
        gx.text(i + 0.29, s[0]["med"], f"${s[0]['med']:.0f}", va="center", fontsize=fs, fontweight="bold", color=st["text_primary"])
        tops.append(s[0]["whishi"])
    gx.set_xticks(range(len(groups)), [f"{n}\nn={len(v):,}" for n, v in groups], fontsize=fs * 0.9, color=st["text_primary"])
    gx.set_xlim(-0.6, len(groups) - 0.4)
    gx.set_ylim(0, max(tops) * 1.08)
    gx.set_ylabel(pcfg["labels"].get("usd_axis", "USD per night"), fontsize=fs * 0.86, color=st["text_secondary"])
    gx.grid(axis="y", color=st["grid"], lw=1)
    for a in (ax, gx):
        a.set_axisbelow(True)
        a.set_facecolor("none")
        a.spines[:].set_visible(False)
        a.tick_params(length=0)
    ax.tick_params(axis="x", labelsize=fs * 0.82, colors=st["text_secondary"])
    gx.tick_params(axis="y", labelsize=fs * 0.84, colors=st["text_secondary"])

    lines = [info["limits"], " ".join(info["sources"]), f"{tr('How to cite')}: {info['cite']}"]
    per = int((W - 2 * X - 4.6) * 72 / (fs * 0.72 * 0.52))
    fig.text(X / W, 0.35 / H, "\n".join("\n".join(textwrap.wrap(s, per)) for s in lines), fontsize=fs * 0.72, va="bottom",
             color=st["text_secondary"], linespacing=1.4)
    sig = pcfg["signature"]
    fig.text(1 - X / W, 0.35 / H, f"{tr('Map')}: {sig['author']} · ORCID {sig['orcid']}", ha="right", va="bottom", fontsize=fs * 0.75, color=st["text_secondary"])
    draw_logo(fig, info.get("logo"), X)
    return fig
