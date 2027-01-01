"""What every chart carries besides its panels: the city above the title; the source, how to cite, the author and the logo below."""

import textwrap
from pathlib import Path

import matplotlib.pyplot as plt

from inplot.language import tr
from inplot.signature import _city, _places, logo_path

ABOVE, BELOW = 0.32, 1.05                            # inches added to the figure


def city_name(root: Path, code: str) -> str:
    return _city(_places(root), code)["city"]


def grow(fig, above: float, below: float) -> None:
    """A taller page; everything already drawn keeps its size and moves up by `below` inches."""
    W, H = fig.get_size_inches()
    new = H + above + below
    fig.set_layout_engine("none")
    boxes = [(ax, ax.get_position()) for ax in fig.axes]
    legends = [(g, g.get_bbox_to_anchor().transformed(fig.transFigure.inverted())) for g in fig.legends]
    texts = [(t, t.get_position()) for t in fig.texts]
    fig.set_size_inches(W, new)
    for ax, b in boxes:
        ax.set_position([b.x0, (b.y0 * H + below) / new, b.width, b.height * H / new])
    for t, (x, y) in texts:
        t.set_position((x, (y * H + below) / new))
    for g, b in legends:
        g.set_bbox_to_anchor((b.x0, (b.y0 * H + below) / new), fig.transFigure)


def finish(fig, root: Path, code: str, pcfg: dict, st: dict, cite: str, source: str) -> None:
    grow(fig, ABOVE, BELOW)
    W, H = fig.get_size_inches()
    c, sig, size, x = _city(_places(root), code), pcfg["signature"], st["font_size"], 0.01
    fig.text(x, 1 - 0.14 / H, f"{c['city']}, {c['country']}".upper(), va="top", fontsize=size, fontweight="bold", color=st["text_secondary"])
    fig.add_artist(plt.Line2D([x, 0.99], [0.92 / H] * 2, color=st["grid"], lw=1))
    room = int((W * 0.98 - 2.9) * 72 / (size * 0.5))
    fig.text(x, 0.82 / H, "\n".join(textwrap.fill(s, room) for s in (source, f"{tr('How to cite')}: {cite}")), va="top", linespacing=1.35, fontsize=size - 1.5, color=st["text_secondary"])
    fig.text(0.99, 0.12 / H, f"{sig['author']} · ORCID {sig['orcid']}", ha="right", fontsize=size - 1.5, color=st["text_primary"])
    logo = logo_path(root, sig)
    if logo:
        ax = fig.add_axes([0.99 - 1.8 / W, 0.32 / H, 1.8 / W, 0.52 / H])
        ax.imshow(plt.imread(logo))
        ax.set_anchor("E")
        ax.axis("off")
