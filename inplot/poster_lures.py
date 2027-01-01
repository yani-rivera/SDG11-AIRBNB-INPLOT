"""Draw the promises poster: map, table of shares and small maps."""

import textwrap

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import to_hex, to_rgb  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402

from inplot.palettes.chart_style import contrast  # noqa: E402
from inplot import locator as L_  # noqa: E402
from inplot.language import pick  # noqa: E402
from inplot.poster_map import spread  # noqa: E402
from inplot.signature import draw_logo  # noqa: E402


def mix(c, bg, share):
    return to_hex(np.array(to_rgb(bg)) * (1 - share) + np.array(to_rgb(c)) * share)


def shade(c, v, st):
    """Stronger colour = more common; full colour from 60 in 100."""
    return st["surface"] if v <= 0 else mix(c, st["surface"], 0.12 + 0.88 * min(v / 0.6, 1))


def base_map(ax, polys, extent, st):
    polys.plot(ax=ax, color=st["no_data"], linewidth=0, zorder=1)
    ax.set_xlim(extent[0], extent[2])
    ax.set_ylim(extent[1], extent[3])
    ax.set_aspect("equal")
    ax.axis("off")


def draw_map(ax, polys, m, extent, cfg, st):
    fs = st["font_size"]
    m.plot(ax=ax, color=[mix(cfg["kinds"][k]["color"], st["surface"], 0.75) if k else st["outline"] for k in m["top_kind"]],
           edgecolor=st["surface"], linewidth=0.8, zorder=2)
    base_map(ax, polys, extent, st)
    ax.apply_aspect()
    pt = 72 / ax.figure.dpi
    a = np.array([(p.x, p.y) for p in m.geometry.representative_point()])
    d = fs * 1.7
    pos = ax.transData.inverted().transform(spread(ax.transData.transform(a) * pt, [d] * len(m)) / pt)
    for (x0, y0), (x, y), num in zip(a, pos, m["number"]):
        ax.plot([x0, x], [y0, y], color=st["text_primary"], lw=0.9, zorder=3)
        ax.plot(x, y, "o", ms=d, mfc=st["surface"], mec=st["text_primary"], mew=1.2, zorder=4)
        ax.text(x, y, str(num), ha="center", va="center_baseline", fontsize=fs * 0.85, fontweight="bold",
                color=st["text_primary"], zorder=5)


def draw_table(ax, city, s, n_city, names, cfg, st, say, tr):
    """Rows: city and neighborhoods; columns: promises. Every cell says how many in 100."""
    fs = st["font_size"]
    rows = [(say["city"], n_city, city["share"])] + [(f"{r['number']}  {r['neighborhood']}", r["n_listings"], r) for _, r in s.iterrows()]
    small = min(1.0, 21 / len(rows))
    for y, (label, n, v) in enumerate(rows):
        for x, name in enumerate(names):
            val = float(v[name])
            c = shade(cfg["kinds"][city.loc[name, "kind"]]["color"], val, st)
            ax.add_patch(Rectangle((x, y), 1, 1, fc=c, ec=st["surface"], lw=1.6))
            ink = max((st["surface"], st["text_primary"]), key=lambda k: contrast(k, c))
            ax.text(x + 0.5, y + 0.5, f"{val * 100:.0f}" if val else "·", ha="center", va="center", fontsize=fs * 0.86 * small,
                    color=ink if val else st["text_secondary"])
        ax.text(-0.12, y + 0.5, f"{label}  (n={n:,})", ha="right", va="center", fontsize=fs * 0.86 * small,
                fontweight="bold" if y == 0 else "normal", color=st["text_primary"])
    ax.axhline(1, color=st["text_primary"], lw=1.2)
    for x, name in enumerate(names):
        ax.text(x + 0.35, -0.12, tr[name], ha="left", va="bottom", rotation=40, rotation_mode="anchor", fontsize=fs * 0.84,
                fontweight="bold", color=cfg["kinds"][city.loc[name, "kind"]]["color"])
    ax.set_xlim(0, len(names))
    ax.set_ylim(len(rows), 0)
    ax.axis("off")


def fill_frame(extent, ratio, most=1.35):
    """Shows more city above and below, so the big map fills its place (height / width = ratio)."""
    x0, y0, x1, y1 = extent
    extra = max(min((x1 - x0) * ratio, (y1 - y0) * most) - (y1 - y0), 0) / 2
    return x0, y0 - extra, x1, y1 + extra


def not_in_table(s, names, say, tr):
    """Neighborhoods coloured by a promise that has no column in the table: says which one it is."""
    r = s[(s["top_promise"] != "") & ~s["top_promise"].isin(names)]
    return [say["why"].format(num=x["number"], place=x["neighborhood"], promise=tr[x["top_promise"]], v=x[x["top_promise"]] * 100) for _, x in r.iterrows()]


def draw(polys, m, s, city, n_city, extent, info, cfg, pcfg, say, tr):
    """say: the fixed words (language.words); tr: catalog name -> name on the poster."""
    st, lab, fs = pcfg["style"], cfg["labels"], pcfg["style"]["font_size"]
    plt.rcParams.update({"font.family": "sans-serif", "text.parse_math": False})
    names = city.index[:cfg["top_lures"]].tolist()
    minis = names[:cfg["small_maps"]]
    W, X, head, main, foot = 24, 0.9, 2.9, 12.2, 1.75
    span = (extent[3] - extent[1]) / (extent[2] - extent[0])
    gap = 0.5
    mw = (W - 2 * X - gap * (max(len(minis), 1) - 1)) / max(len(minis), 1)
    mini = min(mw * span, 6) + 1.5 if minis else 0
    H = head + main + mini + foot
    left = 10.6
    why = not_in_table(s, names, say, tr)
    cols = 2 if max(map(len, why), default=0) <= 46 else 1
    lines = -(-len(why) // cols)
    room = main - 1.4 - (0.45 + 0.3 * lines if why else 0)        # height left for the big map
    big = fill_frame(extent, room / left)
    map_h = min(left * (big[3] - big[1]) / (big[2] - big[0]), room)
    fig = plt.figure(figsize=(W, H), facecolor=st["surface"])

    def rect(x, y, w, h):
        return [x / W, 1 - (y + h) / H, w / W, h / H]

    def text(x, y, t, **k):
        return fig.text(x / W, 1 - y / H, t, **{"va": "top", "color": st["text_primary"], **k})

    title = text(X, 0.55, lab["title"], fontsize=fs * 2.6, fontweight="bold")
    wide = title.get_window_extent(fig.canvas.get_renderer()).width / fig.dpi
    title.set_fontsize(fs * 2.6 * min(1, (W - 2 * X - 5.0) / wide))      # never under the locator
    text(X, 1.45, lab["subtitle"].format(n=n_city, period=info["period"]), fontsize=fs * 1.4)
    text(X, 2.0, lab["how_to_read"], fontsize=fs, style="italic", color=st["text_secondary"])
    loc = L_.settings(pcfg)
    if loc["show"]:
        q = m.geometry.representative_point()
        L_.draw(fig.add_axes(rect(W - X - 4.2, 0.3, 4.2, 2.15)), info["city"], big, list(zip(q.x, q.y)), loc, st)
        fig.text(1 - X / W, 1 - 2.52 / H, L_.caption(big, loc), ha="right", va="top", fontsize=fs * 0.68, color=st["text_secondary"])

    ax = fig.add_axes(rect(X, head + 0.1, left, map_h))
    ax.set_anchor("N")
    draw_map(ax, polys, m, big, cfg, st)
    kinds = [k for k in cfg["kinds"] if k in set(city["kind"])]
    fig.legend(handles=[Patch(fc=mix(cfg["kinds"][k]["color"], st["surface"], 0.75), label=cfg["kinds"][k]["label"]) for k in kinds]
               + [Patch(fc=st["no_data"], label=say["few"].format(n=cfg["min_listings"]))]
               + ([Patch(fc=st["outline"], label=say["few_color"].format(n=cfg.get("min_promise", 1)))] if (s["top_kind"] == "").any() else []),
               loc="upper left", bbox_to_anchor=(X / W, 1 - (head + 0.35 + map_h) / H), ncols=4, frameon=False, fontsize=fs * 0.9,
               labelcolor=st["text_primary"], borderaxespad=0, columnspacing=1.6)
    if why:
        text(X, head + 0.85 + map_h, say["not_in_table"],
             fontsize=fs * 0.84, color=st["text_secondary"])
    for i, t in enumerate(why):
        text(X + (i % cols) * left / 2, head + 1.17 + map_h + 0.3 * (i // cols), t, fontsize=fs * 0.84)
    text(X + left + 0.6, head, lab["table"], fontsize=fs * 1.15, fontweight="bold")
    draw_table(fig.add_axes(rect(X + left + 4.9, head + 1.95, W - 2 * X - left - 5.7, main - 2.75)), city, s, n_city, names, cfg, st, say, tr)

    for i, name in enumerate(minis):
        x, y, c = X + i * (mw + gap), head + main, cfg["kinds"][city.loc[name, "kind"]]["color"]
        text(x, y, tr[name], fontsize=fs * 1.2, fontweight="bold", color=c)
        text(x, y + 0.36, say["mini"].format(n=city.loc[name, "listings"], v=city.loc[name, "share"] * 100), fontsize=fs * 0.88,
             color=st["text_secondary"])
        ax = fig.add_axes(rect(x, y + 0.75, mw, mini - 1.3))
        ax.set_anchor("NW")
        m.plot(ax=ax, color=[shade(c, v, st) for v in m[name]], edgecolor=st["outline"], linewidth=0.5, zorder=2)
        base_map(ax, polys, extent, st)

    ties = [f"{r['neighborhood']} ({', '.join(tr[n] for n in r['tied'])})" for _, r in s.iterrows() if r["tied"]]
    tied = " " + say["tie"].format(places="; ".join(ties)) if ties else ""
    skipped = " " + say["skipped"].format(months=info["skipped"]) if info["skipped"] else ""
    foot_l = [f"{lab['limits']} {pick(say, 'no_title', info['no_title']).format(n=info['no_title'])} {pick(say, 'off_map', info['off_map']).format(n=info['off_map'])}{tied}{skipped}",
              f"{info['data']} {say['neighborhoods']}: {info['gis_source']}. {info['city_source']}{say['stronger']}",
              f"{say['cite']}: {info['cite']}"]
    per = int((W - 2 * X - 4.6) * 72 / (fs * 0.72 * 0.52))
    fig.text(X / W, 0.35 / H, "\n".join("\n".join(textwrap.wrap(t, per)) for t in foot_l), fontsize=fs * 0.72, va="bottom",
             color=st["text_secondary"], linespacing=1.45)
    sig = pcfg["signature"]
    fig.text(1 - X / W, 0.35 / H, f"{say['map']}: {sig['author']} · ORCID {sig['orcid']}", ha="right", va="bottom", fontsize=fs * 0.75,
             color=st["text_secondary"])
    draw_logo(fig, info.get("logo"), X)
    return fig
