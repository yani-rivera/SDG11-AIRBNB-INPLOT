"""Monthly distribution across neighborhoods (SDG11UIDs), in the style of the
SDG-6 water Figure 6: per month the box spans the IQR across UIDs, the
vertical line runs min-max, a black line joins the monthly medians, and the
box colour classifies each month's median against mean +/- 1 SD of all
monthly medians of that panel."""

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

from inplot.language import tr  # noqa: E402


def uid_values(prices: pd.DataFrame, panels: list[str], cfg: dict) -> pd.DataFrame:
    """One value per panel x month x UID (e.g. the UID's mean nightly price)."""
    u = cfg["unit"]
    src = prices[prices["uid"] != u["exclude_uid"]] if u.get("exclude_uid") else prices
    out = []
    for panel in panels:
        sub = src if panel == cfg["all_label"] else src[src["type"] == panel]
        g = sub.groupby(["month", "uid"])["price"].agg([u["uid_stat"], "count"]).reset_index()
        g = g.rename(columns={u["uid_stat"]: "value", "count": "n_listings"})
        g = g[g["n_listings"] >= u["min_listings_per_uid"]]
        g["type"] = panel
        out.append(g)
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame(columns=["type", "month", "uid", "value", "n_listings"])


def month_stats(values: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    rows = []
    for (panel, month), g in values.groupby(["type", "month"]):
        v = g["value"].to_numpy()
        q1, med, q3 = np.percentile(v, [25, 50, 75])
        rows.append({"type": panel, "month": month, "n_uids": len(v), "n_listings": int(g["n_listings"].sum()),
                     "mean": v.mean(), "median": med, "q1": q1, "q3": q3, "min": v.min(), "max": v.max(),
                     "cv": (v.std(ddof=1) / v.mean()) if len(v) > 1 and v.mean() else np.nan})
    st = pd.DataFrame(rows)
    if st.empty:
        return st
    min_uids = cfg["min_uids_per_month"]
    st["shown"] = st["n_uids"] >= min_uids
    # class of each month: median vs mean +/- k*SD of the panel's monthly medians
    k = cfg["classes"]["sd_multiplier"]
    st["class"] = ""
    for panel, g in st[st["shown"]].groupby("type"):
        mu, sd = g["median"].mean(), g["median"].std(ddof=1)
        if np.isnan(sd):
            sd = 0.0
        cls = np.where(g["median"] < mu - k * sd, "below", np.where(g["median"] > mu + k * sd, "above", "typical"))
        st.loc[g.index, "class"] = cls
        st.loc[g.index, "panel_mean_of_medians"] = mu
        st.loc[g.index, "panel_sd_of_medians"] = sd
    return st


def draw(stats: pd.DataFrame, panels: list[str], months: list[str], cfg: dict, city: str):
    st, lab, cl = cfg["style"], cfg["labels"], cfg["classes"]
    plt.rcParams.update({"font.size": st["font_size"], "font.family": "sans-serif"})
    fig, axes = plt.subplots(len(panels), 1, sharex=True, sharey=cfg.get("share_y", True),
                             figsize=(st["panel_width_in"], st["panel_height_in"] * len(panels) + 1.2),
                             facecolor=st["surface"])
    axes = np.atleast_1d(axes)
    x_of = {m: i for i, m in enumerate(months)}

    for ax, panel in zip(axes, panels):
        ax.set_facecolor(st["surface"])
        sub = stats[(stats["type"] == panel)].sort_values("month")
        shown = sub[sub["shown"]]
        for _, r in shown.iterrows():
            i, color = x_of[r["month"]], cl["colors"][r["class"]]
            ax.plot([i, i], [r["min"], r["max"]], color=st["text_secondary"], linewidth=0.9, zorder=1)
            ax.add_patch(plt.Rectangle((i - 0.32, r["q1"]), 0.64, max(r["q3"] - r["q1"], 1e-9),
                                       facecolor=color, edgecolor=st["surface"], linewidth=1.5, zorder=2))
        if len(shown):
            ax.plot([x_of[m] for m in shown["month"]], shown["median"], color=st["text_primary"],
                    linewidth=1.6, marker="o", markersize=3.5, zorder=3)
        for _, r in sub.iterrows():
            ax.annotate(f"{lab['n_label']}{int(r['n_uids'])}", (x_of[r["month"]], 0),
                        xycoords=("data", "axes fraction"), xytext=(0, -3), textcoords="offset points",
                        ha="center", va="top", fontsize=st["font_size"] - 2, annotation_clip=False,
                        color=st["text_secondary"] if r["shown"] else st["grid"])
        ax.text(0.005, 0.97, tr(panel, mine=True), transform=ax.transAxes, ha="left", va="top",
                fontsize=st["font_size"] + 1, fontweight="bold", color=st["text_primary"])
        ax.grid(axis="y", color=st["grid"], linewidth=0.8, zorder=0)
        ax.set_axisbelow(True)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color(st["grid"])
        ax.tick_params(colors=st["text_secondary"], length=0)
        ax.set_ylabel(lab["y_axis"], color=st["text_secondary"])
        if not cfg.get("share_y", True):
            ax.set_ylim(bottom=0)

    axes[-1].set_xticks(range(len(months)), months)
    axes[-1].tick_params(axis="x", pad=st["font_size"] + 4)   # room for the n= row under the last panel
    axes[-1].set_xlim(-0.6, len(months) - 0.4)
    if cfg.get("y_max"):
        axes[0].set_ylim(0, cfg["y_max"])
    elif cfg.get("share_y", True):
        axes[0].set_ylim(bottom=0)

    handles = [Patch(facecolor=cl["colors"][c], label=cl["labels"][c]) for c in ("below", "typical", "above")]
    handles += [Line2D([0], [0], color=st["text_primary"], marker="o", markersize=3.5, linewidth=1.6, label=lab["median_line"]),
                Line2D([0], [0], color=st["text_secondary"], linewidth=0.9, label=lab["range_line"])]
    H = fig.get_figheight()
    top_in = 1.25                                    # inches reserved for title, subtitle, legend
    fig.text(0.01, 1 - 0.12 / H, lab["title"].format(city=city), ha="left", va="top",
             fontsize=st["font_size"] + 3, fontweight="bold", color=st["text_primary"])
    fig.text(0.01, 1 - 0.42 / H, lab["subtitle"], ha="left", va="top", linespacing=1.4,
             fontsize=st["font_size"] - 1, color=st["text_secondary"])
    fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.005, 1 - 0.80 / H),
               ncol=3, frameon=False, fontsize=st["font_size"] - 1, labelcolor=st["text_secondary"],
               handlelength=1.4, columnspacing=1.2)
    fig.tight_layout(rect=(0, 0, 1, 1 - top_in / H), h_pad=1.6)
    return fig
