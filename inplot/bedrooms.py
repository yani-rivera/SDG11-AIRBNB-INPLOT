"""Apartments by number of bedrooms, as the card says it. One value per listing: the most common over the months."""

from pathlib import Path

import pandas as pd

from inplot.map_data import ID_NAMES

UNKNOWN = "not stated"


def read_bedrooms(files, root: Path, c: dict) -> pd.DataFrame:
    """id, month, bedrooms, studio from the card tables; studio is optional."""
    parts = []
    for f in files:
        f = f["path"] if isinstance(f, dict) else f
        d = pd.read_csv(root / f, dtype=str, encoding="utf-8-sig").fillna("")
        if not {c["id"], c["month"], c["bedrooms"]} <= set(d.columns):
            raise SystemExit(f"{f} needs the columns {c['id']}, {c['month']}, {c['bedrooms']}; it has {list(d.columns)}")
        studio = d["studio"] if "studio" in d.columns else ""
        parts.append(pd.DataFrame({"id": d[c["id"]].str.strip(), "month": d[c["month"]], "bedrooms": d[c["bedrooms"]], "studio": studio}))
    return pd.concat(parts, ignore_index=True)


def group(bedrooms: str, studio: str, top: int) -> str | None:
    """A written number of bedrooms wins; a studio is one that says 0, or says studio with no number."""
    n = pd.to_numeric(bedrooms, errors="coerce")
    if n >= 1:
        return f"{top}+" if n >= top else str(int(n))
    if n == 0 or str(studio).strip().lower() in ("true", "1", "1.0", "yes"):
        return "Studio"
    return None


def split(prices: pd.DataFrame, files, root: Path, months: list[str], c: dict, top: int) -> pd.DataFrame:
    """The price table with type = number of bedrooms."""
    d = read_bedrooms(files, root, c)
    d = d[d["month"].isin(months)]
    d["group"] = [group(b, s, top) for b, s in zip(d["bedrooms"], d["studio"])]
    d = d.dropna(subset=["group"])
    one = d.groupby("id")["group"].agg(lambda s: s.mode().iloc[0])
    changed = int((d.groupby("id")["group"].nunique() > 1).sum())
    if changed:
        print(f"note: {changed} listings show a different number of bedrooms in some month; the most common one is used")
    id_col = next(x for x in ID_NAMES if x in prices.columns)
    return prices.assign(type=prices[id_col].astype(str).str.strip().map(one).fillna(UNKNOWN))
