"""Parse cached Madras Tamil Lexicon pages (scripts/fetch_dsal.py mtl) into data/mtl/mtl.jsonl.

Follows the Lexicon's front matter (pp. lvii-lxiii):

- "<" gives a certain origin, "prob." a probable one, "perh." a doubtful one;
  "cf." is a mere correspondence. Nothing means no conjecture was possible.
- An origin in Tamil script is Tamil. In italics it is foreign and follows its
  language label, except Sanskrit, which has none. "< E." is English.
- "id." repeats the last origin given. Where entries without an origin stand in
  between, the member is marked ``"id_gap"``. Reduplications and "cf." are passed
  over, as the editors do. ``"id_suspect"``: the first letters do not match.
- "+" joins compound members; members after the first are often left out.
- The origin is the immediate source, not the ultimate one.
- Dravidian cognates stand in square brackets.
- What follows "1." holds for the first sense only; ``"sense_1_only"`` names it.
"""

from __future__ import annotations

import html
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "mtl"
OUT = ROOT / "data" / "mtl" / "mtl.jsonl"
URL = "https://dsal.uchicago.edu/cgi-bin/app/tamil-lex_query.py?page={}"

LANGUAGES = {
    "Arab.": "Arabic", "Bur.": "Burmese", "Chin.": "Chinese", "Cm.": "Coorgee", "Dut.": "Dutch",
    "E.": "English", "Fr.": "French", "G.": "Gondi", "Ger.": "German", "Gr.": "Greek",
    "Guj.": "Gujarati", "Heb.": "Hebrew", "Hind.": "Hindustani", "Hindi": "Hindi", "Hindi.": "Hindi",
    "It.": "Italian", "Javan.": "Javanese", "K.": "Kannada", "Konkan.": "Konkani", "Kur.": "Kurukh",
    "Lat.": "Latin", "M.": "Malayalam", "Malay.": "Malay", "Malay": "Malay", "Mhr.": "Marathi",
    "O. K.": "Old Kannada", "Persn.": "Persian", "Pkt.": "Prakrit", "Pāli": "Pali", "Pāli.": "Pali",
    "Port.": "Portuguese", "Sinh.": "Sinhala", "Skt.": "Sanskrit", "Span.": "Spanish", "Syr.": "Syriac",
    "T.": "Telugu", "Tib.": "Tibetan", "Tu.": "Tulu", "Turk.": "Turkish", "U.": "Urdu",
}
DRAVIDIAN = {"Tamil", "Coorgee", "Gondi", "Kannada", "Kurukh", "Malayalam", "Old Kannada", "Telugu", "Tulu"}

LABEL = "|".join(re.escape(k) for k in sorted(LANGUAGES, key=len, reverse=True))
MARKS = {"<": "certain", "prob.": "probable", "perh.": "doubtful", "cf.": "compare"}
DERIVED = r"fem\. of|caus\. of|[Rr]edupl\. of|(?:Dial\. )?[Vv]ar\. of|[Cc]orr\. of|[Cc]ontrac\. of|neg\. of"
TAG_SAFE_LT = r"<(?!/?(?:tam|i|t|pos|smallcap|sup|super|sub|b)>)"
RELATION = re.compile(rf"\s*(?:({TAG_SAFE_LT}|prob\.|perh\.|cf\.)\s*(?:{TAG_SAFE_LT}\s*)?({DERIVED})?\s*|({DERIVED})\s*)")
MEMBER = re.compile(
    rf"\s*(?:(?P<label>{LABEL})\s*-?\s*)?(?:<tam>(?P<tam>(?:[^<]|<\?>)*)</tam>|<i>(?P<it>[^<]*)</i>)"
    rf"|\s*(?P<id>id\.)|\s*(?P<bare>{LABEL})(?=[\s.]|$)"
)
BRACKET = re.compile(r"\s*\[((?:[^\[\]])*)\]\.?")
COGNATE = re.compile(rf"(?P<labels>(?:(?:{LABEL})\s*)+)<i>(?P<form>[^<]*)</i>")
AFTER_MEMBER = re.compile(r"\s*(?:neg\.|<i>neg</i>\.|suff\.|part\.|pref\.|pl\.)")
POS = re.compile(
    r"<i>(?:<pos>)?((?:\d+ ?)?(?:n|v|adv|adj|int|pron|part|conj)\b[^<]*|(?<=<pos>)[^<]*)(?:</pos>)?</i>\.?\s*"
)


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"</?[a-z]+>|<\?>", "", text))).strip(" .,;")


def parse_origin(text: str) -> tuple[dict, str]:
    """Read the etymology that opens ``text``; return it with what follows."""
    out: dict = {}
    sense_1: list[str] | None = None

    def put(key: str) -> None:
        if sense_1 is not None and key not in sense_1:
            sense_1.append(key)

    while True:
        if m := BRACKET.match(text):
            found = [{"language": LANGUAGES[label], "form": clean(c["form"])}
                     for c in COGNATE.finditer(m[1]) for label in re.findall(LABEL, c["labels"])]
            if not found:
                return out, text  # a literal meaning in Tamil, not cognates
            out.setdefault("cognates", []).extend(found)
            put("cognates")
            text = text[m.end() :]
            continue
        if sense_1 is None and re.match(
            rf"\s*1\.\s*(?:{TAG_SAFE_LT}|prob\.|perh\.|cf\.|\[(?:{LABEL}))", text
        ):
            sense_1 = out["sense_1_only"] = []
            text = re.sub(r"^\s*1\.\s*", "", text)
            continue
        m = RELATION.match(text)
        # A few compounds lack the "<": "<tam>அம்மை¹</tam> +."
        unmarked = not m and "origin" not in out and re.match(r"\s*(?:<tam>[^<]*</tam>|id\.)\s*\+", text)
        if not m and not unmarked:
            return out, text
        rest, members = text[m.end() if m else 0 :], []
        while n := MEMBER.match(rest):
            if n["id"]:
                members.append({"id": True})
            elif n["tam"] is not None:
                members.append({"language": "Tamil", "form": clean(n["tam"])})
            elif n["it"] is not None:
                members.append({"language": LANGUAGES[n["label"]] if n["label"] else "Sanskrit",
                                "form": clean(n["it"])})
            else:
                members.append({"language": LANGUAGES[n["bare"]]})
            rest = rest[n.end() :]
            if a := AFTER_MEMBER.match(rest):
                rest = rest[a.end() :]
            plus = re.match(r"\s*\.?\s*\+", rest)
            if not plus:
                break
            if "origin" not in out:
                out["compound"] = True
            rest = rest[plus.end() :]
        if not members:
            return out, text
        certainty = MARKS[m[1]] if m and m[1] else "certain"
        if "origin" in out:  # "< X. cf. Y": a second suggestion
            out.setdefault("also", []).append({"certainty": certainty, "origin": members})
            put("also")
        else:
            out["certainty"] = certainty
            if m and (relation := m[2] or m[3]):
                out["relation"] = relation.lower()
            out["origin"] = members
            put("origin")
        text = re.sub(r"^\s*\.\s*", " ", rest)


def first_gloss(text: str) -> str:
    """English of the first sense, without the Tamil gloss and quotations."""
    text = re.split(r"\s2\.\s|<tam>|\s—\s", re.sub(r"^\s*(?:\([^)]*\)\s*)?1\.\s", "", text), maxsplit=1)[0]
    return clean(text)


def parse_entry(markup: str) -> dict | None:
    markup = re.sub(r"\s+", " ", re.sub(r"</?span[^>]*>", "", markup)).replace("&lt;", "<")
    m = re.match(r"<hw>\s*<tam>(.*?)</tam>\s*(?:<t>(.*?)</t>)?\s*</hw>(.*)", markup)
    if not m:
        return None
    rec: dict = {"headword": clean(m[1]), "translit": clean(m[2] or "")}
    body = re.sub(r"^[\s.,]+", "", m[3])
    # The etymology comes before the part of speech when it covers several of them.
    before, body = parse_origin(body)
    if p := POS.match(re.sub(r"^[\s.,]+", "", body)):
        rec["pos"] = clean(p[1])
        body = re.sub(r"^[\s.,]+", "", body)[p.end() :]
    after, body = parse_origin(body)
    rec |= {**after, **before}
    if see := re.match(r"\s*(?:\d\.\s*)?See <tam>(.*?)</tam>", body):
        rec["see"] = clean(see[1])
    elif gloss := first_gloss(body):
        rec["gloss"] = gloss
    return rec


SHORT = str.maketrans("ஆஈஊஏஓ", "அஇஉஎஒ")


def initial(word: str) -> str:
    """First letter, vowel length ignored."""
    letters = re.sub(r"[^அ-ஹ]", "", word)
    return letters[:1].translate(SHORT)


def resolve_ids(records: list[dict]) -> int:
    """Replace "id." by the last origin given. Returns how many could not be."""
    lost, previous, gap = 0, None, False
    for r in records:
        if "origin" not in r:
            gap = True
            continue
        for members in [r["origin"], *(a["origin"] for a in r.get("also", []))]:
            for i, m in enumerate(members):
                if m.get("id") and previous:
                    members[i] = {**previous, "via_id": True, **({"id_gap": True} if gap else {})}
                    if i == 0 and previous["language"] == "Tamil" and "form" in previous and (
                        initial(previous["form"]) != initial(r["headword"])
                    ):
                        members[i]["id_suspect"] = True
                elif m.get("id"):
                    lost += 1
        head = r["origin"][0]
        if r["certainty"] == "compare" or "redupl" in r.get("relation", ""):
            gap = True
            continue
        if not head.get("id"):
            previous = {k: v for k, v in head.items() if k in ("language", "form")}
            gap = gap and head.get("via_id", False)
    return lost


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    records, bad = [], []
    for page in sorted(RAW.glob("*.html")):
        n = int(page.stem)
        for markup in re.findall(r"<div>\s*(<hw>.*?)\s*</div>", page.read_text(encoding="utf-8"), re.S):
            rec = parse_entry(markup)
            if rec is None:
                bad.append((n, markup[:100]))
            else:
                records.append({**rec, "url": URL.format(n)})
    lost = resolve_ids(records)
    OUT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")
    langs = Counter(r["origin"][0].get("language", "unresolved id.") for r in records if "origin" in r)
    print(f"{len(records)} entries -> {OUT.relative_to(ROOT)}; unreadable: {len(bad)}", *bad[:10], sep="\n  ")
    print(f"unresolved id.: {lost}")
    print("suspect id.:", sum(m.get("id_suspect", False) for r in records for m in r.get("origin", [])))
    print("no origin given:", sum("origin" not in r for r in records))
    print("first origin by language:", dict(langs.most_common()))


if __name__ == "__main__":
    main()
