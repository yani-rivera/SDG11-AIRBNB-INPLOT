"""Names without accents and capitals, only to compare them. Ñ stays Ñ."""

import re
import unicodedata


def simple(name: str) -> str:
    """Lower case, no accents; ñ stays ñ."""
    s = unicodedata.normalize("NFC", str(name)).lower().replace("ñ", "\0")
    s = "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c)).replace("\0", "ñ")
    return " ".join(re.findall(r"\w+", s))
