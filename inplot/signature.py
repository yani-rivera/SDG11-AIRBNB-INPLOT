"""What every poster carries: the city and country above the title, and the logo above the author's name."""

import json
from pathlib import Path

import matplotlib.pyplot as plt


def logo_path(root: Path, sig: dict) -> Path | None:
    """signature.logo of poster_map.json, or None with a warning when the file cannot be used."""
    if not sig.get("logo"):
        return None
    p = root / sig["logo"]
    if not p.exists():
        print(f"WARNING: logo not found: {p}")
        return None
    if p.suffix.lower() not in (".png", ".jpg", ".jpeg"):
        print(f"WARNING: the logo must be PNG or JPG, not {p.suffix}: {p}")
        return None
    return p


def draw_logo(fig, logo, margin: float, height: float = 0.8, bottom: float = 0.7) -> None:
    """Inches. The right edge of the logo lines up with the right edge of the name."""
    if logo is None:
        return
    W, H = fig.get_size_inches()
    ax = fig.add_axes([(W - margin - 2.5) / W, bottom / H, 2.5 / W, height / H])
    ax.imshow(plt.imread(logo))
    ax.set_anchor("E")
    ax.axis("off")


def _places(root: Path) -> dict:
    p = root / "config" / "places.json"
    if not p.exists():
        raise SystemExit("missing config/places.json: it says which city and country each poster is about")
    return json.loads(p.read_text(encoding="utf-8-sig"))


def _city(places: dict, code: str) -> dict:
    c = places["cities"].get(code)
    if not c or not c.get("city") or not c.get("country"):
        raise SystemExit(f"config/places.json has no city and country for {code!r}. It has: {', '.join(places['cities'])}")
    return c


def use_city(root: Path, code: str, *configs: dict) -> None:
    """On a poster of another city, its name takes the place of the one the texts were written for. Only titles and texts change."""
    places = _places(root)
    old, new = places["written_for"], _city(places, code)["city"]
    if old == new:
        return

    def swap(v):
        if isinstance(v, dict):
            return {k: swap(x) for k, x in v.items()}
        return [swap(x) for x in v] if isinstance(v, list) else v.replace(old, new) if isinstance(v, str) else v
    for c in configs:
        c["labels"].update(swap(c["labels"]))


def draw_place(fig, root: Path, code: str, st: dict, margin: float = 0.9, top: float = 0.27) -> None:
    """City and country above the title (inches from the top left), from config/places.json."""
    c = _city(_places(root), code)
    W, H = fig.get_size_inches()
    fig.text(margin / W, 1 - top / H, f"{c['city']}, {c['country']}".upper(), va="top", fontsize=st["font_size"] * 0.95, fontweight="bold", color=st["text_secondary"])
