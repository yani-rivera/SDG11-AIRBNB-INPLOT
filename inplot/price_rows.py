"""One row of a price graph: a box, or only the median when there are few apartments; and its median, written at the right."""

import matplotlib.patheffects as pe
import numpy as np
from matplotlib.cbook import boxplot_stats

from inplot.palettes.chart_style import contrast

UP_TO = 10                                           # with this many or fewer: only the median


def ink(c, st):
    return max((st["surface"], st["text_primary"]), key=lambda k: contrast(k, c))


def draw(ax, rows, st, whis: float, up_to: int = UP_TO, least: int = 1, size: float = 13, median_line: float = 3):
    """rows: [(prices, colour)], from the top. The axis ends where the longest whisker does. The price of one apartment is never drawn."""
    todo = []
    for k, (v, c) in enumerate(rows):
        v = np.asarray(v, float)
        if len(v) >= least:
            todo.append((k, v, c, boxplot_stats(v, whis=whis)[0]))
    if not todo:
        return
    roof = max(s["med"] if len(v) <= up_to else s["whishi"] for _, v, _, s in todo) * 1.01
    e = dict(color=st["text_secondary"], linewidth=1.4)
    halo = [pe.withStroke(linewidth=5, foreground=st["surface"])]
    for k, v, c, s in todo:
        if len(v) <= up_to:
            ax.plot([s["med"]] * 2, [k - 0.32, k + 0.32], color=st["text_primary"], lw=median_line, zorder=4)
            end = s["med"]
        else:
            ax.bxp([s], positions=[k], widths=0.62, orientation="horizontal", showfliers=False, patch_artist=True, manage_ticks=False,
                   whiskerprops=e, capprops=e, boxprops=dict(facecolor=c, edgecolor=st["text_secondary"], linewidth=1.1),
                   medianprops=dict(color=ink(c, st), linewidth=median_line))
            end = s["whishi"]
        ax.annotate(f"${s['med']:.0f}", (max(end, s["med"]), k), xytext=(7, 0), textcoords="offset points", va="center", fontsize=size,
                    fontweight="bold", color=st["text_primary"], path_effects=halo, zorder=6, annotation_clip=False)
    ax.set_xlim(0, roof * 1.14)
