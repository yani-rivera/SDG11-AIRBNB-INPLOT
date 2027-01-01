"""Waves: rings around each building, and the straight-line distances between buildings."""

import numpy as np
import pandas as pd

from inplot.language import tr

DEFAULTS = {"step_m": 250, "max_m": 750, "color": "#8c4a2f", "fill": 0.09, "line": 0.55, "boxplot": True, "boxplot_height_in": 7.5, "points_up_to": 10}


def settings(cfg: dict) -> dict:
    w = {**DEFAULTS, **(cfg.get("waves") or {})}
    if not 0 < w["step_m"] <= w["max_m"]:
        raise SystemExit("waves: step_m must be above 0 and not larger than max_m")
    return w


def sources(m: pd.DataFrame):
    """[(x, y, exact)]. Buildings known only by neighborhood share one point, so they make one wave, not several."""
    s = m[m["price_shown"]]
    out = [(p.x, p.y, True) for p in s.loc[s["position"].eq("exact"), "geometry"]]
    out += [(x, y, False) for x, y in dict.fromkeys((p.x, p.y) for p in s.loc[~s["position"].eq("exact"), "geometry"])]
    return out


def draw(ax, m, w: dict):
    """Rings fade outwards; where waves of different buildings cross, the colour adds up."""
    from matplotlib.patches import Circle
    radii = np.arange(w["step_m"], w["max_m"] + 1, w["step_m"])
    for x, y, exact in sources(m):
        for k, r in enumerate(radii):
            fade = 1 - k / (len(radii) + 0.5)
            ax.add_patch(Circle((x, y), r, fc=w["color"], ec="none", alpha=w["fill"], zorder=2.6))
            ax.add_patch(Circle((x, y), r, fill=False, ec=w["color"], lw=1.3, alpha=w["line"] * fade,
                                ls="-" if exact else (0, (3, 4)), zorder=2.7))


def ring_labels(ax, m, w: dict, st: dict):
    """Metres written on the rings of one building: the one farthest from the others whose rings fit in the map."""
    import matplotlib.patheffects as pe
    src = sources(m)
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    R = w["max_m"]

    def room(p):
        fits = x0 + R * 0.5 < p[0] < x1 - R * 0.5 and y0 + R * 0.2 < p[1] < y1 - R * 1.1
        return (fits, min((np.hypot(p[0] - q[0], p[1] - q[1]) for q in src if q is not p), default=0))
    if not src:
        return
    x, y, _ = max(src, key=room)
    for r in np.arange(w["step_m"], R + 1, w["step_m"]):
        ax.text(x, y + r, f"{r:g} m", ha="center", va="center", fontsize=st["font_size"] * 0.8, color=w["color"],
                fontweight="bold", zorder=9, path_effects=[pe.withStroke(linewidth=4, foreground=st["surface"])])


def scale_bar(ax, m, w: dict, st: dict):
    """Scale in the emptiest of the two lower corners, with a mark at the distance of each ripple."""
    import matplotlib.patheffects as pe
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    left, right = x0 + (x1 - x0) * 0.03, x1 - (x1 - x0) * 0.04 - w["max_m"]
    room = [min((np.hypot(c + w["max_m"] / 2 - s[0], y0 - s[1]) for s in sources(m)), default=0) for c in (left, right)]
    x, y, t = left if room[0] >= room[1] else right, y0 + (y1 - y0) * 0.035, (y1 - y0) * 0.008
    halo = [pe.withStroke(linewidth=5, foreground=st["surface"])]
    kw = dict(color=st["text_primary"], lw=2, zorder=9, path_effects=halo, solid_capstyle="butt")
    marks = np.arange(0, w["max_m"] + 1, w["step_m"])
    ax.plot([x, x + marks[-1]], [y, y], **kw)
    tight = w["step_m"] / (x1 - x0) * ax.get_window_extent().width * 72 / ax.figure.dpi < st["font_size"] * 2.4
    for d in marks:
        ax.plot([x + d, x + d], [y - t, y + t], **kw)
        if tight and d not in (marks[0], marks[-1]):
            continue
        ax.text(x + d, y + t * 1.8, f"{d:g}", ha="center", va="bottom",
                fontsize=st["font_size"] * 0.8, color=st["text_primary"], zorder=9, path_effects=halo)
    ax.text(x + marks[-1] + t * 2, y, "m", va="center", fontsize=st["font_size"] * 0.8, color=st["text_primary"], zorder=9,
            path_effects=halo)


def distances(m: pd.DataFrame, w: dict) -> pd.DataFrame:
    """Every pair of buildings, nearest first. position: exact when both are; approximate = measured from a point in
    the neighborhood. Two buildings known only by the same neighborhood have no distance."""
    s = m[m["price_shown"]].reset_index(drop=True)
    rows = []
    for i in range(len(s)):
        for j in range(i + 1, len(s)):
            a, b = s.loc[i], s.loc[j]
            exact = a["position"] == b["position"] == "exact"
            d = a.geometry.distance(b.geometry)
            known = exact or d > 0
            rows.append({"building_a": a["uid"], "building_b": b["uid"], "distance_m": round(d) if known else None,
                         "position": "exact" if exact else "approximate" if known else "same neighborhood, unknown",
                         "waves_cross": bool(d < 2 * w["max_m"]), "median_a_usd": a["median"], "median_b_usd": b["median"],
                         "price_difference_usd": round(abs(a["median"] - b["median"]), 2)})
    cols = ["building_a", "building_b", "distance_m", "position", "waves_cross", "median_a_usd", "median_b_usd",
            "price_difference_usd"]
    t = pd.DataFrame(rows, columns=cols)
    t["distance_m"] = t["distance_m"].astype("Float64").astype("Int64")
    return t.sort_values("distance_m", na_position="last").round(2)


def draw_side(ax, m, w: dict, st: dict):
    """One row per building: a dot for each other building at its distance, over the ripples as bands."""
    import matplotlib.patheffects as pe
    t, fs, reach = distances(m, w), st["font_size"], 2 * w["max_m"]
    near = {}
    for r in t.itertuples():
        for a, b in ((r.building_a, r.building_b), (r.building_b, r.building_a)):
            near.setdefault(a, []).append((None if pd.isna(r.distance_m) else int(r.distance_m), b, r.position))
    first = {b: min(0 if d is None else d for d, _, _ in v) for b, v in near.items()}
    names = sorted(near, key=lambda b: (first[b], b))
    rings = np.arange(w["step_m"], w["max_m"] + 1, w["step_m"])
    for r in rings:
        ax.axvspan(0, r, color=w["color"], alpha=w["fill"], lw=0, zorder=0)
        ax.axvline(r, color=w["color"], alpha=0.45, lw=1, zorder=1)
    ax.axvline(reach, color=w["color"], alpha=0.8, lw=1.2, ls=(0, (4, 3)), zorder=1)
    halo = [pe.withStroke(linewidth=3.5, foreground=st["surface"])]
    side = ax.get_yaxis_transform()                  # x in shares of the figure, y in rows
    for y, b in enumerate(names):
        ax.axhline(y, color=st["grid"], lw=0.8, zorder=0.5)
        shown = sorted((v for v in near[b] if v[0] is not None and v[0] <= reach), key=lambda v: v[0])
        for d, _, how in shown:
            ax.plot(d, y, "o", ms=fs * 0.68, mfc=w["color"] if how == "exact" else st["surface"], mec=w["color"], mew=1.6, zorder=3)
        same = sorted(o for d, o, _ in near[b] if d is None)
        text = [tr("same neighborhood as {names}").format(names=tr(" and ").join(same))] if same else []
        if shown:
            d, o, how = shown[0]
            text.append(tr("next closest: {name}, {d}" if same else "closest: {name}, {d}").format(
                name=o, d=f"{d:,} m" if how == "exact" else tr("about {m:,} m").format(m=max(round(d / 50) * 50, 50))))
        elif not same:
            text.append(tr("no other building closer than {m:,.0f} m").format(m=reach))
        ax.text(-0.025, y - 0.13 * len(text), b, transform=side, ha="right", va="center", fontsize=fs * 0.95, fontweight="bold",
                color=st["text_primary"])
        ax.text(-0.025, y - 0.13 * len(text) + 0.19, "\n".join(text), transform=side, ha="right", va="top", fontsize=fs * 0.74,
                color=st["text_secondary"], linespacing=1.25)
    top = ax.get_xaxis_transform()
    for k, r in enumerate(rings):
        ax.text(r - w["step_m"] / 2, 1.012, tr("ring {k}").format(k=k + 1), transform=top, ha="center", va="bottom", fontsize=fs * 0.78,
                color=w["color"], fontweight="bold")
    ax.text((w["max_m"] + reach) / 2, 1.012, tr("rings still overlap"), transform=top, ha="center", va="bottom", fontsize=fs * 0.78,
            color=w["color"])
    ax.set_yticks([])
    ax.set_ylim(len(names) - 0.4, -0.6)
    ax.set_xlim(0, reach * 1.03)
    ax.set_xticks([0, *rings, reach], [f"{v:,.0f}" for v in (0, *rings, reach)])
    ax.set_xlabel(tr("Metres, in a straight line"), fontsize=fs * 0.9, color=st["text_primary"], labelpad=6)
    ax.tick_params(length=0)
    ax.tick_params(axis="x", labelsize=fs * 0.88, colors=st["text_secondary"])
    ax.set_facecolor("none")
    ax.spines[:].set_visible(False)


def draw_box(ax, listings, t: pd.DataFrame, w: dict, cfg: dict):
    """One box per building, most expensive first; the numbers are the medians. With few apartments (points_up_to), only the median."""
    import textwrap

    import matplotlib.patheffects as pe
    from matplotlib.cbook import boxplot_stats
    from matplotlib.colors import to_hex, to_rgb
    st, fs = cfg["style"], cfg["style"]["font_size"]
    rows = t[t["price_shown"]].sort_values("median", ascending=False, kind="stable")
    soft = to_hex(np.array(to_rgb(st["surface"])) * 0.68 + np.array(to_rgb(w["color"])) * 0.32)
    e = dict(color=w["color"], linewidth=1.4)
    labels, tops, points = [], [], []
    for k, r in enumerate(rows.itertuples()):
        v = listings.loc[listings["uid"] == r.uid, "price"].to_numpy(float)
        s = boxplot_stats(v, whis=cfg["whisker_iqr"])[0]
        if len(v) <= w["points_up_to"]:
            ax.plot([k - 0.275, k + 0.275], [s["med"]] * 2, color=st["text_primary"], lw=2.8, zorder=4)
        else:
            ax.bxp([s], positions=[k], widths=0.55, showfliers=False, patch_artist=True, manage_ticks=False, whiskerprops=e,
                   capprops=e, boxprops=dict(facecolor=soft, edgecolor=w["color"], linewidth=1.3),
                   medianprops=dict(color=st["text_primary"], linewidth=2.8))
        ax.text(k + 0.32, s["med"], f"${s['med']:.0f}", va="center", ha="left", fontsize=fs * 0.82, fontweight="bold",
                color=st["text_primary"], path_effects=[pe.withStroke(linewidth=4, foreground=st["surface"])])
        labels.append("\n".join(textwrap.wrap(r.neighborhood, 12)) + f"\nn={len(v):,}")
        tops.append(s["med"] if len(v) <= w["points_up_to"] else s["whishi"])
    ax.axhline(listings["price"].median(), color=st["text_secondary"], lw=1.2, ls=(0, (4, 4)), zorder=0)
    ax.set_xticks(range(len(labels)), labels, fontsize=fs * 0.84, color=st["text_primary"])
    ax.set_xlim(-0.6, len(labels) - 0.25)
    roof = max(tops) * 1.06
    ax.set_ylim(0, roof)
    ax.set_ylabel(cfg["labels"].get("usd_axis", "USD per night"), fontsize=fs * 0.9, color=st["text_secondary"])
    ax.grid(axis="y", color=st["grid"], lw=1)
    ax.set_axisbelow(True)
    ax.set_facecolor("none")
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0)
    ax.tick_params(axis="y", labelsize=fs * 0.88, colors=st["text_secondary"])


def note(w: dict, some_approximate: bool) -> str:
    t = tr("Rings: one every {step:g} m, up to {top:g} m, in a straight line, not by road.").format(step=w["step_m"], top=w["max_m"])
    return t + (" " + tr("Dashed rings and hollow dots: the exact position of the building is not known yet, so they are measured from a "
                          "point in its neighborhood.") if some_approximate else "")
