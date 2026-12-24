"""Reduce the Tamil part of English Wiktionary to data/wiktionary/wiktionary.jsonl.

Input: data/raw/wiktionary/tamil.jsonl, downloaded with
  curl -o data/raw/wiktionary/tamil.jsonl https://kaikki.org/dictionary/Tamil/kaikki.org-dictionary-Tamil.jsonl

Inflected forms and the names of letters are left out. ``"origin"`` holds only what the editors marked with a template for
borrowing, inheritance or derivation, in their order; cognates and prose are not turned into origins.

- ``"doubtful"``: the text hedges ("perhaps", "possibly", "uncertain"...). "Probably" is not a hedge
  here, as for the Lexicon.
- ``"built"``: the word is a compound or has an affix, so an origin may be that of one part only.
- ``"etymology"`` is the text without the list of cognates.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "wiktionary" / "tamil.jsonl"
OUT = ROOT / "data" / "wiktionary" / "wiktionary.jsonl"

HOW = {"inh": "inherited", "inherited": "inherited", "der": "derived", "derived": "derived"} | dict.fromkeys(
    ("bor", "borrowed", "lbor", "slbor", "obor", "ubor"), "borrowed")
BUILT = {"af", "affix", "com", "compound", "suffix", "suf", "prefix", "pre", "con", "surf", "sa-af", "blend"}
HEDGE = re.compile(r"\b(?:perhaps|possibl[ey]|maybe|uncertain|unclear|unknown|disputed|either|might|may be|speculat\w*)\b", re.I)
NAMES = {
    "sa": "Sanskrit", "sa-cls": "Sanskrit", "pra": "Prakrit", "pra-mah": "Maharastri Prakrit", "pra-sau": "Sauraseni Prakrit",
    "pra-ard": "Ardhamagadhi Prakrit", "pi": "Pali", "inc-ash": "Ashokan Prakrit", "inc-hnd": "Hindustani", "hi": "Hindi",
    "ur": "Urdu", "mr": "Marathi", "gu": "Gujarati", "si": "Sinhalese", "pa": "Punjabi", "or": "Odia", "kok": "Konkani",
    "inc": "Indo-Aryan", "inc-pro": "Proto-Indo-Aryan", "inc-ohi": "Old Hindi", "ine-pro": "Proto-Indo-European",
    "iir-pro": "Proto-Indo-Iranian", "ira-pro": "Proto-Iranian",
    "en": "English", "pt": "Portuguese", "pt-BR": "Portuguese", "nl": "Dutch", "fr": "French", "es": "Spanish", "de": "German",
    "it": "Italian", "la": "Latin", "la-lat": "Latin", "la-vul": "Latin", "grc": "Ancient Greek", "ar": "Arabic", "fa": "Persian",
    "fa-cls": "Persian", "pal": "Middle Persian", "peo": "Old Persian", "ota": "Ottoman Turkish", "chg": "Chagatai", "he": "Hebrew",
    "hbo": "Biblical Hebrew", "syc": "Syriac", "ms": "Malay", "ja": "Japanese", "ko": "Korean", "cmn": "Mandarin", "ltc": "Middle Chinese",
    "nan-hbl": "Hokkien", "my": "Burmese", "th": "Thai", "mul-tax": "scientific Latin",
    "fro": "Old French", "roa-opt": "Old Galician-Portuguese", "lre": "Laurentian", "kha": "Khasi", "lo": "Lao", "mn": "Mongolian",
    "otk": "Old Turkic", "trk-pro": "Proto-Turkic", "sog": "Sogdian", "nah": "Nahuatl", "nci": "Classical Nahuatl", "iu": "Inuktitut",
    "tpw": "Old Tupi", "arn": "Mapudungun", "kky": "Guugu Yimidhirr", "aav-pro": "Proto-Austroasiatic", "poz": "Malayo-Polynesian",
    "poz-mly-pro": "Proto-Malayic", "ngf-pro": "Proto-Trans-New Guinea",
    "poz-pro": "Proto-Malayo-Polynesian", "map": "Austronesian",
    "te": "Telugu", "kn": "Kannada", "ml": "Malayalam", "tcy": "Tulu", "dra-okn": "Old Kannada", "dra-ote": "Old Telugu",
    "oty": "Old Tamil", "ta-mid": "Middle Tamil", "ta": "Tamil", "dra": "Dravidian", "dra-pro": "Proto-Dravidian",
    "dra-sou-pro": "Proto-South Dravidian", "dra-sdo-pro": "Proto-South Dravidian I",
}


def origins(templates: list[dict]) -> tuple[list[dict], bool, set[str]]:
    out, built, unnamed = [], False, set()
    for t in templates:
        name, args = t["name"].rstrip("+"), t.get("args", {})
        if name in ("ety", "etymon"):  # {"2": ":bor", "3": "sa:आकाश<id:sky>"}
            kind = next((v[1:] for v in args.values() if re.fullmatch(r":\w+", v)), "")
            code, _, form = re.sub(r"<.*", "", args.get("3", "")).partition(":")
            if kind in BUILT:
                built = True
            if kind not in HOW or not form:
                continue
            how = HOW[kind]
        elif name in HOW:
            how, code, form = HOW[name], args.get("2", ""), args.get("4") or args.get("3", "")
        else:
            built = built or name in BUILT
            continue
        code = re.sub(r"[^\w-]", "", code)
        if code not in NAMES:
            unnamed.add(code)
        item = {"how": how, "language": NAMES.get(code, code)} | ({"form": form} if form.strip("-") else {})
        if item not in out:
            out.append(item)
    return out, built, unnamed


def text(etymology: str) -> str:
    lines = etymology.split("\n")
    if lines[0] == "Etymology tree":  # the tree ends with the word itself
        last = max((i for i, x in enumerate(lines) if re.match(r"Tamil \S+(?: \([^)]*\))?$", x)), default=0)
        lines = lines[last + 1 :]
    whole = re.split(r"\s*\b(?:Cognates?\b|Doublet of|Compare )", " ".join(lines), maxsplit=1)[0]
    return whole.strip()[:300]


def main() -> None:
    count: Counter[str] = Counter()
    unnamed: set[str] = set()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with RAW.open(encoding="utf-8") as f, OUT.open("w", encoding="utf-8") as out:
        for line in f:
            e = json.loads(line)
            senses = [s for s in e["senses"] if s.get("glosses") and "script letter" not in s["glosses"][-1] and not {"form-of", "alt-of"} & set(s.get("tags", ()))]
            if e["pos"] in ("character", "letter", "symbol") or not senses or not re.fullmatch("[\u0b82-\u0bd7-]+", e["word"]):
                count["left out"] += 1
                continue
            etymology = e.get("etymology_text", "")
            origin, built, new = origins(e.get("etymology_templates", []))
            unnamed |= new
            glosses = list(dict.fromkeys(s["glosses"][-1] for s in senses))
            r = {"word": e["word"], "pos": e["pos"], "gloss": glosses[0]}
            if glosses[1:]:
                r["more"] = "; ".join(glosses[1:])
            if origin:
                r["origin"] = origin
            if built:
                r["built"] = True
            if HEDGE.search(text(etymology)):
                r["doubtful"] = True
            if text(etymology):
                r["etymology"] = text(etymology)
            r["url"] = f"https://en.wiktionary.org/wiki/{quote(e['word'])}#Tamil"
            out.write(json.dumps(r, ensure_ascii=False) + "\n")
            count["written"] += 1
            count["with origin"] += bool(origin)
    print(dict(count), "languages without a name:", sorted(unnamed))


if __name__ == "__main__":
    main()
