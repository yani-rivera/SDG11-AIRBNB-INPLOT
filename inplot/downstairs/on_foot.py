"""Is there at least one place of each kind within reach of each building? Yes, no, or still to be checked."""
import numpy as np
import pandas as pd

from .places import assign_columns

COLUMNS = ["building", "kind", "answer", "place", "checked_on", "source", "hints"]
YES, NO, ASK = "yes", "no", "ask"


def read_checks(path) -> pd.DataFrame:
    """The answers of a person. An answer is yes or no; anything else stops, so that a typing mistake is not lost."""
    if not path.exists():
        return pd.DataFrame(columns=COLUMNS)
    t = pd.read_csv(path, dtype=str, encoding="utf-8-sig").fillna("").apply(lambda c: c.str.strip())
    lost = set(COLUMNS) - set(t.columns)
    if lost:
        raise SystemExit(f"{path.name} has no column {sorted(lost)}")
    t["answer"] = t.answer.str.lower().replace({"sí": YES, "si": YES, "y": YES, "n": NO})
    bad = t[~t.answer.isin([YES, NO, ""])]
    if len(bad):
        raise SystemExit(f"{path.name}: write yes or no in answer; now there is {sorted(set(bad.answer))} ({bad.building.iloc[0]}, {bad.kind.iloc[0]})")
    twice = t[t.duplicated(["building", "kind"], keep=False)]
    if len(twice):
        raise SystemExit(f"{path.name}: {twice.building.iloc[0]}, {twice.kind.iloc[0]} is there twice")
    return t


def low_confidence(cfg, blds, raw, kinds, k) -> dict:
    """(building, kind) -> names of places that are left out of the counts, near the building in a straight line."""
    d = raw[(raw.counted.astype(str).str.lower() != "true") & raw.name.notna()].copy()
    d["column"] = assign_columns(d.label_path.fillna(""), cfg["columns"])
    out = {}
    for b in blds.itertuples():
        m = np.hypot((d.lat - b.lat) * 110574, (d.lon - b.lon) * 111320 * np.cos(np.radians(b.lat)))
        for kind in kinds:
            near = d[(m <= max(cfg["reach_m"])) & (d["column"] == kind)].sort_values("confidence", ascending=False).head(k)
            out[b.building, kind] = "; ".join(f"{r.name_} ({r.confidence:.2f}, {m[r.Index]:.0f} m)" for r in near.rename(columns={"name": "name_"}).itertuples())
    return out


def malls_near(walk: pd.DataFrame, malls: pd.DataFrame, limit: float) -> dict:
    """building -> the malls within reach along the streets, with what their directory lists."""
    w = walk.set_index("building")
    return {b: [m for m in malls.itertuples() if m.label in w.columns and w.at[b, m.label] <= limit] for b in w.index}


def answers(table, kinds, near, checks) -> pd.DataFrame:
    """One row for each building and kind. A person comes first, then the places, then the malls."""
    person = {(r.building, r.kind): r for r in checks.itertuples() if r.answer}
    rows = []
    for b in table.itertuples():
        counts = table.loc[b.Index]
        for kind in kinds:
            mall = next((m.label for m in near.get(b.building, []) if kind in str(m.has).split("|")), "")
            if p := person.get((b.building, kind)):
                a, why = p.answer, f"checked by a person: {p.place or p.source or p.checked_on}"
            elif counts[kind] > 0:
                a, why = YES, f"{int(counts[kind])} in the places"
            elif mall:
                a, why = YES, f"directory of {mall}"
            else:
                a, why = ASK, ""
            rows.append({"building": b.building, "label": b.label, "kind": kind, "answer": a, "from": why})
    return pd.DataFrame(rows)


def write_checks(path, checks, result, hints) -> tuple[pd.DataFrame, int]:
    """Adds the new questions. What a person wrote never changes; an old question without an answer goes when it was found."""
    ask = result[result.answer == ASK]
    open_ = set(zip(ask.building, ask.kind))
    written = (checks[["answer", "place", "checked_on", "source"]] != "").any(axis=1).to_numpy(bool)
    old = checks[written | np.array([k in open_ for k in zip(checks.building, checks.kind)], dtype=bool)]
    have = set(zip(old.building, old.kind))
    new = [{"building": r.building, "kind": r.kind, "answer": "", "place": "", "checked_on": "", "source": "", "hints": hints.get((r.building, r.kind), "")}
           for r in ask.itertuples() if (r.building, r.kind) not in have]
    t = pd.concat([old, pd.DataFrame(new, columns=COLUMNS)], ignore_index=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    t.to_csv(path, index=False, encoding="utf-8-sig")
    return t, len(ask)
