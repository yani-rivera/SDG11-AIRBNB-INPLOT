"""Small multiples: one neighborhood (SDG11UID) per panel, monthly price
line plus the city reference line."""

import math

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patheffects import withStroke  # noqa: E402

from inplot.language import tr  # noqa: E402


def uid_month_values(prices: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    sub = prices if cfg["type"] == cfg["all_label"] else prices[prices["type"] == cfg["type"]]
    ex = cfg["selection"].get("exclude_uid")
    if ex:
        sub = sub[sub["uid"] != ex]
    g = sub.groupby(["uid", "month"])["price"].agg([cfg["uid_stat"], "count"]).reset_index()
    return g.rename(columns={cfg["uid_stat"]: "value", "count": "n_listings"})


def reference_line(values: pd.DataFrame, cfg: dict) -> pd.Series:
    ok = values[values["n_listings"] >= cfg["reference"]["min_listings_per_uid"]]
    return ok.groupby("month")["value"].median()


def select_uids(values: pd.DataFrame, cfg: dict) -> list[str]:
    sel = cfg["selection"]
    if sel.get("uids"):
        missing = [u for u in sel["uids"] if u not in set(values["uid"])]
        if missing:
            print(f"WARNING: SDG11UIDs in the config with no data for this type: {missing}")
        return [u for u in sel["uids"] if u in set(values["uid"])]
    per = values.groupby("uid").agg(n=("n_listings", "sum"), months=("month", "nunique"))
    per = per[per["months"] >= sel.get("min_months", 1)]
    return per.sort_values(["n", "months"], ascending=False).head(sel["top_n"]).index.tolist()


def _kind(cfg: dict) -> str:
    name = tr(cfg["type"], mine=True)
    return "All types" if name == cfg["all_label"] else name


def draw(values: pd.DataFrame, ref: pd.Series, uids: list[str], months: list[str],
         labels: dict, cfg: dict, city: str):
    st, lab = cfg["style"], cfg["labels"]
    plt.rcParams.update({"font.size": st["font_size"], "font.family": "sans-serif"})
    ncols = min(cfg["ncols"], max(len(uids), 1))
    nrows = math.ceil(len(uids) / ncols) if uids else 1
    top_in = 1.15
    fig, axes = plt.subplots(nrows, ncols, sharex=True, sharey=cfg.get("share_y", True), squeeze=False,
                             figsize=(st["panel_width_in"] * ncols, st["panel_height_in"] * nrows + top_in),
                             facecolor=st["surface"])
    for k, ax in enumerate(axes.flat):
        ax.set_facecolor(st["surface"])
        if k >= len(uids):
            ax.set_visible(False)
            continue
        uid = uids[k]
        d = values[values["uid"] == uid].set_index("month").reindex(months)
        if cfg["reference"].get("show", True):
            r = ref.reindex(months)
            ax.plot(range(len(months)), r.values, color=st["reference_color"], linestyle="--", linewidth=1.3, zorder=1)
        ax.plot(range(len(months)), d["value"].values, color=st["uid_color"], linewidth=2, zorder=2)
        ax.scatter(range(len(months)), d["value"].values, s=22, color=st["uid_color"],
                   edgecolors=st["surface"], linewidths=1.2, zorder=3)
        if cfg.get("show_n", True):
            for i, (v, n) in enumerate(zip(d["value"].values, d["n_listings"].values)):
                if not np.isnan(v):
                    ax.annotate(str(int(n)), (i, v), xytext=(0, 5), textcoords="offset points",
                                ha="center", va="bottom", fontsize=st["font_size"] - 2.5, color=st["text_secondary"],
                                path_effects=[withStroke(linewidth=2.5, foreground=st["surface"])], zorder=5)
        name = (labels.get(uid) or "").split(" | ")[0]          # the first name, as in the posters; the CSV has them all
        title = f"{name}\n{uid}" if name else uid
        ax.set_title(title, loc="left", fontsize=st["font_size"], color=st["text_primary"], fontweight="bold")
        ax.grid(axis="y", color=st["grid"], linewidth=0.8, zorder=0)
        ax.set_axisbelow(True)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color(st["grid"])
        ax.tick_params(colors=st["text_secondary"], length=0, labelsize=st["font_size"] - 1.5)
        if k % ncols == 0:
            ax.set_ylabel(lab["y_axis"], color=st["text_secondary"])
    for ax in axes[-1]:
        ax.set_xticks(range(len(months)), [m[2:] for m in months], rotation=45, ha="right", rotation_mode="anchor")
    axes[0][0].set_xlim(-0.4, len(months) - 0.6)
    axes[0][0].set_ylim(bottom=0)
    if cfg.get("share_y", True):
        top = max(values[values["uid"].isin(uids)]["value"].max(), ref.max() if len(ref) else 0)
        axes[0][0].set_ylim(0, top * 1.15)

    H = fig.get_figheight()
    fig.text(0.01, 1 - 0.1 / H, lab["title"].format(city=city), ha="left", va="top",
             fontsize=st["font_size"] + 4, fontweight="bold", color=st["text_primary"])
    fig.text(0.01, 1 - 0.42 / H, lab["subtitle"].format(type=_kind(cfg)), ha="left", va="top",
             fontsize=st["font_size"], color=st["text_secondary"], wrap=True)
    handles = [Line2D([0], [0], color=st["uid_color"], linewidth=2, marker="o", markersize=4, label=lab["uid_line"]),
               Line2D([0], [0], color=st["reference_color"], linestyle="--", linewidth=1.3, label=lab["reference_line"])]
    fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.005, 1 - 0.68 / H), ncol=2,
               frameon=False, fontsize=st["font_size"], labelcolor=st["text_secondary"])
    fig.tight_layout(rect=(0, 0, 1, 1 - top_in / H), h_pad=1.2, w_pad=1.0)
    return fig
