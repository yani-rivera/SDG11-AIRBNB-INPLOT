"""Number of bedrooms of each listing, to compare apartments of the same size. For chart_uid_box.py."""

from pathlib import Path

import pandas as pd

from inplot.map_data import ID_NAMES

NO = {"", "0", "0.0", "false", "no", "nan"}


def size_label(bedrooms: str, studio: str) -> str:
    if studio.strip().lower() not in NO:
        return "Studio"
    n = pd.to_numeric(bedrooms, errors="coerce")
    if pd.isna(n):
        return ""
    if n == 0:
        return "Studio"
    return "1 bedroom" if n == 1 else f"{n:g} bedrooms"


def listing_sizes(files: list, root: Path, bcfg: dict) -> pd.Series:
    """listing id -> size label, the most frequent one across the captures."""
    parts = []
    for f in files:
        head = pd.read_csv(root / f, dtype=str, encoding=bcfg["encoding"], nrows=0).columns
        if bcfg["column"] not in head or bcfg["id"] not in head:
            continue
        use = [c for c in (bcfg["id"], bcfg["column"], bcfg["studio"]) if c in head]
        d = pd.read_csv(root / f, dtype=str, encoding=bcfg["encoding"], usecols=use).fillna("")
        studio = d[bcfg["studio"]] if bcfg["studio"] in d else pd.Series("", index=d.index)
        size = [size_label(b, s) for b, s in zip(d[bcfg["column"]], studio)]
        parts.append(pd.DataFrame({"id": d[bcfg["id"]].str.strip(), "size": size}))
    if not parts:
        raise SystemExit(f"no '{bcfg['column']}' column in the card files")
    s = pd.concat(parts)
    return s[s["size"] != ""].groupby("id")["size"].agg(lambda v: v.mode().iloc[0])


def add_size(prices: pd.DataFrame, files: list, root: Path, bcfg: dict) -> tuple[pd.DataFrame, dict]:
    id_col = next((c for c in ID_NAMES if c in prices.columns), None)
    if id_col is None:
        raise SystemExit(f"no listing id column in the price table. Columns: {list(prices.columns)}")
    size = prices[id_col].astype(str).map(listing_sizes(files, root, bcfg)).fillna("")
    unknown = int((size == "").sum())
    print(f"{unknown} of {len(prices)} listing-months have no number of bedrooms and are left out")
    return prices.assign(size=size)[size != ""], {"listing_months": len(prices), "no_bedrooms": unknown}


def size_order(label: str) -> float:
    return 0 if label == "Studio" else float(label.split()[0])
