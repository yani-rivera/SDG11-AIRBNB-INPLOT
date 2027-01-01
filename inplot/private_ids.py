"""The Airbnb numbers that must never be published. The exported tables have codes in their place, so the numbers are read
from the registry of SDG11-TGU-AIRBNB, when it is on this computer. They are only searched for, never written."""
import json
from pathlib import Path

import pandas as pd


def listing_numbers(root: Path) -> tuple[set, bool]:
    """The numbers, and whether the exported tables have codes."""
    ids, coded = set(), False
    for m in (root / "data/input").glob("*/manifest.json"):
        about = json.loads(m.read_text(encoding="utf-8"))
        if about.get("id_is_code"):
            coded = True
            file, column = root.parent / f"{about['project']}/private/listing_codes_{about['city']}.csv", "listing_id"
        else:
            file, column = m.with_name("cards.csv"), "listing_id"
        if file.exists():
            ids |= set(pd.read_csv(file, usecols=[column], dtype=str, encoding="utf-8-sig")[column].dropna().str.strip())
    return ids, coded
