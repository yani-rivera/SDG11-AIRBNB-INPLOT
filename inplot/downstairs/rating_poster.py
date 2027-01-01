"""Draw the rating: one row per building, with its number, its dots, a bar by group and its price."""
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

INK, GREY, LINE, OFF = "#191919", "#666666", "#e4e0d6", "#dcd8cd"
W, ROW = 16, 0.78


def draw(r, w, cfg, settings, text, path):
    p = cfg["poster"]
    have = {f.name for f in font_manager.fontManager.ttflist}
    plt.rcParams["font.family"] = next((f for f in p["fonts"] if f in have), "DejaVu Sans")
    priced = "price" in r.columns and r["price"].notna().any()
    names = {g: text["groups"].get(g, g) for g in w.index}
    notes = [(text["how"], GREY), (text["stable"], GREY), (text["care"], GREY)]
    notes = [(textwrap.wrap(s, 135), c) for s, c in notes]
    H = 4.2 + len(r) * ROW + sum(len(s) * 0.25 + 0.1 for s, _ in notes) + 1.75
    fig = plt.figure(figsize=(W, H), facecolor=p["background"])
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set(xlim=(0, W), ylim=(0, H))
    ax.axis("off")
    ax.text(.7, H - .62, p["place"].upper(), fontsize=14.5, fontweight="bold", color=GREY)
    title = ax.text(.7, H - 1.35, text["title"], fontsize=42, fontweight="bold", color=INK)
    wide = title.get_window_extent(fig.canvas.get_renderer()).width / fig.dpi
    title.set_fontsize(42 * min(1, 14.6 / wide))
    ax.text(.7, H - 1.85, text["subtitle"], fontsize=17, color=GREY)
    x = .8
    for g in w.index:
        ax.plot(x, H - 2.4, "s", ms=12, c=cfg["groups"][g]["color"])
        t = ax.text(x + .22, H - 2.47, f"{names[g]} ({w[g] * 100:.0f})", fontsize=14, color=INK)
        x += .22 + t.get_window_extent(fig.canvas.get_renderer()).width / fig.dpi + .5
    y = H - 3.4
    bar, full = 7.0, 5.0 if priced else 6.2
    ax.text(4.15, y, text["score"], fontsize=12.5, color=GREY, ha="center")
    last = 13.0 if priced else 14.5
    ax.text(last, y + .2, text["order"], fontsize=12.5, color=GREY, ha="center")
    ax.text(last, y, text["order_note"], fontsize=10, color=GREY, ha="center")
    if priced:
        ax.text(14.75, y, text["price"], fontsize=12.5, color=GREY, ha="center", linespacing=1.15)
    y -= .55
    for q in r.itertuples():
        ax.plot([.7, 15.3], [y - ROW / 2] * 2, c=LINE, lw=1)
        ax.text(.7, y - .08, q.label, fontsize=16, fontweight="bold", color=INK)
        ax.text(4.15, y - .11, f"{q.rating:.0f}", fontsize=24, fontweight="bold", color=INK, ha="center")
        for k in range(len(settings["bands"]) + 1):
            ax.plot(4.95 + k * .32, y, "o", ms=10, c=INK if k < q.dots else OFF)
        ax.barh(y, full, left=bar, height=.3, color="#efece3")
        left = bar
        for g in w.index:
            part = full * r.at[q.Index, f"group: {g}"] * w[g] / 100
            ax.barh(y, part, left=left, height=.3, color=cfg["groups"][g]["color"])
            left += part
        place = f"{q.place_low}" if q.place_low == q.place_high else f"{q.place_low}–{q.place_high}"
        ax.text(last, y - .07, place, fontsize=13, color=GREY, ha="center")
        if priced:
            ax.text(14.75, y - .08, f"${q.price:.0f}" if q.price == q.price else "–", fontsize=16, ha="center", color=INK)
        y -= ROW
    y -= .1
    for lines, color in notes:
        ax.text(.7, y, "\n".join(lines), fontsize=11.5, color=color, va="top", linespacing=1.3)
        y -= len(lines) * .25 + .1
    ax.text(.7, .95, f"{p['author']} · ORCID {p['orcid']}", fontsize=13, fontweight="bold", color=INK)
    ax.text(.7, .68, p["sources"], fontsize=10.5, color=GREY)
    ax.text(.7, .43, text["cite"], fontsize=10.5, color=GREY)
    if p.get("logo"):
        la = fig.add_axes([14.2 / W, .35 / H, 1.1 / W, .9 / H])
        la.imshow(plt.imread(p["logo"]))
        la.axis("off")
    fig.savefig(path, dpi=p["dpi"], facecolor=p["background"])
    plt.close(fig)
