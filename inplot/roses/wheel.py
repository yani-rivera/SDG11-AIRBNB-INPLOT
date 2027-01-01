"""The wheel: one ring per level, the angle is the number of places. Clockwise from the top."""
import math

from matplotlib.colors import to_rgb
from matplotlib.patches import Wedge


def lighter(color: str, share: float) -> tuple:
    return tuple(c + (1 - c) * min(share, .8) for c in to_rgb(color))


def slices(tree: dict, groups: dict, levels: int, cfg: dict):
    """(start and end in turns, inner and outer radius, colour, level, path) of every piece."""
    w = cfg["wheel"]
    step = (1 - w["first_ring"]) / max(levels - 1, 1)
    edges = [w["hole"], *(w["first_ring"] + step * i for i in range(levels))]
    out = []

    def ring(node, start, path):
        first = not path
        kids = sorted(node["kids"].items(), key=lambda x: list(groups).index(x[0]) if first else (-x[1]["n"], x[0]))
        for key, kid in kids:
            end, here = start + kid["n"] / tree["n"], [*path, key]
            level = len(path)
            out.append((start, end, edges[level], edges[level + 1], lighter(groups[here[0]]["color"], level * w["lighter_by_level"]), level, here))
            ring(kid, start, here)
            start = end
    if tree["n"]:
        ring(tree, 0, [])
    return out


def draw(ax, pieces, x, y, radius, edge):
    for a, b, r0, r1, color, level, _ in pieces:
        ax.add_patch(Wedge((x, y), r1 * radius, 90 - b * 360, 90 - a * 360, width=(r1 - r0) * radius, fc=color, ec=edge,
                           lw=1.4 if level == 0 else min(.7, (b - a) * 60), zorder=4))


def anchors(pieces, x, y, radius):
    """For each group: where its name's line starts (just outside its deepest ring in the middle of its angle), and where it leaves the wheel."""
    out, rim = [], max(p[3] for p in pieces) + 0.03
    for a, b, _, r1, _, level, path in pieces:
        if level:
            continue
        mid = (a + b) / 2
        far = max(p[3] for p in pieces if p[6][0] == path[0] and p[0] <= mid <= p[1])
        t = 2 * math.pi * mid
        out.append((path[0], x + math.sin(t) * far * radius, y + math.cos(t) * far * radius, math.sin(t) >= 0, x + math.sin(t) * rim * radius, y + math.cos(t) * rim * radius))
    return out


def spread(wanted: list[float], gap: float, low: float, high: float) -> list[float]:
    """Heights from top to bottom, as near as possible to the wanted ones, never closer than gap. It pushes up as much as down."""
    if not wanted:
        return []
    down = _push(wanted, gap, low, high)
    up = [-v for v in _push([-v for v in reversed(wanted)], gap, -high, -low)][::-1]
    return [(a + b) / 2 for a, b in zip(down, up)]


def _push(wanted: list[float], gap: float, low: float, high: float) -> list[float]:
    gap = min(gap, (high - low) / max(len(wanted) - 1, 1))
    y = []
    for v in wanted:
        y.append(min(v, high) if not y else min(v, y[-1] - gap))
    if y[-1] < low:
        y[-1] = low
        for i in range(len(y) - 2, -1, -1):
            y[i] = max(y[i], y[i + 1] + gap)
    return y
