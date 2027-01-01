"""The malls of config/malls.yaml: where they are and how many stores their own directory lists."""
import numpy as np
import pandas as pd
import yaml

from inplot.language import tr

from .config import metres, resolve

NEAR_M, AT_LEAST = 400, 3


def key(s):
    return s.fillna("").str.casefold().str.strip()


def position(name: str, x: dict, places: pd.DataFrame) -> tuple[float, float, str] | None:
    """lat, lon and where they come from; None and a message when it cannot be known."""
    if "lat" in x:
        return x["lat"], x["lon"], x["source"]
    pin = places[(key(places.name) == x["place"].casefold()) & places.label_path.fillna("").str.contains("shopping_mall", regex=False)]
    if len(pin) != 1:
        print(f"WARNING: {name} is not drawn: {len(pin)} malls are called {x['place']!r} in the places. Write its lat, lon and source in malls.yaml")
        return None
    lat, lon = pin.lat.iloc[0], pin.lon.iloc[0]
    wanted = [s.casefold() for s in x.get("middle_of", [])]
    far = np.hypot((places.lat - lat) * 110574, (places.lon - lon) * 111320 * np.cos(np.radians(lat)))
    s = places[key(places.name).isin(wanted) & (far <= NEAR_M)]
    if len(s) >= AT_LEAST:
        return s.lat.median(), s.lon.median(), f"middle of {len(s)} of its stores in the places"
    if wanted:
        print(f"note: only {len(s)} stores of {name} found near its pin, so the pin is used")
    return lat, lon, f"places, id {pin.id.iloc[0]}"


def credit(shops: pd.DataFrame) -> str:
    """The line of the sources; empty when no mall has a directory."""
    when = ", ".join(sorted(set(shops.loc[shops.stores.notna(), "read_on"].astype(str))))
    return " " + tr("Malls: their own directories, {when}.").format(when=when) if when else ""


def load(cfg: dict, places: pd.DataFrame, file="config/malls.yaml"):
    """The malls inside the study area, in metres; empty when there is no file or no mall."""
    path = resolve(file)
    all_ = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get(cfg["city"]) or {} if path.exists() else {}
    w, s, e, n = cfg["area"]["bbox"]
    rows = []
    for name, x in all_.items():
        if x.get("stores") and not (x.get("directory") and x.get("read_on")):
            raise SystemExit(f"malls.yaml: {name} has a number of stores without directory and read_on")
        if at := position(name, x, places):
            if not (w < at[1] < e and s < at[0] < n):
                print(f"note: {name} is outside the study area, so it is not drawn")
                continue
            rows.append({"label": name, "lat": at[0], "lon": at[1], "source": at[2], "stores": x.get("stores"), "has": "|".join(x.get("has") or []),
                         "directory": x.get("directory", ""), "read_on": str(x.get("read_on", ""))})
    return metres(cfg, pd.DataFrame(rows, columns=["label", "lat", "lon", "source", "stores", "has", "directory", "read_on"]))


def together(marks, shops):
    """Landmarks and malls in one table; a mall that is also written as a landmark is drawn once."""
    return pd.concat([marks[~marks.label.isin(shops.label)].assign(mall=False, stores=np.nan, read_on=""), shops.assign(mall=True)], ignore_index=True)
