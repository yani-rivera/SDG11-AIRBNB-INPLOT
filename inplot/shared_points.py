"""Points where many places share one exact position. Most are a default position (the center of a colonia); a real mall can be one too."""

import pandas as pd
import yaml

FORMAT = "{:.5f}"


def point_key(d: pd.DataFrame) -> pd.Series:
    return d["lat"].astype(float).map(FORMAT.format) + "," + d["lon"].astype(float).map(FORMAT.format)


def clean(points) -> list[str]:
    """14.0885, -87.18425 and 14.08850,-87.18425 are the same point."""
    out = []
    for p in points or []:
        try:
            lat, lon = (float(x) for x in str(p).split(","))
        except ValueError:
            raise SystemExit(f"keep_points: {p!r} is not a point. Copy it as scripts/shared_points.py writes it, in quotes") from None
        out.append(FORMAT.format(lat) + "," + FORMAT.format(lon))
    return out


def kept(root, city: str) -> list[str]:
    """keep_points of this city in config/downstairs.yaml: one list for every poster."""
    cfg = yaml.safe_load((root / "config/downstairs.yaml").read_text(encoding="utf-8"))
    return clean((cfg["cities"].get(city) or {}).get("keep_points"))


def is_default(d: pd.DataFrame, minimum: int, keep=()) -> pd.Series:
    key = point_key(d)
    return (key.map(key.value_counts()) >= minimum) & ~key.isin(set(keep))


def missing(d: pd.DataFrame, keep) -> list[str]:
    return sorted(set(keep) - set(point_key(d)))
