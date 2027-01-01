"""Small multiples of boxplots: nightly price per listing by month, for the
whole city and for one neighborhood (SDG11UID) per panel."""

import math

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.cbook import boxplot_stats  # noqa: E402

from inplot.language import tr  # noqa: E402

CITY = "CITY"


def analysis_rows(prices: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    sub = prices if cfg["type"] == cfg["all_label"] else prices[prices["type"] == cfg["type"]]
    return sub.dropna(subset=["price"])


def auto_uids(rows: pd.DataFrame, cfg: dict) -> tuple[list[str], int]:
    """Neighborhoods with enough listings to draw, and how many had too few."""
    sel = cfg["selection"]
    known = rows[rows["uid"].notna() & ~rows["uid"].isin(["", sel.get("exclude_uid")])]
    if sel.get("uids"):
        have = set(known["uid"])
        missing = [u for u in sel["uids"] if u not in have]
        if missing:
            print(f"WARNING: selected but no data for this type: {missing}")
        return [u for u in sel["uids"] if u in have], 0
    n = known.groupby(["uid", "month"]).size()
    boxes = (n >= cfg["min_n_for_box"]).groupby("uid").sum()
    ok = boxes[boxes >= sel["min_box_months"]].index
    total = n.groupby("uid").sum().loc[ok].sort_values(ascending=False, kind="stable")
    return total.head(sel["max_panels"]).index.tolist(), len(boxes) - len(ok)


def axis_top(rows: pd.DataFrame, panels: list[str], months: list[str], cfg: dict) -> float:
    y = cfg.get("y_max")
    if isinstance(y, (int, float)):
        return y
    highs = [panel_rows(rows, p)["price"].max() for p in panels]
    if y == "auto":
        t = box_table(rows, panels, months, {}, cfg)
        t = t[t["box_drawn"]]
        if len(t):
            highs = [t["whisker_high"].max()]
    return math.ceil(max(highs) * 1.12 / 10) * 10


def panel_rows(rows: pd.DataFrame, panel: str) -> pd.DataFrame:
    return rows if panel == CITY else rows[rows["uid"] == panel]


def panel_name(panel: str, labels: dict, cfg: dict) -> str:
    if panel == CITY:
        return cfg["labels"]["city_panel"]
    name = labels.get(panel, "")
    return name.split(" | ")[0] if cfg.get("first_name_only") else name


def box_table(rows: pd.DataFrame, panels: list[str], months: list[str],
              labels: dict, cfg: dict) -> pd.DataFrame:
    """The numbers the figure draws, one row per panel and month."""
    out = []
    for p in panels:
        d = panel_rows(rows, p)
        for m in months:
            v = d.loc[d["month"] == m, "price"].to_numpy(dtype=float)
            if not len(v):
                continue
            s = boxplot_stats(v, whis=cfg["whisker_iqr"])[0]
            out.append({"uid": p, "neighborhood": panel_name(p, labels, cfg), "month": m,
                        "n_listings": len(v), "whisker_low": s["whislo"], "q1": s["q1"],
                        "median": s["med"], "q3": s["q3"], "whisker_high": s["whishi"],
                        "n_beyond_whiskers": len(s["fliers"]),
                        "box_drawn": len(v) >= cfg["min_n_for_box"]})
    t = pd.DataFrame(out)
    if cfg.get("public"):  # too few listings: keep the count, withhold the prices
        hide = ["whisker_low", "q1", "median", "q3", "whisker_high", "n_beyond_whiskers"]
        t[hide] = t[hide].astype(float).mask(~t["box_drawn"])
    return t


def draw_panel(ax, d: pd.DataFrame, months: list[str], cfg: dict, top: float):
    st = cfg["style"]
    dots = dict(linestyle="none", marker="o", markersize=3.5, markerfacecolor="none",
                markeredgecolor=st["line"], markeredgewidth=0.9)
    edge = dict(color=st["line"], linewidth=1.2)
    ticks = []
    for i, m in enumerate(months):
        v = d.loc[d["month"] == m, "price"].to_numpy(dtype=float)
        ticks.append(f"{m[2:]}\nn={len(v):,}")
        if not len(v):
            continue
        if len(v) >= cfg["min_n_for_box"]:
            ax.boxplot(v, positions=[i], widths=0.55, whis=cfg["whisker_iqr"], patch_artist=True,
                       manage_ticks=False, flierprops=dots, whiskerprops=edge, capprops=edge,
                       boxprops=dict(facecolor=st["fill"], edgecolor=st["line"], linewidth=1.2),
                       medianprops=dict(color=st["text_primary"], linewidth=2),
                       showfliers=not cfg.get("public"))
        elif not cfg.get("public"):
            ax.plot([i] * len(v), v, **dots)
        above = int((v > top).sum())
        if above and not cfg.get("public"):
            ax.text(i, 1.01, f"▲{above}", ha="center", va="bottom", transform=ax.get_xaxis_transform(),
                    fontsize=st["font_size"] - 1.5, color=st["text_primary"])
    ax.set_xticks(range(len(months)), ticks)
    ax.set_xlim(-0.6, len(months) - 0.4)
    ax.set_ylim(0, top)
    ax.set_facecolor(st["surface"])
    ax.grid(axis="y", color=st["grid"], linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(st["grid"])
    ax.tick_params(colors=st["text_secondary"], length=0, labelsize=st["font_size"] - 2)


def draw(rows: pd.DataFrame, panels: list[str], months: list[str], labels: dict, cfg: dict, city: str):
    st, lab = cfg["style"], cfg["labels"]
    plt.rcParams.update({"font.size": st["font_size"], "font.family": "sans-serif"})
    shown = pd.concat([panel_rows(rows, p) for p in panels])["price"]
    top = axis_top(rows, panels, months, cfg)
    ncols = min(cfg["ncols"], len(panels))
    nrows = math.ceil(len(panels) / ncols)
    head = 1.15
    width = max(st["panel_width_in"], 0.5 * len(months)) * ncols
    fig, axes = plt.subplots(nrows, ncols, sharey=True, squeeze=False, facecolor=st["surface"],
                             figsize=(max(width, 9), st["panel_height_in"] * nrows + head))
    for k, ax in enumerate(axes.flat):
        if k >= len(panels):
            ax.set_visible(False)
            continue
        p = panels[k]
        draw_panel(ax, panel_rows(rows, p), months, cfg, top)
        name = panel_name(p, labels, cfg)
        second = tr("whole city") if p == CITY else p
        if cfg.get("by") == "bedrooms" and p != CITY:
            second = tr(p, mine=True)
        if cfg.get("by") == "building" and p != CITY:
            name, second = p, name
        if cfg.get("by") == "building_x_bedrooms":
            name, second = p.split(" | ")
        second = tr(second, mine=True)              # a number of bedrooms
        ax.set_title(f"{name}\n{second}" if name else second, loc="left", fontweight="bold", pad=15,
                     fontsize=st["font_size"], color=st["text_primary"])
        if k % ncols == 0:
            ax.set_ylabel(lab["y_axis"], color=st["text_secondary"])
    H = fig.get_figheight()
    sub = lab["subtitle"].format(type=tr(cfg["type"], mine=True) + (f", {tr(cfg['size'], mine=True)}" if cfg.get("size") else ""), whis=cfg["whisker_iqr"])
    note = "public_note" if cfg.get("public") else "dots_note"
    sub += lab[note].format(min_n=cfg["min_n_for_box"])
    if (shown > top).any() and not cfg.get("public"):
        sub += lab["cut_note"].format(top=f"{top:g}")
    fig.text(0.01, 1 - 0.12 / H, lab["title"].format(city=city), va="top", fontweight="bold",
             fontsize=st["font_size"] + 5, color=st["text_primary"])
    fig.text(0.01, 1 - 0.48 / H, sub, va="top", linespacing=1.4,
             fontsize=st["font_size"], color=st["text_secondary"])
    fig.tight_layout(rect=(0, 0, 1, 1 - (head - 0.1) / H), h_pad=1.5, w_pad=1.0)
    return fig
