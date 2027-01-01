"""Turn a palette into the two chart colours of an Airbnb chart config (style.line, style.fill)."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

import numpy as np
from colorspacious import cspace_convert, deltaE
from matplotlib.colors import to_hex, to_rgb

from .accessibility import CVD_LABELS, CVD_TYPES, simulate


def contrast(a: str, b: str) -> float:
    """WCAG contrast ratio, 1 to 21."""
    def lum(c):
        v = np.array(to_rgb(c))
        v = np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)
        return float(v @ [0.2126, 0.7152, 0.0722])
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def _chroma(c: str) -> float:
    return float(np.hypot(*cspace_convert(to_rgb(c), "sRGB1", "CAM02-UCS")[1:]))


def chart_colors(colors: list[str], style: dict, rules: dict, pick: int | None = None) -> dict:
    """line = a palette colour that reads on the chart background (the most colourful one that does,
    or colour number `pick`); fill = the same colour, softened toward the background."""
    bg = style["surface"]
    if pick is not None:
        if not 1 <= pick <= len(colors):
            raise ValueError(f"--pick must be 1 to {len(colors)}")
        line = colors[pick - 1]
    else:
        lo, hi = rules["line_contrast"]
        ok = [c for c in colors if lo <= contrast(c, bg) <= hi]
        line = max(ok, key=_chroma) if ok else max(colors, key=lambda c: contrast(c, bg))
    s = float(rules["fill_strength"])
    fill = to_hex(np.array(to_rgb(bg)) * (1 - s) + np.array(to_rgb(line)) * s)
    return {"line": line, "fill": fill}


def check_chart(chosen: dict, style: dict, rules: dict) -> list[str]:
    """Can the boxes, their edges and the median line be read? Also for colour-blind readers."""
    out, ink = [], style.get("text_primary", "#000000")
    lo = rules["line_contrast"][0]
    if contrast(chosen["line"], style["surface"]) < lo:
        out.append(f"box edges are faint on the background (contrast {contrast(chosen['line'], style['surface']):.1f}, "
                   f"needs {lo})")
    if contrast(ink, chosen["fill"]) < 4.5:
        out.append("the median line is hard to see inside the box")
    need = rules["min_edge_fill_distance"]
    pair = np.array([to_rgb(chosen["line"]), to_rgb(chosen["fill"])])
    views = {"normal vision": pair, **{CVD_LABELS[t]: simulate(pair, t) for t in CVD_TYPES}}
    bad = [k for k, v in views.items() if deltaE(v[0], v[1], input_space="sRGB1") < need]
    if bad:
        out.append(f"box edge and fill look alike for: {', '.join(bad)}")
    return out


def write_style(path: Path, new: dict, palette_info: dict | None) -> dict:
    """Change only style.line, style.fill and style.palette in a chart config. Returns the old values."""
    path = Path(path)
    cfg = json.loads(path.read_text(encoding="utf-8-sig"))
    style = cfg.get("style")
    if not isinstance(style, dict) or not {"line", "fill"} <= set(style):
        raise ValueError(f"{path} has no style.line and style.fill; nothing changed")
    old = {k: style[k] for k in new}
    style.update(new)
    style.pop("palette", None)
    if palette_info:
        style["palette"] = palette_info        # travels with the config, whose hash is in the provenance
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n")
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
    return old
