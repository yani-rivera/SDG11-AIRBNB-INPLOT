"""Poster texts in another language. English is in the code and configs; the others are files in config/languages/."""

import json

WORDS = {"city": "Whole city", "few": "fewer than {n} apartments", "mini": "{n:,} apartments, {v:.0f} in 100",
         "why": "{num}  {place}: {promise}, {v:.0f} in 100", "not_in_table": "Coloured by a promise that is not in the table:",
         "no_title": "{n} apartments without a title are not counted.",
         "off_map_one": "{n} has no neighborhood on the map and counts only for the city.", "no_title_one": "{n} apartment without a title is not counted.",
         "few_color": "no promise with {n} apartments or more", "tie": "Tied, so the map shows only one of them: {places}.",
         "off_map": "{n} have no neighborhood on the map and count only for the city.", "skipped": "Not used: {months}.",
         "neighborhoods": "Neighborhoods", "locator": "Locator", "stronger": "Stronger colour in the table and small maps = more common.",
         "cite": "How to cite", "map": "Map"}


_now: dict = {}                                      # the language file in use; empty = English
_lost: set = set()


def tr(text: str, mine: bool = False) -> str:
    """The text in the language in use. The English text is the key. mine: a text from the user's own config (a source, a
    reason), which may have no translation."""
    if not _now:
        return text
    out = _now.get("texts", {}).get(text) or _now.get("own_texts", {}).get(text)
    if out is None and not mine and text not in _lost:
        _lost.add(text)
        print(f"WARNING: no translation, left in English: {text!r}")
    return out or text


def pick(labels: dict, key: str, n: int) -> str:
    """The text for this number: labels has the singular under the same name with _one."""
    return labels.get(f"{key}_one", labels[key]) if n == 1 else labels[key]


def load(root, lang: str) -> dict:
    """Reads the language file and makes it the one that tr() uses."""
    global _now
    if lang == "en":
        _now = {}
        return _now
    p = root / "config" / "languages" / f"{lang}.json"
    if not p.exists():
        raise SystemExit(f"missing {p.relative_to(root)}")
    _now = json.loads(p.read_text(encoding="utf-8-sig"))
    return _now


def words(t: dict) -> dict:
    return {**WORDS, **t.get("words", {})}


def period(months, t: dict, english: str) -> str:
    if not t.get("months"):
        return english
    n, (a, b) = t["months"], (months[0], months[-1])
    if a == b:
        return t["period_one"].format(m=n[int(a[5:]) - 1], y=a[:4])
    key = "period" if a[:4] == b[:4] else "period_years"
    return t[key].format(m1=n[int(a[5:]) - 1], y1=a[:4], m2=n[int(b[5:]) - 1], y=b[:4])


def promise_names(names, t: dict) -> dict:
    """Catalog name -> name on the poster. The catalog itself never changes."""
    tr = t.get("promises", {})
    lost = [n for n in names if t and n not in tr]
    if lost:
        print(f"WARNING: promises without a translation, left in English: {lost}")
    return {n: tr.get(n, n) for n in names}


def airbnb_credit(months, t: dict, english: str) -> str:
    """The first line of the sources: where the listings and their prices come from."""
    return f"{tr('Data')}: {tr('Airbnb, search pages gathered by hand')}, {period(months, t, english)}."
