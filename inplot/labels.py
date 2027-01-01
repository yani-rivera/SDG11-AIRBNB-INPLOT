"""Place names on a crowded map: beside their hexagon when there is a clear spot, else farther away with a thin line."""

import math

import numpy as np


def _gap(rect, x, y, r):
    """Distance from a rectangle to a circle; negative when they overlap."""
    return math.hypot(max(rect[0] - x, 0, x - rect[2]), max(rect[1] - y, 0, y - rect[3])) - r


def _overlap(a, b):
    return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))


def place(items, hexagons, fs, area, busy=(), over=4):
    """items: (x, y, width in points, name), hexagons: the same without a name, for all of them; inches from the top left.
    busy: rectangles that are already taken, e.g. by a text. over: cost of a line that crosses another hexagon.
    Returns (x, y, name, line), line = its two ends, or None when the name is beside its hexagon."""
    circles = [(x, y, d / 144 * 1.155) for x, y, d in hexagons]
    done, lines, out = list(busy), [], []
    for x, y, d, name in items:
        w, h, r = len(name) * fs * 0.6 / 72, fs * 1.25 / 72, d / 144 * 1.155
        others = [c for c in circles if abs(c[0] - x) + abs(c[1] - y) > 1e-6]
        spots = [(x + s * w, y + v * (r + h / 2 + 0.05), None) for s in (0, -0.25, 0.25) for v in (1, -1)]
        spots += [(x + v * (r + w / 2 + 0.03), y + s * r, None) for s in (0, -0.4, 0.4) for v in (1, -1)]
        for far in np.arange(0.3, 3.1, 0.2):
            for a in np.radians(np.arange(0, 360, 15)):
                u, v = math.cos(a), math.sin(a)
                half = min(w / 2 / max(abs(u), 1e-6), h / 2 / max(abs(v), 1e-6))
                spots.append((x + u * (r + far + half), y + v * (r + far + half), ((x + u * r * 0.8, y + v * r * 0.8), (x + u * (r + far - 0.04), y + v * (r + far - 0.04)))))

        def cost(s):
            rect = (s[0] - w / 2, s[1] - h / 2, s[0] + w / 2, s[1] + h / 2)
            gaps = [_gap(rect, *c) for c in others]
            total = sum(3 + 10 * -g for g in gaps if g < 0.02) + 20 * sum(_overlap(rect, b) > 0 for b in done)
            total += 20 * (rect[0] < area[0] or rect[1] < area[1] or rect[2] > area[2] or rect[3] > area[3])
            if s[2] is None:                         # beside another hexagon it would look like its name
                total += 2 * sum(0.02 <= g < 0.12 for g in gaps)
                return total + 0.05 * abs(s[0] - x) + 20 * sum(_cuts(line, rect) for line in lines)
            (ax, ay), (bx, by) = s[2]
            total += 0.6 + 0.8 * math.hypot(bx - ax, by - ay)
            t = np.linspace(0, 1, 40)
            px, py = ax + (bx - ax) * t, ay + (by - ay) * t
            total += over * sum((np.hypot(px - c[0], py - c[1]) < c[2] + 0.03).any() for c in others)
            return total + 20 * sum(_cuts(s[2], b) for b in done) + 20 * sum(_cuts(line, rect) for line in lines)
        s = min(spots, key=cost)
        done.append((s[0] - w / 2, s[1] - h / 2, s[0] + w / 2, s[1] + h / 2))
        if s[2]:
            lines.append(s[2])
        out.append((s[0], s[1], name, s[2]))
    return out


def _cuts(line, rect) -> bool:
    t = np.linspace(0, 1, 40)
    (ax, ay), (bx, by) = line
    px, py = ax + (bx - ax) * t, ay + (by - ay) * t
    return bool(((px > rect[0]) & (px < rect[2]) & (py > rect[1]) & (py < rect[3])).any())
