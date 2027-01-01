"""Place the names on the map by themselves: beside each square, without covering a square, another name or the edge."""
import math

import numpy as np

SIDES = [(1, .8), (1, -.8), (-1, .8), (-1, -.8), (1, 0), (-1, 0), (0, 1), (0, -1)]


def overlap(a, b) -> float:
    return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))


def crosses(line, box) -> bool:
    t = np.linspace(0, 1, 30)
    x, y = line[0] + (line[2] - line[0]) * t, line[1] + (line[3] - line[1]) * t
    return bool(((x > box[0]) & (x < box[2]) & (y > box[1]) & (y < box[3])).any())


def place(items, taken, dots, area):
    """items: (x, y, half the square, width of the name, its height), all in points. taken: rectangles that must stay clear.
    dots: (x, y) better left visible. Returns for each one: the centre of its name, and the line to it when it is far."""
    squares = [(x - h - 2, y - h - 2, x + h + 2, y + h + 2) for x, y, h, _, _ in items]
    names, lines, out = [], [], {}
    crowd = [sum(math.hypot(a[0] - b[0], a[1] - b[1]) < 90 for b in items) for a in items]
    for i in sorted(range(len(items)), key=lambda k: -crowd[k]):      # the most crowded choose first
        x, y, h, w, t = items[i]
        best = None
        for far in (4, 14, 28, 44, 62, 84, 110):
            for sx, sy in SIDES:
                cx = x + sx * (h + far * (1 if sy == 0 or abs(sx) == 0 else .7) + w / 2)
                cy = y + sy * (h + far + t / 2) if abs(sy) == 1 else y + sy * (h + far * .7)
                box = (cx - w / 2 - 2, cy - t / 2 - 1, cx + w / 2 + 2, cy + t / 2 + 1)
                edge = (min(max(x, box[0]), box[2]), min(max(y, box[1]), box[3]))
                line = (x, y, *edge) if far > 14 else None
                cost = far * .12 + (sy < 0) * .4 + (sx < 0) * .3
                cost += 60 * sum(overlap(box, q) > 0 for k, q in enumerate(squares) if k != i)
                cost += 60 * sum(overlap(box, q) > 0 for q in [*names, *taken]) + 60 * sum(crosses(q, box) for q in lines)
                cost += 200 * (box[0] < area[0] or box[1] < area[1] or box[2] > area[2] or box[3] > area[3])
                if line:
                    cost += 2 + 40 * sum(crosses(line, q) for k, q in enumerate(squares) if k != i) + 40 * sum(crosses(line, q) for q in names)
                if len(dots):
                    cost += .25 * int(((dots[:, 0] > box[0]) & (dots[:, 0] < box[2]) & (dots[:, 1] > box[1]) & (dots[:, 1] < box[3])).sum())
                if best is None or cost < best[0]:
                    best = (cost, cx, cy, line, box)
        out[i] = best[1:4]
        names.append(best[4])
        if best[3]:
            lines.append(best[3])
    return [out[i] for i in range(len(items))]
