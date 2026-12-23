"""Tamil script -> ISO 15919, the transliteration DEDR uses for Tamil."""

from __future__ import annotations

import unicodedata

VOWELS = dict(zip("அஆஇஈஉஊஎஏஐஒஓஔ", ["a", "ā", "i", "ī", "u", "ū", "e", "ē", "ai", "o", "ō", "au"]))
SIGNS = dict(zip("\u0bbe\u0bbf\u0bc0\u0bc1\u0bc2\u0bc6\u0bc7\u0bc8\u0bca\u0bcb\u0bcc",
                 ["ā", "i", "ī", "u", "ū", "e", "ē", "ai", "o", "ō", "au"]))
CONSONANTS = dict(zip("கஙசஞடணதநபமயரலவழளறன",
                      ["k", "ṅ", "c", "ñ", "ṭ", "ṇ", "t", "n", "p", "m", "y", "r", "l", "v",
                       "ḻ", "ḷ", "ṟ", "ṉ"]))
PULLI = "\u0bcd"


def translit(text: str) -> str:
    """Transliterate Tamil script. Characters outside the table pass through unchanged."""
    text = unicodedata.normalize("NFC", text)
    out: list[str] = []
    for i, ch in enumerate(text):
        if ch in CONSONANTS:
            out.append(CONSONANTS[ch])
            nxt = text[i + 1] if i + 1 < len(text) else ""
            if nxt != PULLI and nxt not in SIGNS:
                out.append("a")  # inherent vowel
        elif ch in SIGNS:
            out.append(SIGNS[ch])
        elif ch != PULLI:
            out.append(VOWELS.get(ch, ch))
    return "".join(out)
