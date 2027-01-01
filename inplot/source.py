"""The tables that SDG11-TGU-AIRBNB writes with scripts/export_inplot.py. The posters read the listings only from here."""

import hashlib
import json
from pathlib import Path

import pandas as pd

FORMAT = 1                                           # the version of the exported tables that this project understands


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def slug(s: str) -> str:
    """A name for files and layers; accents and Ñ stay."""
    return "_".join("".join(c if c.isalnum() else " " for c in str(s).lower()).split())


def poster_config(root: Path, file: str, city: str | None = None) -> dict:
    """The common settings; those of the city, under cities, take the place of the ones with the same name."""
    if not (root / file).exists():
        raise SystemExit(f"{file} is not here yet. Run this once: python scripts/setup_from_airbnb.py")
    cfg = json.loads((root / file).read_text(encoding="utf-8-sig"))
    home = cfg.get("city", "TGU")
    code = city or home
    if code == home:
        return {**cfg, "city": home}
    own = cfg.get("cities", {}).get(code)
    if not own or "gis" not in own:
        raise SystemExit(f'{file} has no map for {code}. Add it: "cities": {{"{code}": {{"gis": {{"folder": ..., "file": ..., "join_column": ..., "source": ...}}}}}}')
    return {**cfg, **{k: {**cfg[k], **v} if isinstance(v, dict) and isinstance(cfg.get(k), dict) and k != "gis" else v for k, v in own.items()}, "city": code}


class Source:
    """prices: one row per listing and month (id, month, type, price, uid). labels: SDG11UID -> neighborhood."""

    def __init__(self, root: Path, pcfg: dict):
        self.root, self.city = root, pcfg["city"]
        self.folder = root / pcfg.get("input", "data/input/{city}").format(city=self.city)
        path = self.folder / "manifest.json"
        if not path.exists():
            raise SystemExit(f"no exported tables in {self.folder}\nIn the Airbnb project, run: python scripts/export_inplot.py --city {self.city}")
        self.manifest = m = json.loads(path.read_text(encoding="utf-8"))
        if m["format"] != FORMAT:
            raise SystemExit(f"these tables have format {m['format']} and this project reads {FORMAT}: update both projects and export again")
        if m["city"] != self.city:
            raise SystemExit(f"{path} is about {m['city']}, not {self.city}")
        for name, sha in m["files"].items():
            if not (self.folder / name).exists() or sha256(self.folder / name) != sha:
                raise SystemExit(f"{name} is missing or was changed after the export: export again")
        self.id, self.uid_name, self.all_label, self.excluded = m["id_column"], m["uid_column"], m["all_label"], m["exclusions"]
        self.prices = self._read("prices.csv", text=["month", "uid", "type"])
        n = self._read("neighborhoods.csv", text=["SDG11UID", "neighborhood"])
        self.labels = dict(zip(n["SDG11UID"], n["neighborhood"]))
        b = self._read("building_names.csv", text=["as_written", "building"])
        self.names = dict(zip(b["as_written"], b["building"]))
        self.points = self.folder / "building_points.csv"
        self.cards = [str((self.folder / "cards.csv").relative_to(root)) if self.folder.is_relative_to(root) else str(self.folder / "cards.csv")]
        self.columns = {"id": "listing_id", "month": "month", "bedrooms": "bedrooms", "rating": "rating", "reviews": "reviews"}

    def _read(self, name: str, text=()) -> pd.DataFrame:
        kinds = dict.fromkeys(text, str)
        if self.manifest["id_is_text"]:
            kinds[self.id] = str
        t = pd.read_csv(self.folder / name, dtype=kinds, encoding="utf-8-sig", float_precision="round_trip", keep_default_na=False, na_values=[""])
        for c in ("uid", "building"):
            if c in t.columns:
                t[c] = t[c].fillna("")
        return t

    def buildings(self, prices: pd.DataFrame):
        """The rows of these prices whose building is known, with uid = building; the SDG11UID of each one; the report of the export."""
        b = self._read("buildings.csv", text=["month", "building"])
        of = b.set_index([self.id, "month"])["building"]
        name = pd.Series(of.reindex(pd.MultiIndex.from_frame(prices[[self.id, "month"]])).to_numpy(), index=prices.index)
        known = prices.assign(uid=name)[name.notna()]
        if known.empty:
            raise SystemExit("no listing has a known building")
        uid = prices.assign(uid=prices["uid"].fillna("").astype(str).str.strip())
        uid = uid[uid["uid"] != ""].groupby(self.id)["uid"].last()
        home = known.assign(home=known[self.id].map(uid)).dropna(subset=["home"])
        return known, home.groupby("uid")["home"].agg(lambda s: s.mode().iloc[0]).to_dict(), self.manifest["buildings"]

    def promises(self) -> tuple[pd.DataFrame, dict]:
        """One row per title: id, month, has_title, and True for each promise of attractors.csv; and the kind of each promise."""
        k = self._read("promises.csv", text=["name", "kind"])
        t = self._read("titles.csv", text=["id", "month"])
        return t, dict(zip(k["name"], k["kind"]))
