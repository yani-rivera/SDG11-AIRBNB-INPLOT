"""Draw the table: one row for each building, one mark for each kind of place."""
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

from .on_foot import ASK, NO, YES
from .poster import GREY, INK, MALL, W, draw_foot

ROW, LINE = .74, "#e4e0d6"


def mark(ax, x, y, answer, color, r=.2):
    if answer == YES:
        ax.add_patch(plt.Circle((x, y), r, fc=color, ec="none"))
        ax.plot([x - r * .45, x - r * .1, x + r * .5], [y, y - r * .38, y + r * .38], c="white", lw=2.6, solid_capstyle="round", solid_joinstyle="round")
    elif answer == NO:
        ax.plot([x - r * .6, x + r * .6], [y, y], c=GREY, lw=2.6, solid_capstyle="round")
    else:
        ax.add_patch(plt.Circle((x, y), r, fc="none", ec="#aaa69b", lw=1.4, ls=(0, (3, 2))))
        ax.text(x, y - .01, "?", fontsize=13, color=GREY, ha="center", va="center")


def draw(result, near, kinds, cfg, text, path):
    p = cfg["poster"]
    have = {f.name for f in font_manager.fontManager.ttflist}
    plt.rcParams["font.family"] = next((f for f in p["fonts"] if f in have), "DejaVu Sans")
    rows = result.pivot(index="label", columns="kind", values="answer")[kinds]
    rows = rows.loc[sorted(rows.index, key=str.casefold)]
    of = result.drop_duplicates("label").set_index("label").building
    color = {c: g["color"] for g in cfg["groups"].values() for c in g["columns"]}
    notes = [(textwrap.wrap(s, 150), c, w) for s, c, w in ((text["order"], INK, "bold"), (text["how"], INK, "normal"), (text["care"], GREY, "normal"))]
    H = 4.05 + len(rows) * ROW + sum(len(n) * .25 + .08 for n, _, _ in notes) + 2.15
    fig = plt.figure(figsize=(W, H), facecolor=p["background"])
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set(xlim=(0, W), ylim=(0, H))
    ax.axis("off")

    def width(t):
        return t.get_window_extent(fig.canvas.get_renderer()).width / fig.dpi
    ax.text(.7, H - .62, p["place"].upper(), fontsize=14.5, fontweight="bold", color=GREY)
    for y, s, size, w, c in ((H - 1.35, text["title"], 44, "bold", INK), (H - 1.87, text["subtitle"], 18, "normal", GREY)):
        t = ax.text(.7, y, s, fontsize=size, fontweight=w, color=c)
        t.set_fontsize(size * min(1, 14.6 / width(t)))
    x = .9
    for a in (YES, NO, ASK):
        if (result.answer == a).any():
            mark(ax, x, H - 2.4, a, INK, .16)
            x += .3 + width(ax.text(x + .28, H - 2.46, text[a], fontsize=14, color=INK)) + .5
    xs = [4.2 + i * 1.22 for i in range(len(kinds))]
    y = H - 3.3
    for k, x in zip(kinds, xs):
        ax.text(x, y, p["names"].get(k, k).replace(" ", "\n", 1), fontsize=12.5, color=GREY, ha="center", linespacing=1.05)
    ax.text(12.75, y, text["mall"], fontsize=12.5, color=GREY)
    y -= .55
    for label, r in rows.iterrows():
        ax.plot([.7, 15.3], [y - ROW / 2] * 2, c=LINE, lw=1)
        ax.text(.7, y - .08, label, fontsize=16, fontweight="bold", color=INK)
        for k, x in zip(kinds, xs):
            mark(ax, x, y, r[k], color[k])
        m = near.get(of[label], [])
        for i, q in enumerate(m[:2]):
            at = y + (.13 if len(m) > 1 else 0) - .27 * i
            ax.plot(12.85, at, "D", ms=7, c=MALL, mec=INK, mew=1)
            ax.text(13.05, at - .06, q.label, fontsize=13, color=INK)
        y -= ROW
    y -= .02
    for lines, c, w in notes:
        ax.text(.7, y, "\n".join(lines), fontsize=11.5, color=c, fontweight=w, va="top", linespacing=1.3)
        y -= len(lines) * .25 + .08
    draw_foot(fig, ax, p, y - .08, H)
    fig.savefig(path, dpi=p["dpi"], facecolor=p["background"])
    plt.close(fig)
