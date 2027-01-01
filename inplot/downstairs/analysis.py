"""Count what is within reach of each building and of ordinary streets."""
import random

import geopandas as gpd
import numpy as np
import pandas as pd


def frame(cfg):
    """Map frame in metres: x0, y0, x1, y1."""
    w, s, e, n = cfg["area"]["bbox"]
    c = gpd.GeoSeries(gpd.points_from_xy([w, e], [s, n]), crs=4326).to_crs(cfg["area"]["metric_crs"])
    return c[0].x, c[0].y, c[1].x, c[1].y


def snap_places(cfg, net, places):
    snapped = [net.snap(p) for p in places.geometry]
    ok = np.array([s[2] <= cfg["cleaning"]["snap_max_m"] for s in snapped])
    use = places[ok & places["column"].notna().to_numpy()].copy()
    use["snapped"] = [s for s, k, c in zip(snapped, ok, places["column"].notna()) if k and c]
    return use.reset_index(drop=True), int((~ok).sum())


def around(cfg, net, use, point):
    limit = max(cfg["reach_m"])
    start = net.snap(point)
    done = net.reach(start, limit + 50)
    return done, np.array([net.distance(done, start, s) for s in use.snapped])


def counts(cfg, use, metres):
    near, far = cfg["reach_m"]
    row = use["column"][metres <= far].value_counts().reindex(list(cfg["columns"]), fill_value=0)
    return {**row.to_dict(), "total": int(row.sum()), f"total_{near}m": int((metres <= near).sum())}


def buildings(cfg, net, use, blds):
    rows, reaches, nearest = [], [], np.full(len(use), np.inf)
    for b in blds.itertuples():
        done, metres = around(cfg, net, use, b.geometry)
        reaches.append(done)
        nearest = np.minimum(nearest, metres)
        rows.append({"building": b.building, "label": b.label, **counts(cfg, use, metres)})
    return pd.DataFrame(rows), reaches, nearest


def to_landmarks(net, blds, marks, limit=5000):
    """Metres along the streets from every building to every landmark; empty when it is farther than the limit."""
    ends = {m.label: net.snap(m.geometry) for m in marks.itertuples()}
    rows = []
    for b in blds.itertuples():
        start = net.snap(b.geometry)
        done = net.reach(start, limit)
        rows.append({"building": b.building, **{k: round(d) if (d := net.distance(done, start, e)) < limit else None for k, e in ends.items()}})
    return pd.DataFrame(rows)


def baseline(cfg, net, use):
    """The same counts from random street points inside the frame (longer streets weigh more)."""
    x0, y0, x1, y1 = frame(cfg)
    rng = random.Random(cfg["baseline"]["seed"])
    c = net.streets.geometry.centroid
    ids = [i for i, p in enumerate(c) if x0 < p.x < x1 and y0 < p.y < y1]
    chosen = rng.choices(ids, weights=[net.edges[i][2] for i in ids], k=cfg["baseline"]["points"])
    rows = []
    for i in chosen:
        line = net.streets.geometry.iloc[i]
        _, metres = around(cfg, net, use, line.interpolate(rng.random() * line.length))
        rows.append(counts(cfg, use, metres))
    return pd.DataFrame(rows)
