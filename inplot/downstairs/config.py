"""The settings of config/downstairs.yaml, the buildings and the landmarks."""
from pathlib import Path

import geopandas as gpd
import pandas as pd
import yaml

from inplot.map_data import fix_code
from inplot.shared_points import clean

ROOT = Path(__file__).resolve().parents[2]


def resolve(path) -> Path:
    p = Path(path).expanduser()
    return p if p.is_absolute() else (ROOT / p).resolve()


def load(path="config/downstairs.yaml", city: str = "TGU") -> dict:
    file = resolve(path)
    cfg = yaml.safe_load(file.read_text(encoding="utf-8"))
    own = cfg.pop("cities", {}).get(city)
    if not own:
        raise SystemExit(f"{file.name} has no network, bbox and landmarks for {city}. Add them under cities")
    cfg["inputs"]["network"] = own["network"]
    cfg["area"] = {**cfg["area"], "bbox": own["bbox"]}
    cfg.update(landmarks=own.get("landmarks") or {}, short_names=own.get("short_names") or {}, keep_points=clean(own.get("keep_points")), city=city, _file=file)
    for name, item in cfg["inputs"].items():
        if not item.get("obtained_from"):
            raise SystemExit(f"config: {name}.obtained_from is empty. Write where it came from.")
        if not resolve(item["path"]).exists():
            raise SystemExit(f"{name} not found: {resolve(item['path'])}\nIt comes from: {item['obtained_from']}")
    unknown = {c for g in cfg["groups"].values() for c in g["columns"]} ^ set(cfg["columns"])
    if unknown:
        raise SystemExit(f"config: columns and groups don't match: {sorted(unknown)}")
    return cfg


def label_of(name: str, short_names: dict) -> str:
    """The name on the map, without "Torre ", unless only a letter would be left (Torre Ô)."""
    rest = name.removeprefix("Torre ")
    return short_names.get(name, rest if len(rest) > 2 else name)


def metres(cfg: dict, df: pd.DataFrame) -> gpd.GeoDataFrame:
    g = gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df.lon, df.lat), crs=4326)
    return g.to_crs(cfg["area"]["metric_crs"])


def buildings(cfg: dict, points: Path) -> tuple[gpd.GeoDataFrame, list[str]]:
    """The checked positions exported by the Airbnb project, the same ones that every poster uses; and why the others are left out."""
    t = pd.read_csv(points, dtype=str, encoding="utf-8-sig").fillna("").apply(lambda c: c.str.strip())
    for c in ("lat", "lon", "n_listings"):
        t[c] = pd.to_numeric(t[c], errors="coerce")
    w, s, e, north = cfg["area"]["bbox"]
    use, out = [], []
    for r in t[t.n_listings >= cfg["buildings"]["min_listings"]].itertuples():
        name = fix_code(r.building)
        if pd.isna(r.lat) or pd.isna(r.lon):
            out.append(f"{name}: no position yet")
        elif r.checked.lower() != "yes":
            out.append(f"{name}: its position is not checked")
        elif getattr(r, "kind", "").lower() in ("complex", "complejo") and not cfg["buildings"]["complexes"]:
            out.append(f"{name}: a complex of low buildings")
        elif not (w < r.lon < e and s < r.lat < north):
            out.append(f"{name}: outside the study area (bbox)")
        else:
            use.append({"building": name, "label": label_of(name, cfg["short_names"]), "lat": r.lat, "lon": r.lon, "n_listings": r.n_listings})
    if not use:
        raise SystemExit("no building can be used: " + "; ".join(out))
    return metres(cfg, pd.DataFrame(use)), out


def landmarks(cfg: dict, places: pd.DataFrame) -> gpd.GeoDataFrame:
    """Names to write on the map. lat and lon from the config or from focus_points.csv, or found in the places by their exact name."""
    rows = []
    w, s, e, n = cfg["area"]["bbox"]
    file = ROOT / "catalogs/focus_points.csv"
    points = pd.read_csv(file, dtype=str, encoding="utf-8-sig").fillna("").drop_duplicates("name").set_index("name") if file.exists() else pd.DataFrame()
    for label, x in cfg["landmarks"].items():
        r = points.loc[x["focus"]] if x.get("focus") in points.index else None
        ready = r is not None and r["lat"].strip() and r["lon"].strip() and r["checked"].strip().lower() == "yes"
        if "focus" in x and "lat" in x and not ready:
            print(f"note: {label} has no checked position in catalogs/focus_points.csv, so the one in {cfg['_file'].name} is used")
        if "lat" in x and not ready:
            rows.append({"label": label, "lat": x["lat"], "lon": x["lon"], "source": x["source"]})
            continue
        if "focus" in x:
            if not ready:
                print(f"WARNING: {label} is not drawn: {x['focus']!r} has no checked position in catalogs/focus_points.csv. "
                      "To choose it: python scripts/find_attractors.py")
                continue
            rows.append({"label": label, "lat": float(r["lat"]), "lon": float(r["lon"]), "source": r["source"]})
            continue
        f = places[(places.name.fillna("").str.casefold().str.strip() == x["place"].casefold()) & places.lon.between(w, e) & places.lat.between(s, n)
                   & places.label_path.fillna("").str.contains(x.get("kind", ""), regex=False)]
        if len(f) != 1:
            print(f"WARNING: {label} is not drawn: {len(f)} places are called {x['place']!r} here. Write its lat, lon and source in {cfg['_file'].name}")
            continue
        rows.append({"label": label, "lat": f.lat.iloc[0], "lon": f.lon.iloc[0], "source": f"{cfg['inputs']['places']['obtained_from']}, id {f.id.iloc[0]}"})
    return metres(cfg, pd.DataFrame(rows, columns=["label", "lat", "lon", "source"]))
