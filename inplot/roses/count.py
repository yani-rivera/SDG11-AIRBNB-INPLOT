"""The places within reach of each building, and the tree of their categories."""
import numpy as np
import pandas as pd

from .config import OTHER


def split_path(text, groups, move=None) -> tuple:
    """'food_and_drink > restaurant' -> its levels. An unknown level 1 goes under 'other', keeping its levels.
    move: {category: group}, for a category that belongs in another group."""
    levels = tuple(x.strip() for x in str(text or "").split(">") if x.strip())
    for i, x in enumerate(levels):
        if x in (move or {}):
            levels = (move[x], *levels[i:])
            break
    if not levels:
        return (OTHER,)
    return levels if levels[0] in groups else (OTHER, *levels)


def prepare(cfg: dict, net, places: pd.DataFrame, groups, move=None) -> tuple:
    """Every clean place near a street, also those that What's Downstairs does not put in a column."""
    snapped = [net.snap(p) for p in places.geometry]
    ok = np.array([s[2] <= cfg["cleaning"]["snap_max_m"] for s in snapped], dtype=bool)
    use = places[ok].copy()
    use["snapped"] = [s for s, k in zip(snapped, ok) if k]
    use["path"] = [split_path(t, groups, move) for t in use.label_path.fillna("")]
    return use.reset_index(drop=True), int((~ok).sum())


def grow(paths) -> dict:
    """{'n': places, 'kids': {category: the same}}"""
    root = {"n": 0, "kids": {}}
    for path in paths:
        root["n"] += 1
        node = root
        for x in path:
            node = node["kids"].setdefault(x, {"n": 0, "kids": {}})
            node["n"] += 1
    return root


def depth(node: dict) -> int:
    return 1 + max(map(depth, node["kids"].values())) if node["kids"] else 0


def around(net, use, blds, reach: float) -> list[dict]:
    out = []
    for b in blds.itertuples():
        start = net.snap(b.geometry)
        done = net.reach(start, reach + 50)
        metres = np.array([net.distance(done, start, s) for s in use.snapped])
        near = use[metres <= reach].assign(in_it=False)
        out.append({"building": b.building, "label": b.label, "point": b.geometry, "done": done, "places": near, "tree": grow(near.path), "shape": None,
                    "extra": {"reach_m": reach, "in_whats_downstairs": int(near["column"].notna().sum())}})
    return out


def with_paths(places, groups, move=None):
    return places.assign(path=[split_path(t, groups, move) for t in places.label_path.fillna("")]).reset_index(drop=True)


def commonest(places, group: str, n: int) -> list[tuple]:
    """The most common last levels of a group. Those with nothing more specific than the group are not named."""
    last = pd.Series([p[-1] for p in places.path if p[0] == group and len(p) > 1], dtype=object)
    c = last.value_counts()
    return sorted(c.items(), key=lambda x: (-x[1], x[0]))[:n]


def by_group(rose: dict) -> dict:
    """{group: places in the building}"""
    return pd.Series([p[0] for p in rose["places"].path[rose["places"].in_it]], dtype=object).value_counts().to_dict()


def tables(roses: list[dict], groups) -> dict:
    rows, cats = [], []
    for r in roses:
        kids = r["tree"]["kids"]
        apart = "in_building" in r["extra"]
        home = {}
        for path in r["places"].path[r["places"].in_it]:
            for i in range(len(path)):
                home[path[:i + 1]] = home.get(path[:i + 1], 0) + 1
        rows.append({"building": r["building"], "total": r["tree"]["n"], **r["extra"],
                     **{g: kids.get(g, {"n": 0})["n"] for g in groups}})

        def walk(node, path):
            for k, v in node["kids"].items():
                cats.append({"building": r["building"], "level": len(path) + 1, "path": " > ".join([*path, k]), "places": v["n"],
                             **({"in_building": home.get((*path, k), 0)} if apart else {})})
                walk(v, [*path, k])
        walk(r["tree"], [])
    return {"buildings": pd.DataFrame(rows).sort_values("total", ascending=False), "categories": pd.DataFrame(cats)}
