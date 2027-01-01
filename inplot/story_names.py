"""Names beside the hexagons of the story posters. A name never touches another name, and it is always nearest to its own hexagon;
when there is no such place, it goes to the nearest free space, with a line."""

import numpy as np
from matplotlib.font_manager import FontProperties
from matplotlib.textpath import TextPath

PAD = 0.07                                           # inches, around each name
DIRECTIONS = np.radians(np.arange(0, 360, 15))
CORNER = 1 / 72 / np.sqrt(3)                          # a hexagon reaches its corners, farther than its sides
STEPS = np.arange(0, 2.6, 0.1)                      # inches, farther and farther from the hexagon


def width(name, points):
    """Real width in inches, not an estimate by the number of letters."""
    return TextPath((0, 0), name.replace("$", r"\$"), size=points, prop=FontProperties(weight="bold"), usetex=False).get_extents().width / 72


def gap(rect, x, y, r):
    """Distance from a rectangle to a circle; negative = they touch."""
    return np.hypot(np.maximum(np.maximum(rect[0] - x, x - rect[2]), 0), np.maximum(np.maximum(rect[1] - y, y - rect[3]), 0)) - r


def overlap(a, b, pad=0.0):
    return min(a[2], b[2]) + pad > max(a[0], b[0]) and min(a[3], b[3]) + pad > max(a[1], b[1])


def cross(p, q, a, b):
    def side(o, u, v):
        return (u[0] - o[0]) * (v[1] - o[1]) - (u[1] - o[1]) * (v[0] - o[0])
    return side(p, q, a) * side(p, q, b) < 0 and side(a, b, p) * side(a, b, q) < 0


def through(a, b, rect):
    p = np.linspace(a, b, 40)
    return bool(((p[:, 0] > rect[0]) & (p[:, 0] < rect[2]) & (p[:, 1] > rect[1]) & (p[:, 1] < rect[3])).any())


def candidates(x, y, r, w, h, circles, area, taken):
    """[(cost, rectangle, line)], without looking yet at the other names."""
    found = []
    for step in STEPS:
        for t in DIRECTIONS:
            c, s = np.cos(t), np.sin(t)
            reach = r + 0.04 + step + min(w / 2 / max(abs(c), 1e-6), h / 2 / max(abs(s), 1e-6))
            cx, cy = x + c * reach, y + s * reach
            rect = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
            if rect[0] < area[0] or rect[1] < area[1] or rect[2] > area[2] or rect[3] > area[3] or any(overlap(rect, k, 0.1) for k in taken):
                continue
            others = gap(rect, circles[:, 0], circles[:, 1], circles[:, 2]) if len(circles) else np.array([9.0])
            if others.min() < 0.03:
                continue
            own = gap(rect, x, y, r)
            if own < 0.01:                                       # never on its own hexagon
                continue
            tilt = abs(np.sin(2 * t))                            # centred: above or below, or at a side
            line, cost = None, 6 * own + 0.25 * abs(c) + 0.8 * tilt
            if own > 0.2 or own > others.min() - 0.02:          # it could be read as the name of another one
                edge = np.array([np.clip(x, rect[0] + 0.1, rect[2] - 0.1), np.clip(y, rect[1], rect[3])])
                v = edge - (x, y)
                start = np.array([x, y]) + v / np.hypot(*v) * (r - 0.05)
                p = np.linspace(start, edge, 40)
                hit = np.hypot(p[:, None, 0] - circles[None, :, 0], p[:, None, 1] - circles[None, :, 1]) < circles[None, :, 2] if len(circles) else np.zeros((1, 1))
                line = (tuple(start), tuple(edge))
                cost += 4 + 25 * hit.any(0).sum() + 1.5 * hit.any(1).sum()
            found.append((cost, rect, line))
    return sorted(found, key=lambda f: f[0])[:150]


def place(named, spots, points, area, taken):
    """named: [(x, y, width of the hexagon in points, name)]; spots: all the hexagons, same units. Returns [(x, y, name, line, rectangle)]."""
    h = points * 1.15 / 72
    options = []
    for x, y, d, name in named:
        circles = np.array([(a, b, e * CORNER) for a, b, e in spots if (a, b) != (x, y)]).reshape(-1, 3)
        options.append(candidates(x, y, d * CORNER, width(name, points), h, circles, area, taken))

    def clash(a, b):
        n = 200 * overlap(a[1], b[1], PAD)
        n += 60 * (a[2] is not None and through(*a[2], b[1])) + 60 * (b[2] is not None and through(*b[2], a[1]))
        if a[2] and b[2]:
            n += 60 * cross(*a[2], *b[2])
        return n
    keep = [i for i, o in enumerate(options) if o]
    now = {i: options[i][0] for i in keep}
    for _ in range(12):                              # each name moves while another place is better
        before = dict(now)
        for i in keep:
            rest = [now[j] for j in keep if j != i]
            now[i] = min(options[i], key=lambda o: o[0] + sum(clash(o, r) for r in rest))
        if now == before:
            break
    for i, (*_, name) in enumerate(named):
        if i not in now:
            print(f"no room on the map for the name: {name}")
    return [((r[0] + r[2]) / 2, (r[1] + r[3]) / 2, named[i][3], line, r) for i, (_, r, line) in now.items()]
