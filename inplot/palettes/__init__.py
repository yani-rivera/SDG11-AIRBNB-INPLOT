"""Palettes module shared with SDG11-INPLOT / SDG11-TANAKA-STYLE: scientific colour maps,
custom palettes saved by name, accessibility checks. chart_style.py fits a palette to the Airbnb charts."""
__version__ = "1.0.0"   # core copied from SDG11-TANAKA-STYLE, commit 827ba9e

from .model import Palette  # noqa: E402,F401
from .registry import get_palette, parse_spec, catalog_rows  # noqa: E402,F401
