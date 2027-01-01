"""The settings of config/poster_roses.yaml, and its texts and category names in each language."""
from pathlib import Path

import yaml

from inplot import language as T
from inplot.downstairs.config import ROOT, resolve

OTHER = "other"


def load(path, mode: str = "building") -> dict:
    cfg = yaml.safe_load(resolve(path).read_text(encoding="utf-8"))
    if OTHER not in cfg["groups"]:
        raise SystemExit(f"{Path(path).name}: groups needs a line for {OTHER!r}")
    return {**cfg, "mode": mode, **cfg[mode]}


class Words:
    """Texts and names in one language. A category without a translation stays in English and is remembered in `lost`."""

    def __init__(self, cfg: dict, lang: str):
        self.lang, self.cfg, self.lost = lang, cfg, set()
        common, self.own = T.load(ROOT, lang), {}
        if lang != "en":
            file = cfg["languages"].get(lang)
            if not file:
                raise SystemExit(f"poster_roses.yaml has no texts for {lang!r}. Add its file under languages")
            self.own = yaml.safe_load(resolve(file).read_text(encoding="utf-8"))
            common.setdefault("texts", {}).update(self.own["texts"])       # in memory only: es.json does not change
        self.sources = common.get("downstairs", {}).get("sources")

    def _mine(self, key: str) -> str:
        return self.own.get(self.cfg["mode"], {}).get(key) or self.cfg[key]

    def title(self, building: str) -> str:
        return self._mine("title").format(building=building)

    def subtitle(self, rose: dict) -> str:
        return self._mine("subtitle" if rose.get("known", True) else "subtitle_unknown").format(n=rose["tree"]["n"], m=self.cfg.get("reach_m"), inside=int(rose["places"].in_it.sum()), near=int((~rose["places"].in_it).sum()))

    def web_title(self) -> str:
        return self._mine("web_title")

    def group(self, key: str) -> str:
        return self.own.get("groups", {}).get(key) or self.cfg["groups"][key]["name"]

    def category(self, key: str) -> str:
        if key in self.cfg["groups"]:
            return self.group(key)
        plain = key.replace("_", " ").strip()
        plain = plain[:1].upper() + plain[1:]
        if self.lang == "en":
            return plain
        if key not in self.own["categories"]:
            self.lost.add(key)
        return self.own["categories"].get(key, plain)
