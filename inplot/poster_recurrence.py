"""Draw the poster of new, steady and not available again apartments: months, two maps, prices and tables."""

import math
import textwrap

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.patheffects as pe  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import to_rgb  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

from inplot import locator as L_  # noqa: E402
from inplot import price_rows as R_  # noqa: E402
from inplot.labels import place  # noqa: E402
from inplot.language import tr  # noqa: E402
from inplot.poster_map import spread  # noqa: E402
from inplot.poster_story import hexagon  # noqa: E402
from inplot.price_rows import ink  # noqa: E402
from inplot.recurrence import GROUPS  # noqa: E402
from inplot.signature import draw_logo  # noqa: E402
from inplot.story import short  # noqa: E402

X = 0.9                                              # inches: margin
ROW1, ROW2, ROW3 = 4.15, 11.2, 19.3                  # top of each row


def paler(c, share):
    return tuple(1 - (1 - v) * share for v in to_rgb(c))


def look(ax, st, grid="y"):
    ax.set_facecolor("none")
    ax.set_axisbelow(True)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, labelsize=st["font_size"] * 0.8, colors=st["text_secondary"])
    if grid:
        ax.grid(axis=grid, color=st["grid"], lw=1)


def draw_months(ax, t, names, col, lab, st):
    """Up: seen before and first time. Down: last time. Written above each month: how many of the known ones were found."""
    fs, top = st["font_size"], t["seen"].max()
    halo = [pe.withStroke(linewidth=4, foreground=st["surface"])]
    for k, r in enumerate(t.itertuples()):
        new, last = (0 if v != v else v for v in (r.first_time, r.last_time))
        ax.bar(k, r.seen - new, width=0.72, color=paler(col["stayed"], 0.75 if r.comparable else 0.22), lw=0)
        ax.bar(k, new, bottom=r.seen - new, width=0.72, color=col["new"], lw=0)
        ax.bar(k, -last, width=0.72, color=col["gone"], lw=0)
        ax.text(k, r.seen + top * 0.015, f"{r.seen:,}", ha="center", va="bottom", fontsize=fs * 0.88, fontweight="bold", color=st["text_primary"])
        for v, y, c in ((new, r.seen - new / 2, col["new"]), (last, -last / 2, col["gone"])):
            if v:
                fits = v > top * 0.05
                ax.text(k, y if fits else y - top * 0.045 * (1 if y > 0 else 1.3), f"{v:.0f}", ha="center", va="center", fontsize=fs * 0.78, color=ink(c, st) if fits else st["text_primary"],
                        path_effects=[] if fits else halo)
        if r.found_pct == r.found_pct:
            ax.text(k, r.seen + top * 0.085, f"{lab['found']} {r.found_pct:.0f}", ha="center", va="bottom", fontsize=fs * 0.68, color=st["text_secondary"])
    ax.axhline(0, color=st["text_primary"], lw=1.2)
    ax.set_xticks(range(len(t)), names, fontsize=fs * 0.86)
    ax.set_yticks([])
    ax.set_xlim(-0.55, len(t) - 0.45)
    ax.set_ylim(-(np.nanmax(t["last_time"]) * 1.12 if t["last_time"].notna().any() else 1), top * 1.17)
    look(ax, st, None)


def draw_times(ax, times, k, col, lab, st):
    fs = st["font_size"]
    n = times[times > 0].value_counts().reindex(range(1, k + 1), fill_value=0)
    ax.bar(n.index, n.values, width=0.74, color=paler(col["stayed"], 0.75), lw=0)
    for x, v in n.items():
        ax.text(x, v + n.max() * 0.015, f"{v:,}", ha="center", va="bottom", fontsize=fs * 0.82, fontweight="bold", color=st["text_primary"])
    look(ax, st, None)
    ax.set_yticks([])
    ax.set_xticks(range(1, k + 1))
    ax.set_xlabel(lab["times_axis"], fontsize=fs * 0.82, color=st["text_secondary"])
    ax.set_ylim(0, n.max() * 1.1)


def draw_map(ax, over, side, polys, m, key, colour, box, top, cfg, st):
    """One hexagon per neighborhood: size and number = listings of this group; colour = their share of the neighborhood."""
    fs = st["font_size"]
    polys.plot(ax=ax, color=st["no_data"], linewidth=0)
    ax.set(xlim=(box[0], box[2]), ylim=(box[1], box[3]))
    ax.set_aspect("equal")
    ax.axis("off")
    over.set(xlim=(0, side), ylim=(side, 0))
    over.axis("off")
    m = m[m[key] > 0].sort_values(key, ascending=False)
    p = m.geometry.representative_point()
    inside = p.x.between(box[0], box[2]) & p.y.between(box[1], box[3])
    m, p = m[inside], p[inside]
    if m.empty:
        return
    size = [max(cfg["largest_hexagon_pt"] * math.sqrt(v / top), fs * 0.75) for v in m[key]]
    pos = spread(np.c_[p.x - box[0], box[3] - p.y] / (box[2] - box[0]) * side * 72, [s * 1.08 for s in size], gap=0.6) / 72
    halo, named = [pe.withStroke(linewidth=3.5, foreground=st["surface"])], []
    for (x, y), s, r in zip(pos, size, m.itertuples()):
        v = getattr(r, key)
        c = paler(colour, 0.3 + 0.7 * min(v / r.total / 0.6, 1))
        hexagon(over, x, y, s, fc=c, ec=st["surface"], lw=1, zorder=5)
        if s > fs * 1.35:
            over.text(x, y, f"{v}", ha="center", va="center_baseline", fontsize=min(s * 0.33, fs), fontweight="bold", color=ink(c, st), zorder=6)
        if len(named) < cfg["names_per_map"]:
            named.append((x, y, s, short(r.name, cfg["short_names"])))
    for x, y, name, line in place(named, [(q[0], q[1], s) for q, s in zip(pos, size)], fs * 0.8, (0.05, 0.05, side - 0.05, side - 0.05)):
        if line:
            over.plot(*zip(*line), color=st["text_primary"], lw=1.2, zorder=7, path_effects=halo)
        over.text(x, y, name, ha="center", va="center", fontsize=fs * 0.8, fontweight="bold", color=st["text_primary"], zorder=8, path_effects=halo)


def draw_table(ax, t, w, h, names_w, col, lab, st):
    """t: name and the columns of labels.columns. Inches from the top left."""
    fs = st["font_size"]
    ax.set(xlim=(0, w), ylim=(h, 0))
    ax.axis("off")
    keys = list(lab["columns"])
    cw, head = (w - names_w) / len(keys), 0.62
    rh = min((h - head) / max(len(t), 1), 0.42)
    for j, k in enumerate(keys):
        ax.text(names_w + (j + 0.5) * cw, head - 0.1, lab["columns"][k], ha="center", va="bottom", fontsize=fs * 0.68, fontweight="bold", color=st["text_secondary"], linespacing=1.05)
    for i, r in enumerate(t.to_dict("records")):
        y = head + i * rh
        ax.text(names_w - 0.12, y + rh / 2, r["name"], ha="right", va="center", fontsize=fs * 0.82, color=st["text_primary"])
        for j, k in enumerate(keys):
            v, c, bold = r[k], None, k in ("total", "balance")
            if k in GROUPS:
                c = paler(col[k], 0.12 + 0.78 * min(v / max(r["total"], 1) / 0.7, 1)) if v else None
            s = ("–" if v != v else f"${v:.0f}") if k.startswith("price") else f"{v:+d}".replace("-", "−") if k == "balance" and v else f"{v:,}"
            if c is not None:
                ax.add_patch(Rectangle((names_w + j * cw + 0.03, y + 0.02), cw - 0.06, rh - 0.04, fc=c, lw=0))
            ax.text(names_w + (j + 0.5) * cw, y + rh / 2, s, ha="center", va="center", fontsize=fs * 0.82, fontweight="bold" if bold else "normal", color=ink(c, st) if c is not None else st["text_primary"])


def draw(polys, m, t, months, tables, info, cfg, pcfg):
    """m: neighborhoods with the listings of each group; t: one row per listing; months: by month; tables: (neighborhoods, buildings)."""
    st, lab, col, fs = pcfg["style"], cfg["labels"], cfg["colours"], pcfg["style"]["font_size"]
    plt.rcParams.update({"font.family": "sans-serif", "text.parse_math": False})
    W, H = cfg["size_in"]
    fig = plt.figure(figsize=(W, H), facecolor=st["surface"])

    def rect(x, y, w, h):
        return [x / W, 1 - (y + h) / H, w / W, h / H]

    def text(x, y, s, **k):
        return fig.text(x / W, 1 - y / H, s, **{"va": "top", "color": st["text_primary"], **k})

    def block(x, y, w, title, note):
        """A title and its note; returns where the drawing can start."""
        text(x, y, title, fontsize=fs * 1.15, fontweight="bold")
        lines = textwrap.wrap(note, int(w * 72 / (fs * 0.8 * 0.53)))
        text(x, y + 0.38, "\n".join(lines), fontsize=fs * 0.8, color=st["text_secondary"], linespacing=1.35)
        return y + 0.38 + len(lines) * fs * 0.8 * 1.38 / 72 + 0.1

    text(X, 0.55, lab["title"], fontsize=fs * 2.8, fontweight="bold")
    text(X, 1.45, info["subtitle"], fontsize=fs * 1.3)
    text(X, 2.05, info["conclusion"], fontsize=fs * 1.12, fontweight="bold")
    x, y = X, 2.62
    for k in GROUPS:                                 # one legend for the whole poster
        fig.patches.append(Rectangle((x / W, 1 - (y + 0.2) / H), 0.3 / W, 0.2 / H, transform=fig.transFigure, fc=col[k], lw=0))
        q = text(x + 0.4, y + 0.1, lab["groups"][k], fontsize=fs * 0.92, va="center")
        x += 0.4 + q.get_window_extent(fig.canvas.get_renderer()).width / fig.dpi + 0.5
    text(X, 3.0, "\n".join(textwrap.wrap(info["definitions"], int((W - 2 * X - 4.6) * 72 / (fs * 0.8 * 0.53)))), fontsize=fs * 0.8, color=st["text_secondary"], linespacing=1.35)
    loc = L_.settings(pcfg)
    if loc["show"]:
        L_.draw(fig.add_axes(rect(W - X - 4.2, 0.3, 4.2, 2.15)), info["city"], info["box"], [], loc, st)
        text(W - X, 2.52, L_.caption(info["box"], loc), ha="right", fontsize=fs * 0.68, color=st["text_secondary"])

    left = 14.4                                      # row 1: months, and how many times
    a = block(X, ROW1, left, lab["months"], info["months_note"] + " " + lab["found_note"])
    draw_months(fig.add_axes(rect(X, a, left, ROW2 - a - 0.75)), months, info["month_names"], col, lab, st)
    x = X + left + 0.9
    a = block(x, ROW1, W - X - x, lab["times"], info["times_note"])
    draw_times(fig.add_axes(rect(x, a, W - X - x, ROW2 - a - 0.95)), t["times"], info["k"], col, lab, st)

    side, gap = 6.7, 0.45                            # row 2: two maps, and the prices
    top = max(int(m["new"].max()), int(m["gone"].max()), 1)
    for i, k in enumerate(("new", "gone")):
        x = X + i * (side + gap)
        text(x, ROW2, lab[f"map_{k}"], fontsize=fs * 1.15, fontweight="bold")
        draw_map(fig.add_axes(rect(x, ROW2 + 0.5, side, side)), fig.add_axes(rect(x, ROW2 + 0.5, side, side)), side, polys, m, k, col[k], info["box"], top, cfg, st)
    text(X, ROW2 + 0.5 + side + 0.12, lab["map_note"], fontsize=fs * 0.8, color=st["text_secondary"])
    x = X + 2 * side + gap + 0.9
    a = block(x, ROW2, W - X - x, lab["price"], lab["price_note"])
    names_w = 2.55
    gx = fig.add_axes(rect(x + names_w, a + 0.1, W - X - x - names_w, side - (a - ROW2) - 0.1))
    data = [(t.loc[t["group"] == k, "price"].dropna(), col[k]) for k in GROUPS]
    R_.draw(gx, data, st, pcfg["whisker_iqr"], pcfg.get("points_up_to", R_.UP_TO), pcfg["min_listings"], fs * 0.86)
    gx.axvline(t["price"].median(), color=st["text_secondary"], lw=1.1, ls=(0, (4, 4)), zorder=0)
    gx.set_yticks(range(4), [f"{lab['groups'][k]}\nn={len(v):,}" for k, (v, _) in zip(GROUPS, data)])
    gx.set_ylim(3.6, -0.6)
    look(gx, st, "x")
    gx.tick_params(axis="y", labelsize=fs * 0.86, colors=st["text_primary"])
    gx.set_xlabel(pcfg["labels"].get("usd_axis", "USD per night"), fontsize=fs * 0.82, color=st["text_secondary"])

    half = (W - 2 * X - 0.9) / 2                     # row 3: the tables
    note = info["table_note"]
    for i, (key, tab) in enumerate(zip(("table", "table_b"), tables)):
        if len(tab):
            x = X + i * (half + 0.9)
            text(x, ROW3, lab[key], fontsize=fs * 1.15, fontweight="bold")
            draw_table(fig.add_axes(rect(x, ROW3 + 0.8, half, H - 2.35 - ROW3 - 0.8)), tab, half, H - 2.35 - ROW3 - 0.8, 3.0, col, lab, st)
    text(X, ROW3 + 0.4, note, fontsize=fs * 0.8, color=st["text_secondary"])

    lines = [info["limits"], " ".join(info["sources"]), f"{tr('How to cite')}: {info['cite']}"]
    per = int((W - 2 * X - 4.6) * 72 / (fs * 0.72 * 0.52))
    text(X, H - 0.35, "\n".join("\n".join(textwrap.wrap(s, per)) for s in lines), va="bottom", fontsize=fs * 0.72, color=st["text_secondary"], linespacing=1.45)
    sig = pcfg["signature"]
    text(W - X, H - 0.35, f"{tr('Map')}: {sig['author']} · ORCID {sig['orcid']}", ha="right", va="bottom", fontsize=fs * 0.75, color=st["text_secondary"])
    draw_logo(fig, info["logo"], X)
    return fig
