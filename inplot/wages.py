"""Affordability: what one night costs in days of work at the minimum wage."""

import json
from pathlib import Path

from inplot.language import tr


def load_wages(path: Path, year: str) -> dict | None:
    if not path.exists():
        print(f"WARNING: no wage file at {path}; the poster is made without wages")
        return None
    cfg = json.loads(path.read_text(encoding="utf-8-sig"))
    if not cfg.get("enabled", True):
        return None
    y = cfg["years"].get(str(year))
    if not y:
        print(f"WARNING: no wage for {year} in {path.name}; the poster is made without wages")
        return None
    for k in ("wage_source", "fx_source"):
        if not y.get(k):
            raise SystemExit(f"{path.name}: {year} needs {k}")
        if "TO CHECK" in y[k]:
            print(f"WARNING: {path.name}, {year}: {k} still says TO CHECK")
    usd_per_day = y["monthly_wage"] / cfg["days_per_month"] / y["hnl_per_usd"]
    return {**y, "days_per_month": cfg["days_per_month"], "usd_per_day": usd_per_day, "labels": cfg["labels"]}


def days(usd, w: dict):
    return usd / w["usd_per_day"]


def headline(medians: dict[str, float], w: dict) -> str:
    """medians: {type name as printed: city median in USD}."""
    lab = w["labels"]
    parts = tr(" and ").join(lab["part"].format(days=days(float(f"{v:.0f}"), w), type=t[:1].lower() + t[1:], usd=v) for t, v in medians.items())
    return lab["line"].format(parts=parts, wage_name=w["wage_name"], monthly=w["monthly_wage"])


def source_text(w: dict) -> str:
    clean = [s.split(" (TO CHECK")[0] for s in (w["wage_source"], w["fx_source"])]
    return tr("Wage: {wage}; a day is the monthly wage / {days}. L{fx} per USD: {source}.").format(
        wage=tr(clean[0], mine=True), days=w["days_per_month"], fx=w["hnl_per_usd"], source=tr(clean[1], mine=True))


def add_axis(ax, w: dict, st: dict):
    """Second scale on top of a price graph, in days of work."""
    k = w["usd_per_day"]
    top = ax.secondary_xaxis("top", functions=(lambda x: x / k, lambda d: d * k))
    top.set_xlabel(w["labels"]["axis"].format(wage_name=w["wage_name"]), fontsize=st["font_size"] * 0.85,
                   color=st["text_secondary"], labelpad=5)
    top.tick_params(length=0, labelsize=st["font_size"] * 0.88, colors=st["text_secondary"])
    top.spines[:].set_visible(False)
