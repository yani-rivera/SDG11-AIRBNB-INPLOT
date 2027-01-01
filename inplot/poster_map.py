"""Draw a poster from panels: price maps with listing circles, and graphs in the same colours."""

import math
import textwrap

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.patheffects as pe  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from colorspacious import deltaE  # noqa: E402
from matplotlib.colors import to_rgb  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

from inplot.palettes import get_palette  # noqa: E402
from inplot.palettes.chart_style import contrast  # noqa: E402
from inplot import hexagons as H_  # noqa: E402
from inplot import hexagons3d as H3  # noqa: E402
from inplot import hexagons_bivariate as HB  # noqa: E402
from inplot import locator as L_  # noqa: E402
from inplot import wages as W_  # noqa: E402
from inplot import far_building as F_  # noqa: E402
from inplot import price_rows as R_  # noqa: E402
from inplot import waves as V  # noqa: E402
from inplot.language import tr  # noqa: E402
from inplot.signature import draw_logo  # noqa: E402
from inplot.story import short  # noqa: E402


def whole(v) -> float:
    return float(f"{v:.0f}")


class Scale:
    """Price classes and circle sizes, shared by every panel and every poster of a run."""

    def __init__(self, medians, max_n: int, cfg: dict, library):
        step = cfg["class_step_usd"]                 # equal steps: small differences look small
        medians = [whole(v) for v in medians]
        lo = math.floor(min(medians) / step) * step
        hi = math.floor(max(medians) / step) * step + step
        top = cfg.get("last_class_usd", 80)          # one last colour for everything from here up: a few dear places do not fade the rest
        self.open = bool(top) and lo < top < hi
        hi = lo + math.ceil((top - lo) / step) * step + step if self.open else hi
        self.edges = np.arange(lo, hi + step / 2, step)
        n = len(self.edges) - 1
        spec, rng = cfg["palette"]["spec"], tuple(cfg["palette"].get("ramp_range", (0.0, 1.0)))
        pal = get_palette(spec, library, n=101, ramp_range=rng)
        ramp = pal.colors
        if contrast(ramp[0], "#000000") < contrast(ramp[-1], "#000000"):
            ramp = ramp[::-1]                        # light = cheap, dark = dear
        bg = cfg["style"]["no_data"]                 # skip light colours that look like the empty city
        while len(ramp) > 50 and deltaE(to_rgb(ramp[0]), to_rgb(bg), input_space="sRGB1") < 16:
            ramp = ramp[1:]
        self.cols = [ramp[round(k)] for k in np.linspace(0, len(ramp) - 1, n)] if n > 1 else [ramp[len(ramp) // 2]]
        self.spec, self.max_n = pal.spec_id, max_n
        self.max_pt, self.min_pt = cfg["map"]["circle_max_pt"], cfg["style"]["font_size"] * 1.05
        self.floor_n = int(max_n * (self.min_pt / self.max_pt) ** 2)      # up to here circles have the smallest size

    def color(self, v):
        return self.cols[self.index(v)]

    def index(self, v) -> int:
        """The class of a price, in whole dollars as it is written: $60 is never in $50–60."""
        return int(np.clip(np.searchsorted(self.edges, whole(v), side="right") - 1, 0, len(self.cols) - 1))

    def names(self) -> list[str]:
        out = [f"${a:g}–{b:g}" for a, b in zip(self.edges, self.edges[1:])]
        return [*out[:-1], tr("${a:g} or more").format(a=self.edges[-2])] if self.open else out

    def size(self, n):
        return max(self.max_pt * math.sqrt(n / self.max_n), self.min_pt)      # area = listings


def _ink_on(c, st):
    return max((st["surface"], st["text_primary"]), key=lambda k: contrast(k, c))


def draw_layer(ax, g, spec, st, fs):
    kind = set(g.geom_type)
    c, w = spec.get("color", st["text_secondary"]), float(spec.get("width", 1.0))
    if kind & {"Point", "MultiPoint"}:
        g.plot(ax=ax, color=c, marker="*", markersize=(fs * 1.2) ** 2, edgecolor=st["surface"], zorder=7)
    elif kind & {"Polygon", "MultiPolygon"}:
        g.plot(ax=ax, color=c, linewidth=0, zorder=2.5)
    else:
        g.plot(ax=ax, color=c, linewidth=w, zorder=3)
    if spec.get("label_column"):
        for geom, name in zip(g.geometry, g[spec["label_column"]]):
            p = geom.representative_point()
            ax.annotate(str(name), (p.x, p.y), xytext=(fs * 0.8, 0), textcoords="offset points", va="center",
                        fontsize=fs * 0.85, color=st["text_primary"], zorder=8, annotation_clip=True,
                        path_effects=[pe.withStroke(linewidth=4, foreground=st["surface"])])


def spread(anchors, sizes, gap=3.0, rounds=400):
    """Move circles apart until none overlap, staying as close as possible to their neighborhood (in points)."""
    p0 = np.asarray(anchors, float)
    p, r = p0.copy(), np.asarray(sizes, float) / 2
    p += np.random.default_rng(0).normal(0, 0.01, p.shape)      # fixed seed: same poster every run
    for k in range(rounds):
        p += (p0 - p) * 0.05 * (1 - k / rounds)
        clear = True
        for a in range(len(p)):
            for b in range(a + 1, len(p)):
                v = p[b] - p[a]
                d = float(np.hypot(*v)) or 1e-6
                need = r[a] + r[b] + gap
                if d < need - 0.05:
                    clear = False
                    w = r[a] ** 2 / (r[a] ** 2 + r[b] ** 2)      # the smaller circle moves more
                    p[a] -= v / d * (need - d) * (1 - w)
                    p[b] += v / d * (need - d) * w
        if clear and k > rounds / 2:
            break
    return p


def draw_map(ax, m, extent, layers, sc, cfg, numbered, base=None):
    """base: neighborhoods to draw under the circles when m holds buildings (points)."""
    st, fs = cfg["style"], cfg["style"]["font_size"]
    if base is not None:
        used = base["uid"].isin(m["SDG11UID"])
        base[~used].plot(ax=ax, color=st["no_data"], linewidth=0, zorder=1)
        if used.any():
            base[used].plot(ax=ax, color=st["outline"], linewidth=0, alpha=0.75, zorder=1.5)
        if cfg.get("show_waves"):
            V.draw(ax, m, V.settings(cfg))
        few = m[~m["price_shown"]]
        ax.plot(few.geometry.x, few.geometry.y, "o", ms=5, mfc=st["surface"], mec=st["text_secondary"], ls="none", zorder=3)
    has, shown = m["n_listings"] > 0, m["price_shown"]
    # no outlines on the rest of the city: with block-level polygons they would hide the colours
    if base is None:
        m[~has].plot(ax=ax, color=st["no_data"], linewidth=0, zorder=1)
    if base is None and (has & ~shown).any():
        m[has & ~shown].plot(ax=ax, color=st["surface"], edgecolor=st["outline"], hatch="////", linewidth=0.8, zorder=1.5)
    s = m[shown].sort_values("n_listings", ascending=False)
    if len(s) and base is None:
        s.plot(ax=ax, color=[sc.color(v) for v in s["median"]], edgecolor=st["surface"], linewidth=0.8, zorder=2)
    for spec, g in layers:
        draw_layer(ax, g, spec, st, fs)
    ax.set_xlim(extent[0], extent[2])
    ax.set_ylim(extent[1], extent[3])
    ax.set_aspect("equal")
    ax.axis("off")
    if base is not None and cfg.get("show_waves"):
        V.scale_bar(ax, m, V.settings(cfg), st)
        V.ring_labels(ax, m, V.settings(cfg), st)
    if not len(s):
        return
    ax.apply_aspect()                              # final frame, so distances in points are right
    pt = 72 / ax.figure.dpi
    anchors = np.array([(p.x, p.y) for p in s.geometry.representative_point()])
    sizes = [sc.size(n) for n in s["n_listings"]]
    xy = spread(ax.transData.transform(anchors) * pt, sizes)
    if base is not None and cfg.get("show_waves"):  # room for the names: at least one line of text apart
        for k in range(200):
            moved = False
            for i in np.argsort(xy[:, 1]):
                for j in range(len(xy)):
                    dx, dy = abs(xy[j, 0] - xy[i, 0]), xy[j, 1] - xy[i, 1]
                    need = (sizes[i] + sizes[j]) / 2 + 2 if dx < (sizes[i] + sizes[j]) / 2 else fs * 1.4
                    if j != i and (dy > 0 or (dy == 0 and j > i)) and dx < fs * 9 and dy < max(need, fs * 1.4) - 0.05:
                        step = (max(need, fs * 1.4) - dy) / 2
                        xy[j, 1] += step
                        xy[i, 1] -= step
                        moved = True
            if not moved:
                break
    pos = ax.transData.inverted().transform(xy / pt)
    exact = s["position"].eq("exact") if base is not None else [True] * len(s)
    for (x0, y0), (x, y), d, num, med, ok in zip(anchors, pos, sizes, s["uid"] if cfg.get("show_waves") else s["number"], s["median"], exact):
        waves = base is not None and cfg.get("show_waves")
        fc = V.settings(cfg)["color"] if waves else sc.color(med)      # the circle can cover its whole neighborhood
        if waves:
            ax.annotate(num, (x, y), xytext=(d / 2 + 5, 0), textcoords="offset points", va="center", fontsize=fs,
                        fontweight="bold", color=st["text_primary"], zorder=8,
                        path_effects=[pe.withStroke(linewidth=4, foreground=st["surface"])])
        if np.hypot(*(ax.transData.transform((x, y)) - ax.transData.transform((x0, y0)))) * pt > d / 2:
            ax.plot([x0, x], [y0, y], color=st["text_primary"], lw=1.1, zorder=4)
            ax.plot(x0, y0, "o", ms=4, color=st["text_primary"], zorder=4)
        ax.plot(x, y, "o", ms=d, mfc=fc, mec=st["text_primary"] if ok else st["surface"],
                mew=1.6 if base is not None else 1.2, zorder=5)
        if numbered:
            ax.text(x, y, str(num), ha="center", va="center_baseline", fontsize=min(fs * 0.85, d * 0.62),
                    fontweight="bold", color=_ink_on(fc, st), zorder=6)


def _axis_look(ax, st, grid):
    ax.set_facecolor("none")
    ax.grid(axis=grid, color=st["grid"], lw=1)
    ax.set_axisbelow(True)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, labelsize=st["font_size"] * 0.88, colors=st["text_secondary"])


def row_count(d: dict, cfg: dict) -> int:
    n, keep = int(d["table"]["price_shown"].sum()), cfg.get("graph_rows", "all")
    return 1 + (n if keep == "all" else min(n, int(keep)))


def row_names(rows, cfg: dict) -> dict:
    """{uid: name}: without "Colonia", unless two would be called the same."""
    if cfg.get("by") == "building":
        return dict(zip(rows["uid"], rows["neighborhood"]))
    new = [short(n, cfg.get("short_names", ["Colonia ", "Residencial "])) for n in rows["neighborhood"]]
    return {u: n if new.count(n) == 1 else full for u, n, full in zip(rows["uid"], new, rows["neighborhood"])}


def draw_rows(ax, listings, t, sc, cfg, kind):
    """box: price per listing, one row per neighborhood; bar: number of listings."""
    st, fs = cfg["style"], cfg["style"]["font_size"]
    rows = t[t["price_shown"]].sort_values("number")
    keep = cfg.get("graph_rows", "all")              # "all", or a number: the ones with most listings
    extra = 0
    if keep != "all" and len(rows) > int(keep):
        extra = len(rows) - int(keep)
        rows = rows.loc[rows["n_listings"].nlargest(int(keep), keep="first").index].sort_values("number")
    names, called = [], row_names(rows, cfg)
    tall = ax.get_position().height * ax.figure.get_figheight() / max(1 + len(rows), 6)      # inches for each row
    letters = min(fs * 0.88, tall * 72 * 0.62)
    if kind == "box":
        data = [(cfg["labels"]["all_row"], listings["price"], st["no_data"])] + [
            (f"{r.number}  {called[r.uid]}", listings.loc[listings["uid"] == r.uid, "price"], sc.color(r.median))
            for r in rows.itertuples()]
        for k, (name, v, c) in enumerate(data):
            names.append(f"{name}  (n={len(v):,})")
        R_.draw(ax, [(v, c) for _, v, c in data], st, cfg["whisker_iqr"], cfg.get("points_up_to", R_.UP_TO), cfg["min_listings"], letters)
        if len(listings) >= cfg["min_listings"]:
            ax.axvline(listings["price"].median(), color=st["text_secondary"], lw=1.2, ls=(0, (4, 4)), zorder=0)
    else:
        for k, r in enumerate(rows.itertuples()):
            ax.barh(k, r.n_listings, height=0.65, color=sc.color(r.median), edgecolor=st["text_secondary"], linewidth=0.8)
            ax.annotate(f"{r.n_listings}  (${r.median:.0f})", (r.n_listings, k), xytext=(6, 0),
                        textcoords="offset points", va="center", fontsize=fs * 0.85, color=st["text_primary"])
            names.append(f"{r.number}  {called[r.uid]}")
        ax.margins(x=0.18)
    _axis_look(ax, st, "x")
    ax.set_yticks(range(len(names)), ["\n".join(textwrap.wrap(n, 30)) if len(names) <= 14 else n for n in names],
                  color=st["text_primary"], fontsize=letters)
    ax.set_ylim(max(len(names), 6) - 0.4, -0.6)
    if kind != "box":
        ax.set_xlim(left=0)
    return extra


def draw_trend(ax, bm, sc, cfg):
    st, fs = cfg["style"], cfg["style"]["font_size"]
    ok = bm["n"].fillna(0) >= cfg["min_listings"]
    v = bm.where(ok)
    x = range(len(bm))
    c = sc.cols[-1]
    ax.fill_between(x, v["q1"], v["q3"], color=c, alpha=0.18, lw=0)
    ax.plot(x, v["median"], color=c, lw=3, marker="o", ms=9)
    for i, y in enumerate(v["median"]):
        if y == y:
            ax.annotate(f"${y:.0f}", (i, y), xytext=(0, 12), textcoords="offset points", ha="center",
                        fontsize=fs * 0.9, color=st["text_primary"])
    _axis_look(ax, st, "y")
    ax.set_xticks(x, [f"{m[5:]}\nn={int(n) if n == n else 0:,}" for m, n in zip(bm.index, bm["n"])])
    ax.set_xlim(-0.5, len(bm) - 0.5)
    ax.set_ylim(0, (np.nanmax(v["q3"]) if ok.any() else 1) * 1.15)


def draw_legend(fig, rect, sc, layers, cfg):
    st, lab, fs = cfg["style"], cfg["labels"], cfg["style"]["font_size"]
    ax = fig.add_axes(rect)
    ax.axis("off")
    h = [Patch(fc=c, ec=st["text_secondary"], lw=0.5, label=name)
         for c, name in zip(sc.cols, sc.names())] if not cfg.get("show_waves") else []
    few = lab["few"].format(min_n=cfg["min_listings"])
    if cfg.get("show_waves"):
        few = tr("fewer than {n} listings").format(n=cfg["min_listings"])
    if cfg.get("by") == "building":
        h += [Line2D([], [], ls="none", marker="o", ms=5, mfc=st["surface"], mec=st["text_secondary"], label=few),
              Patch(fc=st["outline"], label=tr("neighborhoods of these buildings"))]
        if cfg.get("show_waves"):
            w = V.settings(cfg)
            h.append(Line2D([], [], color=w["color"], lw=1.5, label=tr("one ring every {m:g} m").format(m=w["step_m"])))
            h.append(Line2D([], [], color=w["color"], lw=1.5, ls=(0, (3, 2)), label=tr("dashed: approximate position")))
    else:
        h += [Patch(fc=st["surface"], ec=st["outline"], hatch="///", label=few),
              Patch(fc=st["no_data"], ec=st["outline"], label=lab["none"])]
    for spec, g in layers:
        c, pt = spec.get("color", st["text_secondary"]), set(g.geom_type)
        h.append(Line2D([], [], ls="none", marker="*", ms=fs, color=c, label=spec["name"]) if pt & {"Point", "MultiPoint"}
                 else Patch(fc=c, label=spec["name"]) if pt & {"Polygon", "MultiPolygon"}
                 else Line2D([], [], color=c, lw=max(float(spec.get("width", 1)), 1.5), label=spec["name"]))
    ax.legend(handles=h, loc="upper left", ncols=max(2, math.ceil(len(h) / 3)), title=tr("On the map") if cfg.get("show_waves") else tr("Median price per night, USD"),
                  columnspacing=1.8, frameon=False, fontsize=fs * 0.85, labelcolor=st["text_primary"], alignment="left",
              borderaxespad=0, title_fontproperties={"weight": "bold", "size": fs * 0.9})
    # circles at their true size, measured in points from the right end
    W, H = rect[2] * fig.get_figwidth() * 72, rect[3] * fig.get_figheight() * 72
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    x = W - 210
    ax.text(x, H, tr("Number of listings"), ha="left", va="top", fontsize=fs * 0.9, fontweight="bold", color=st["text_primary"])
    y = H - fs * 1.6 - sc.max_pt / 2
    if sc.floor_n > cfg["min_listings"]:
        ax.text(x, y - sc.max_pt / 2 - 4, tr("smallest size: {n} or fewer").format(n=sc.floor_n), va="top", fontsize=fs * 0.75,
                color=st["text_secondary"])
    for n in sorted({sc.max_n, max(cfg["min_listings"], round(sc.max_n / 4))}, reverse=True):
        d = sc.size(n)
        ax.plot(x + d / 2, y, "o", ms=d, mfc=st["surface"], mec=st["text_primary"], mew=1.3, clip_on=False)
        ax.text(x + d + 7, y, str(n), va="center", fontsize=fs * 0.85, color=st["text_primary"])
        x += d + 60


def draw(panels, data, layers, extent, sc, info, cfg, logo=None):
    """panels: config list; data: {type: {listings, table, map, by_month}}."""
    st, lab, fs = cfg["style"], cfg["labels"], cfg["style"]["font_size"]
    plt.rcParams.update({"font.family": "sans-serif", "text.parse_math": False, "hatch.color": st["outline"]})
    ncol = min(int(cfg["columns"]), len(panels))
    nrow = math.ceil(len(panels) / ncol)
    W, ph, head, leg, foot = st["width_in"], st["panel_height_in"], 2.9, 1.7, 1.75
    maps = any(p["show"] in ("map", "hex") for p in panels)
    alone = cfg.get("show_waves") or cfg.get("show_hex")      # maps without prices
    leg = leg if maps or any(p["show"] in ("box", "bar") for p in panels) else 0
    if cfg.get("show_hex"):                          # as tall as its own legend, no empty band
        leg = 2.25 if cfg.get("show_biv") else 1.25
    bh = 0                                           # ripples: a row of boxplots under the map
    if cfg.get("show_waves") and V.settings(cfg)["boxplot"]:
        bh = float(V.settings(cfg)["boxplot_height_in"])
    heights = []                                     # a row with a long graph is taller, so that its names can be read
    for k in range(nrow):
        rows = [row_count(data[p["type"]], cfg) for p in panels[k * ncol:(k + 1) * ncol] if p["show"] in ("box", "bar")]
        heights.append(max([ph, *(0.3 * n + 2.0 for n in rows)]))
    body = sum(heights)
    H = head + body + leg + bh + foot
    fig = plt.figure(figsize=(W, H), facecolor=st["surface"])
    X, gap = 0.9, 0.6
    pw = (W - 2 * X - gap * (ncol - 1)) / ncol

    def rect(x, y_top, w, h):                       # inches from the top left
        return [x / W, 1 - (y_top + h) / H, w / W, h / H]

    def text(x, y, s, **k):
        return fig.text(x / W, 1 - y / H, s, **{"va": "top", "color": st["text_primary"], **k})

    title = text(X, 0.55, lab["title"], fontsize=fs * 2.8, fontweight="bold")
    wide = title.get_window_extent(fig.canvas.get_renderer()).width / fig.dpi
    title.set_fontsize(fs * 2.8 * min(1, (W - 2 * X - (5.0 if maps and L_.settings(cfg)["show"] else 0)) / wide))   # never under the locator
    text(X, 1.45, lab["subtitle"].format(period=info["period_text"]), fontsize=fs * 1.4)
    if maps:
        numbered = {p["type"] for p in panels if p["show"] == "map"} & {p["type"] for p in panels if p["show"] in ("box", "bar")}
        text(X, 2.0, lab["how_to_read"] + (" " + (lab["numbers"] if len(data) > 1 else tr("The numbers on the map are those of the graph.")) if numbered else ""), fontsize=fs, style="italic", color=st["text_secondary"])
    w = info.get("wages")
    if w and not alone:
        of = tr("{type} of the known buildings") if cfg.get("by") == "building" else "{type}"
        med = {of.format(type=lab["types"].get(t, t)): d["listings"]["price"].median() for t, d in data.items()
               if len(d["listings"]) >= cfg["min_listings"]}
        if med:
            text(X, 2.36 if maps else 2.0, W_.headline(med, w), fontsize=fs, fontweight="bold")
    graphs = {p["type"] for p in panels if p["show"] in ("box", "bar")}
    loc = L_.settings(cfg)
    if maps and loc["show"]:
        first = next(p for p in panels if p["show"] in ("map", "hex"))
        pts = data[first["type"]]["map"]
        pts = pts[pts["n_listings"] > 0].geometry.representative_point()
        L_.draw(fig.add_axes(rect(W - X - 4.2, 0.3, 4.2, 2.15)), info["city"], extent, [(q.x, q.y) for q in pts], loc, st)
        fig.text(1 - X / W, 1 - 2.52 / H, L_.caption(extent, loc), ha="right", va="top", fontsize=fs * 0.68,
                 color=st["text_secondary"])
    price_cols = H3.price_colors(sc, info["hex_colors"], cfg.get("own_palette")) if cfg.get("swap") else None
    extra, boxes = 0, []
    for i, p in enumerate(panels):
        x, y = X + (i % ncol) * (pw + gap), head + sum(heights[:i // ncol])
        d, kind = data[p["type"]], p["show"]
        if not alone:
            text(x, y, lab[kind].format(type=lab["types"].get(p["type"], p["type"])), fontsize=fs * 1.15, fontweight="bold")
        if kind == "hex":
            hax = fig.add_axes(rect(x, y + 0.1, pw, ph - 0.5))
            if cfg.get("show_3d"):
                H3.draw_map(hax, d["cells"], extent, info["hex_colors"], H_.settings(cfg), H3.settings(cfg), st, info["base"],
                            (lambda v: price_cols[sc.cols.index(sc.color(v))]) if cfg.get("swap") else None)
            elif cfg.get("show_biv"):
                HB.draw_map(hax, d["cells"], extent, info["biv"], info["biv_edges"], H_.settings(cfg), st, info["base"])
            else:
                H_.draw_map(hax, d["cells"], extent, info["hex_colors"], H_.settings(cfg), st, info["base"])
        elif kind == "map":
            side = cfg.get("show_waves") and int(d["map"]["price_shown"].sum()) > 1
            mw = pw * 0.55 if side else pw
            if side:
                text(x + mw + 0.5, y, tr("How far is each building from the others?"), fontsize=fs * 1.15, fontweight="bold")
                text(x + mw + 0.5, y + 0.38, tr("Each dot is another building. The closer to the left, the closer the neighbor.   ● exact   ○ approximate"),
                     fontsize=fs * 0.85, color=st["text_secondary"])
                V.draw_side(fig.add_axes(rect(x + mw + 4.6, y + 1.15, pw - mw - 4.7, ph - 2.35)), d["map"], V.settings(cfg), st)
            m_ax = fig.add_axes(rect(x, y + 0.5, mw, ph - 0.9))
            m_ax.set_anchor("N" if heights[i // ncol] > ph else "C")
            draw_map(m_ax, d["drawn"], extent, layers, sc, cfg, p["type"] in graphs, base=info.get("base"))
            if d.get("far") is not None and len(d["far"]):
                F_.draw(m_ax, d["far"], d["drawn"][d["drawn"]["price_shown"]], info["base"], sc, st, F_.settings(cfg), extent)
        elif kind == "trend":
            draw_trend(fig.add_axes(rect(x + 0.6, y + 0.6, pw - 0.8, ph - 1.8)), d["by_month"], sc, cfg)
        else:
            names_w = 0.35 * pw
            up = 0.6 if w and kind == "box" else 0   # room for the scale in days of work
            gax = fig.add_axes(rect(x + names_w, y + 0.55 + up, pw - names_w - 0.2, heights[i // ncol] - 1.35 - up))
            extra += draw_rows(gax, d["listings"], d["table"], sc, cfg, kind)
            boxes += [gax] if kind == "box" else []
    top = max((b.get_xlim()[1] for b in boxes), default=1)
    own = len(boxes) > 1 and not cfg.get("same_price_axis") and min(b.get_xlim()[1] for b in boxes) < 0.75 * top
    for b in boxes:                                 # one price axis, unless it would leave a graph half empty
        if not own:
            b.set_xlim(0, top)
        b.set_xlabel(lab.get("usd_axis", "USD per night"), fontsize=fs * 0.85, color=st["text_secondary"], labelpad=5)
        if w:
            W_.add_axis(b, w, st)
    if cfg.get("show_biv"):
        HB.draw_legend(fig, rect(X, head + body - 0.2, W - 2 * X, 2.2), info["biv"], info["biv_edges"], H_.settings(cfg), st, lab["none"])
    elif cfg.get("show_hex"):
        H_.draw_legend(fig, rect(X, head + body - 0.1, W - 2 * X, 1.2), info["hex_colors"], H_.settings(cfg), st, lab["none"],
                       (price_cols, sc.names(), tr("fewer than {n} listings").format(n=cfg["min_listings"]), H3.NO_PRICE) if cfg.get("swap") else None)
    elif leg:
        draw_legend(fig, rect(X, head + body, W - 2 * X, leg - 0.2), sc, layers if maps else [], cfg)
    if bh:
        wv, d, y = V.settings(cfg), data[panels[0]["type"]], head + body + leg
        text(X, y, tr("What does a night cost in each building?"), fontsize=fs * 1.15, fontweight="bold")
        text(X, y + 0.38, tr("Box = the middle half of the apartments. Black line and number = median. Dashed line = median of all known "
             "buildings. n = apartments.") + " " + tr("Where there are {n} apartments or fewer, only the median.").format(n=wv["points_up_to"]), fontsize=fs * 0.85, color=st["text_secondary"])
        V.draw_box(fig.add_axes(rect(X + 0.8, y + 0.95, W - 2 * X - 0.8, bh - 2.35)), d["listings"], d["table"], wv, cfg)
    notes = [] if alone else [lab.get("currency", "All prices are in US dollars (USD) per night.")]
    notes += [lab["limits"]]
    notes += [info["off_text"], info["lost_text"], info["frame_text"] + "." if maps and info["frame_text"] else "", info.get("complex_text", ""), info["skip_text"]]
    if bh:
        notes.append(tr("Whiskers = up to {whis} × IQR; apartments beyond them are not drawn. Prices in US dollars (USD).").format(whis=cfg["whisker_iqr"]))
    if any(p["show"] == "box" for p in panels):
        notes.append(lab["box_note"].format(whis=cfg["whisker_iqr"]))
        notes.append(tr("Where there are {n} listings or fewer, only the median.").format(n=cfg.get("points_up_to", R_.UP_TO)))
        if own:
            notes.append(tr("Each graph has its own price scale."))
    if extra:
        notes.append(tr("{n} more buildings have a price on the map but no row in the graph." if cfg.get("by") == "building"
                        else "{n} more neighborhoods have a price on the map but no row in the graph.").format(n=extra))
    lines = [" ".join(n for n in notes if n), " ".join(info["sources"]), f"{tr('How to cite')}: {info['cite']}"]
    per = int((W - 2 * X - 4.6) * 72 / (fs * 0.72 * 0.52))
    fig.text(X / W, 0.35 / H, "\n".join("\n".join(textwrap.wrap(s, per)) for s in lines), fontsize=fs * 0.72,
             va="bottom", color=st["text_secondary"], linespacing=1.45)
    sig = cfg["signature"]
    fig.text(1 - X / W, 0.35 / H, f"{tr('Map')}: {sig['author']} · ORCID {sig['orcid']}", ha="right", va="bottom",
             fontsize=fs * 0.75, color=st["text_secondary"])
    draw_logo(fig, logo, X)
    return fig
