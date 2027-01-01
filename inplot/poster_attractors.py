"""Draw the poster of the attractors: hexagons of places with the buildings on top, a map of each group and a table."""

import textwrap

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.patheffects as pe  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import BoundaryNorm, LinearSegmentedColormap, ListedColormap  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402

from inplot import locator as L_  # noqa: E402
from inplot.labels import place  # noqa: E402
from inplot.language import tr  # noqa: E402
from inplot.poster_lures import mix  # noqa: E402
from inplot.poster_story import ink  # noqa: E402
from inplot.signature import draw_logo  # noqa: E402
from inplot.story import short  # noqa: E402

ALPHA = 0.88                                         # the streets show a little through the hexagons
X, HEAD, MAP = 0.9, 2.9, 16.5                        # inches: margin, header, side of the large map


def hexagons(ax, g, box, width, colours, classes, z=2):
    """Regular hexagons of this width in metres, coloured by the number of places."""
    side = box[2] - box[0]
    nx = max(int(round(side / width)), 1)
    norm = BoundaryNorm([*classes, 1e9], len(colours))
    ax.hexbin(g.geometry.x, g.geometry.y, gridsize=(nx, max(int(round(nx / 3 ** 0.5)), 1)), extent=(box[0], box[2], box[1], box[3]),
              mincnt=1, cmap=ListedColormap(colours), norm=norm, linewidths=0.4, edgecolors="white", zorder=z, alpha=ALPHA)


def base(ax, polys, box, st):
    polys.plot(ax=ax, color=st["no_data"], linewidth=0, zorder=1)
    ax.set_xlim(box[0], box[2])
    ax.set_ylim(box[1], box[3])
    ax.set_aspect("equal")
    ax.axis("off")


def draw(polys, places, buildings, marks, table, info, cfg, pcfg):
    """buildings: name, x, y; marks: name, x, y of the landmarks; table: one row per neighborhood."""
    st, lab, fs = pcfg["style"], cfg["labels"], pcfg["style"]["font_size"]
    plt.rcParams.update({"font.family": "sans-serif", "text.parse_math": False})
    W, H = cfg["size_in"]
    fig, box = plt.figure(figsize=(W, H), facecolor=st["surface"]), info["box"]
    halo = [pe.withStroke(linewidth=4, foreground=st["surface"])]

    def rect(x, y, w, h):
        return [x / W, 1 - (y + h) / H, w / W, h / H]

    def text(x, y, s, **k):
        return fig.text(x / W, 1 - y / H, s, **{"va": "top", "color": st["text_primary"], **k})

    def wrap(s, width_in, size):
        return textwrap.wrap(s, int(width_in * 72 / (size * 0.53)))

    title = text(X, 0.55, lab["title"], fontsize=fs * 2.8, fontweight="bold")
    wide = title.get_window_extent(fig.canvas.get_renderer()).width / fig.dpi
    title.set_fontsize(fs * 2.8 * min(1, (W - 2 * X - 5) / wide))
    text(X, 1.45, info["subtitle"], fontsize=fs * 1.4)
    text(X, 2.0, lab["how_to_read"], fontsize=fs, style="italic", color=st["text_secondary"])
    loc = L_.settings(pcfg)
    if loc["show"]:
        L_.draw(fig.add_axes(rect(W - X - 4.2, 0.3, 4.2, 2.15)), info["city"], box, [], loc, st)
        text(W - X, 2.52, L_.caption(box, loc), ha="right", fontsize=fs * 0.68, color=st["text_secondary"])

    # the large map
    ax = fig.add_axes(rect(X, HEAD, MAP, MAP))
    base(ax, polys, box, st)
    hexagons(ax, places, box, cfg["hexagon_m"], cfg["colours"], cfg["classes"])
    k = MAP / (box[2] - box[0])
    spots = [((x - box[0]) * k, (box[3] - y) * k, 15 if big else 19, n) for t, big in ((buildings, 1), (marks, 0)) for n, x, y in t]
    for n, x, y in buildings:
        ax.plot(x, y, "s", ms=11, color=st["text_primary"], mec=st["surface"], mew=1.8, zorder=6)
    for n, x, y in marks:
        ax.plot(x, y, "*", ms=21, color=st["surface"], mec=st["text_primary"], mew=1.6, zorder=6)
    over = fig.add_axes(rect(X, HEAD, MAP, MAP))
    over.set(xlim=(0, MAP), ylim=(MAP, 0))
    over.axis("off")
    landmark = {n for n, _, _ in marks}
    for x, y, n, line in place(spots, [s[:3] for s in spots], fs * 0.82, (0.1, 0.1, MAP - 0.1, MAP - 0.1)):
        if line:
            over.plot(*zip(*line), color=st["text_primary"], lw=1.2, zorder=7, path_effects=[pe.withStroke(linewidth=3.5, foreground=st["surface"])])
        over.text(x, y, n, ha="center", va="center", fontsize=fs * 0.82, fontweight="normal" if n in landmark else "bold",
                  style="italic" if n in landmark else "normal", color=st["text_primary"], path_effects=halo, zorder=8)
    m = next(v for v in (2000, 1000, 500) if v <= (box[2] - box[0]) * 0.2 or v == 500)
    over.plot([0.3, 0.3 + m * k], [MAP - 0.35] * 2, color=st["text_primary"], lw=2.6, path_effects=halo, zorder=9)
    over.text(0.4 + m * k, MAP - 0.35, f"{m / 1000:g} km", va="center", fontsize=fs * 0.84, path_effects=halo, zorder=9)

    y = HEAD + MAP + 0.2
    c = cfg["classes"]
    names = [f"{a}" if b - a == 1 else f"{a}–{b - 1}" for a, b in zip(c, c[1:])] + [f"{c[-1]}+"]
    text(X, y, info["legend"], fontsize=fs * 0.9, fontweight="bold")
    seen = [mix(q, st["no_data"], ALPHA) for q in cfg["colours"]]      # as the map shows them, over its background
    fig.legend(handles=[Patch(fc=q, ec=st["text_secondary"], lw=0.5, label=n) for q, n in zip(seen, names)], loc="upper left",
               bbox_to_anchor=(X / W, 1 - (y + 0.3) / H), ncols=len(names), frameon=False, borderaxespad=0, fontsize=fs * 0.86,
               labelcolor=st["text_primary"], columnspacing=1.6, handletextpad=0.5)

    # one map of each group
    gx, gap = X + MAP + 0.6, 0.62
    gw = (MAP - 2 * gap) / 3
    small = fs * 0.74                                # what each group includes, under its title; the maps stay equal
    what = {g: wrap(lab.get("includes", {}).get(g, ""), gw, small) for g in cfg["groups"]}
    room = 0.36 + max(len(v) for v in what.values()) * small * 1.35 / 72 + (0.08 if any(what.values()) else 0)
    for i, (g, rule) in enumerate(cfg["groups"].items()):
        top = HEAD + i * (gw + gap)
        one = places[places["group"] == g]
        text(gx, top - 0.02, lab["groups"][g], fontsize=fs * 1.1, fontweight="bold")
        text(gx + gw, top + 0.03, lab["count"].format(n=f"{len(one):,}"), fontsize=fs * 0.84, ha="right", color=st["text_secondary"])
        text(gx, top + 0.34, "\n".join(what[g]), fontsize=small, color=st["text_secondary"], linespacing=1.3)
        a = fig.add_axes(rect(gx, top + room, gw, gw - room))
        base(a, polys, box, st)
        a.set_anchor("NW")
        ramp = LinearSegmentedColormap.from_list("g", [mix(rule["color"], st["surface"], 0.22), rule["color"], mix(rule["color"], "#000000", 0.6)])
        if len(one):
            hexagons(a, one, box, cfg["hexagon_m"] * 1.4, [ramp(v) for v in np.linspace(0, 1, len(c))], c)
        for _, bx, by in buildings:
            a.plot(bx, by, "s", ms=4, color=st["text_primary"], mec=st["surface"], mew=0.6, zorder=6)
    # the sentence and the table
    y += 1.05
    big = wrap(info["conclusion"], W - 2 * X, fs * 1.25 * 1.16)
    text(X, y, "\n".join(big), fontsize=fs * 1.25, fontweight="bold", color=cfg["colours"][-1], linespacing=1.35)
    y += len(big) * fs * 1.25 * 1.42 / 72 + 0.4
    low = H - 1.95
    text(X, y, lab["table"], fontsize=fs * 1.2, fontweight="bold")
    text(X, y + 0.42, info["table_note"], fontsize=fs * 0.84, color=st["text_secondary"])
    ty, half = y + 1.2, int(np.ceil(len(table) / 2))
    cols = [*cfg["groups"], "all"]
    tone = {**{g: r["color"] for g, r in cfg["groups"].items()}, "all": cfg["colours"][-2]}
    w = (W - 2 * X - 0.9) / 2
    for part in range(2):
        rows = table.iloc[part * half:(part + 1) * half]
        if rows.empty:
            continue
        x0 = X + part * (w + 0.9)
        t = fig.add_axes(rect(x0, ty, w, low - ty))
        t.set(xlim=(0, w), ylim=(half, -0.75))
        t.axis("off")
        at = [4.3 + 1.42 * q for q in range(5)]
        for q, s in zip(at, [lab["apartments"], *[lab["groups"][g] for g in cfg["groups"]], lab["all"]]):
            t.text(q, -0.12, s.replace(" ", "\n", 1), ha="center", va="bottom", fontsize=fs * 0.74, fontweight="bold", color=st["text_secondary"], linespacing=1.05)
        for r, row in enumerate(rows.to_dict("records")):
            t.plot([0, w], [r + 1, r + 1], color=st["grid"], lw=0.8)
            t.text(0, r + 0.5, short(row["name"], cfg["short_names"]), va="center", fontsize=fs * 0.95, fontweight="bold", color=st["text_primary"])
            t.text(at[0], r + 0.5, f"{row['n']:,}", ha="center", va="center", fontsize=fs * 0.9, color=st["text_secondary"])
            for q, g in zip(at[1:], cols):
                f = mix(tone[g], st["surface"], 0.06 + 0.8 * row[g] / max(table[g].max(), 1))
                t.add_patch(Rectangle((q - 0.66, r + 0.09), 1.32, 0.82, fc=f, lw=0))
                t.text(q, r + 0.5, f"{row[g]:,.0f}", ha="center", va="center", fontsize=fs * 0.95, color=ink(f, st), fontweight="bold" if g == "all" else "normal")

    lines = [info["limits"], " ".join(info["sources"]), f"{tr('How to cite')}: {info['cite']}"]
    per = int((W - 2 * X - 4.6) * 72 / (fs * 0.72 * 0.52))
    fig.text(X / W, 0.35 / H, "\n".join("\n".join(textwrap.wrap(s, per)) for s in lines), fontsize=fs * 0.72, va="bottom",
             color=st["text_secondary"], linespacing=1.4)
    sig = pcfg["signature"]
    fig.text(1 - X / W, 0.35 / H, f"{tr('Map')}: {sig['author']} · ORCID {sig['orcid']}", ha="right", va="bottom", fontsize=fs * 0.75, color=st["text_secondary"])
    draw_logo(fig, info["logo"], X)
    return fig
