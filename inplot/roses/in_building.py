"""The places in each building: its outline, and the points on it."""
import geopandas as gpd
import pandas as pd

from inplot import shared_points as SP
from inplot.downstairs import places

from . import count, outlines


def load(cfg: dict, dcfg: dict, listed, blds, city: str) -> tuple[list[dict], dict, list[str]]:
    crs = dcfg["area"]["metric_crs"]
    shapes = outlines.overture(cfg, city, crs)
    mine, notes = outlines.own(cfg, city, list(blds.building), crs)
    chosen = outlines.choose(cfg, blds, shapes, mine)
    if len(mine):                                    # what Overture has under one of yours is the same building, or an old one
        shapes = shapes[~shapes.geometry.representative_point().within(mine.geometry.union_all())]
        shapes = shapes.drop(index=[r for r in chosen.loc[chosen.status == "overture", "row"] if r not in shapes.index], errors="ignore")
        shapes = pd.concat([shapes[["geometry"]], mine[["geometry"]].set_axis([f"own {k}" for k in mine.index])])
    shared = SP.is_default(listed, dcfg["cleaning"]["default_point_min"], dcfg["keep_points"])
    # many places on one point is what a tower looks like, so here they are not thrown away: they are counted and reported
    keep_all = {**dcfg, "cleaning": {**dcfg["cleaning"], "default_point_min": len(listed) + 1}}
    found, stats = places.load(keep_all, listed.assign(shared=shared))
    stats.pop("left_out_default_point")
    found = count.with_paths(found, cfg["groups"], cfg.get("move"))
    if cfg["shared_points"] == "leave_out":
        found = found[~found.shared].reset_index(drop=True)

    home = {}
    for r in chosen.itertuples():
        if r.status == "not known":
            notes.append(f"{r.building}: outline not known, {r.why}. Draw it: python scripts/building_outlines.py")
            continue
        key = f"own {int(r.row)}" if r.status == "yours" else int(r.row)
        if key not in shapes.index:
            notes.append(f"{r.building}: its outline of Overture is under one of yours, so it is not used")
            continue
        if key in home.values():
            other = next(k for k, v in home.items() if v == key)
            notes.append(f"{r.building} and {other} are on the same outline, so both have the same places")
        if r.metres_away:
            notes.append(f"{r.building}: its position is {r.metres_away:.0f} m from the outline that was used")
        home[r.building] = key
    if not home:
        return [], stats, notes

    near = found[found.distance(shapes.geometry.loc[list(set(home.values()))].union_all()) <= cfg["beside_m"]]
    joined = gpd.sjoin(near[["geometry"]], shapes[["geometry"]], predicate="intersects")
    under = joined.groupby(level=0)["index_right"].agg(set).to_dict()
    mine = set(home.values())
    out = []
    for b in blds[blds.building.isin(list(home))].itertuples():
        i = home[b.building]
        away = near.distance(shapes.geometry.loc[i])
        on = [i in under.get(k, ()) for k in near.index]
        # beside the wall: only if it is on no other building, and no other of these buildings is nearer
        others = [near.distance(shapes.geometry.loc[j]) for j in mine - {i}]
        beside = [(k not in under) and away[k] <= cfg["beside_m"] and all(away[k] <= o[k] for o in others) for k in near.index]
        got = near[[x or y for x, y in zip(on, beside)]].assign(in_it=True)
        out.append({"building": b.building, "label": b.label, "point": b.geometry, "done": {}, "shape": shapes.geometry.loc[i], "places": got,
                    "tree": count.grow(got.path), "extra": {"beside_the_wall": sum(beside), "on_a_shared_point": int(got.shared.sum()),
                                                            "outline": "yours" if str(i).startswith("own ") else "overture", "outline_m2": round(shapes.geometry.loc[i].area)}})
        for (la, lo), n in got[got.shared].groupby(["lat", "lon"]).size().items():
            notes.append(f"{b.building}: {n} places are on one exact point, {la:.5f},{lo:.5f}. Is it the building, or a default position?")
    return out, stats, notes


def with_nearby(roses: list[dict], around: list[dict], dcfg: dict) -> list[dict]:
    """The places in each building, and those within reach along the streets that are not in it. Each place counts once."""
    home, out = {r["building"]: r for r in roses}, []
    for a in around:                                  # a building without a known outline keeps its nearby places
        r = home.get(a["building"])
        got = a["places"]
        if r is not None:
            near = a["places"][~a["places"].id.isin(r["places"].id)]
            got = pd.concat([r["places"], near]).reset_index(drop=True)
            got = places.drop_duplicates(got, dcfg["cleaning"]["duplicate_m"])       # the ones inside come first, so they stay
        inside = int(got.in_it.sum())
        out.append({**a, "shape": r["shape"] if r else None, "places": got, "tree": count.grow(got.path),
                    "known": r is not None,      # not known is not the same as 0
                    "extra": {"in_building": inside if r else None, "nearby": len(got) - inside, "outline": "not known", **(r["extra"] if r else {})}})
    return out
