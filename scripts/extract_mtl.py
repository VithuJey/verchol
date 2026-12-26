"""Parse cached Madras Tamil Lexicon pages (scripts/fetch_dsal.py mtl) into data/mtl/mtl.jsonl.

Follows the Lexicon's front matter (pp. lvii-lxiii):

- "<" gives a certain origin, "prob." a probable one, "perh." a doubtful one;
  "cf." is a mere correspondence. Nothing means no conjecture was possible.
- An origin in Tamil script is Tamil. In italics it is foreign and follows its
  language label, except Sanskrit, which has none. "< E." is English.
- "id." repeats the last origin given. Where entries without an origin stand in
  between, the member is marked ``"id_gap"``. Reduplications and "cf." are passed
  over, as the editors do. ``"id_suspect"``: the first letters do not match.
- ``"particle"``: the member is a grammatical ending, "ஆ neg.", not a word.
- "+" joins compound members; members after the first are often left out:
  ``"last_part_omitted"``.
- ``"more"`` is the English of the senses after the first.
- The origin is the immediate source, not the ultimate one.
- Dravidian cognates stand in square brackets.
- An asterisk marks "words of non-Tamil origin, used either singly or in
  combination with other words" (p. liv), kept as ``"non_tamil"``. The editors
  dropped it after page 506, so its absence means nothing from page 507 on.
- A "<" after the origin gives the origin's own source: ``"also"``, "certain".
- Site pages after 3928 are the supplement (S001-S423), kept as ``"supplement"``.
  Homonym numbers start afresh there: its அ¹ is not the main part's அ¹.
- ``"origin_unread"``: an origin is printed but could not be read.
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
MAIN_PAGES = 3928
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
    # Not in the front matter's list, but printed. ("Spt.", once, for Spanish or
    # Portuguese, is left unread.)
    "Braz.": "Brazilian", "Dutch.": "Dutch", "F.": "French", "L.": "Latin", "Pali": "Pali",
    "Pāḷi.": "Pali", "Pers.": "Persian", "Person.": "Persian", "Sp.": "Spanish", "U": "Urdu",
}

LABEL = "|".join(re.escape(k) for k in sorted(LANGUAGES, key=len, reverse=True))
MARKS = {"<": "certain", "prob.": "probable", "perh.": "doubtful", "cf.": "compare"}
DERIVED = (r"[Ff]em\. of|[Cc]aus\. of|[Rr]edupl\. of|(?:Dial\. )?[Vv]ar\. of|[Cc]orr\. of|[Cc]ontrac\. of|[Nn]eg\. of")
TAG_SAFE_LT = r"<(?!/?(?:tam|i|t|pos|smallcap|sup|super|sub|b)>)"
RELATION = re.compile(rf"\s*(?:({TAG_SAFE_LT}|prob\.|perh\.|cf\.)\s*(?:{TAG_SAFE_LT}\s*)?({DERIVED})?\s*|({DERIVED})\s*)")
MEMBER = re.compile(
    rf"\s*(?:(?P<label>{LABEL})\s*[-,]?\s*)?(?:<tam>(?P<tam>(?:[^<]|<\?>)*)</tam>|<i>(?P<it>(?:[^<]|<\?>)*)</i>)"
    rf"|\s*(?P<id>id\b\.?)|\s*(?P<bare>{LABEL})(?=[\s.]|$)"
)
BRACKET = re.compile(r"\s*\[((?:[^\[\]])*)\]\.?")
COGNATE = re.compile(rf"(?P<labels>(?:(?:{LABEL})\s*)+)<i>(?P<form>[^<]*)</i>")
AFTER_MEMBER = re.compile(r"\s*(?:neg\.|<i>neg</i>\.|suff\.|part\.|pref\.|pl\.)")
PARTICLE = re.compile(r"neg|suff|part")
POS = re.compile(
    r"<i>(?:<pos>)?((?:\d+ ?)?(?:n|v|adv|adj|int|pron|part|conj)\b[^<]*|(?<=<pos>)[^<]*)(?:</pos>)?</i>\.?\s*"
)

# "interrog. pron", "pple", "fin. v", "4 <i>v. intr</i>": taken only right before an origin.
RARE_POS = re.compile(r"((?:\d+ )?)(?:<i>(?:<pos>)?([a-z][a-z. ]*)(?:</?pos>)?</i>|(n)\.)[\s.,-]*(?=<\s|(?:prob|perh|cf)\.\s)")

# "<i>svayam. n</i>.": the part of speech shares the source form's italics.
SHARED = re.compile(r"<i>([^<]*?)\.\s+((?:\d+ )?(?:n|v|adv|adj|int|pron|part)(?:\. (?:tr|intr))?)</i>")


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
                members.append({"language": "Tamil", "form": word(n["tam"])})
            elif n["it"] is not None:
                members.append({"language": LANGUAGES[n["label"]] if n["label"] else "Sanskrit",
                                "form": clean(n["it"])})
            else:
                members.append({"language": LANGUAGES[n["bare"]]})
            rest = rest[n.end() :]
            if a := AFTER_MEMBER.match(rest):
                rest = rest[a.end() :]
                if PARTICLE.search(a[0]):
                    members[-1]["particle"] = True
            plus = re.match(r"\s*\.?\s*\+", rest)
            if not plus:
                break
            if "origin" not in out:
                out["compound"] = True
            rest = rest[plus.end() :]
            if "origin" not in out and not MEMBER.match(rest):
                out["last_part_omitted"] = True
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


def word(text: str) -> str:
    """A referenced Tamil word, without the source or quotation run on after it."""
    return clean(re.split(r"\.\s|\s\(", text.strip(), maxsplit=1)[0])


def later_glosses(text: str) -> str:
    """English of the senses after the first, for telling homonyms apart."""
    found = []
    for part in re.split(r"\s(?:\d+\.|—)\s", text)[1:]:
        english = clean(re.sub(r"<i><?[^<]*>?</i>\.?", " ", part.split("<tam>", 1)[0]))
        if re.search(r"[a-z]{3}|^(?!See|The)[A-Z][a-z]{1,2}\b", english):  # also "Joy" and "Ox"
            found.append(english)
    return "; ".join(found)


def split_entries(page: str) -> list[str]:
    return re.findall(r"<div>\s*(?:<c>[^<]*</c>\s*)?((?:<span[^>]*>\s*)?\*?\s*<hw>.*?)\s*</div>", page, re.S)


def parse_entry(markup: str) -> dict | None:
    markup = re.sub(r"\s+", " ", re.sub(r"</?span[^>]*>", "", markup)).replace("&lt;", "<").replace("<, <tam>", "< <tam>")
    m = re.match(r"(\*)?\s*<hw>\s*<tam>(.*?)</tam>\s*(?:<\?>|\([^)]*\))?\s*(?:<t>(.*?)</t>)?\s*(?:<\?>)?\s*</hw>(.*)", markup)
    if not m:
        return None
    rec: dict = {"headword": clean(m[2]), "translit": clean(m[3] or "")}
    if m[1]:
        rec["non_tamil"] = True
    body = re.sub(r"^[\s.,]+", "", m[4])
    if re.match(TAG_SAFE_LT, body):
        body = SHARED.sub(r"<i>\1</i>. <i>\2</i>", body, count=1)
    # The etymology comes before the part of speech when it covers several of them.
    before, body = parse_origin(body)
    if p := RARE_POS.match(body.lstrip(" .,")):
        rec["pos"] = p[1] + clean(p[2] or p[3])
        body = body.lstrip(" .,")[p.end() :]
    elif p := POS.match(re.sub(r"^[\s.,]+", "", body)):
        rec["pos"] = clean(p[1])
        body = re.sub(r"^[\s.,]+", "", body)[p.end() :]
        # "v. intr. & tr.", and a source such as "(W.)", may stand before the origin.
        more = re.match(r"(?:(?:&|and)?\s*<i>[a-z. ]+</i>\.\s*)?(?:\(<smallcap>[^)]*\)\s*)?(?=<\s)", body)
        if more:
            body = body[more.end() :]
    after, body = parse_origin(body)
    rec |= {**after, **before}
    if see := re.match(r"\s*(?:\d\.\s*)?See <tam>(.*?)</tam>", body):
        rec["see"] = word(see[1])
    elif gloss := first_gloss(body):
        rec["gloss"] = gloss
        # Misprinted etymologies stay in the gloss; say so rather than "none given".
        if "origin" not in rec and re.match(r"<|(?:prob|perh|cf|id)\b\.?", gloss):
            rec["origin_unread"] = True
        if (more := later_glosses(re.sub(r"^\s*1\.\s", "", body))) and more != gloss:
            rec["more"] = more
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
        text = page.read_text(encoding="utf-8")
        entries = split_entries(text)
        if len(entries) != text.count("<hw>"):
            raise SystemExit(f"page {n}: {text.count('<hw>')} headwords but {len(entries)} entries")
        for markup in entries:
            rec = parse_entry(markup)
            if rec is None:
                bad.append((n, markup[:100]))
            else:
                records.append({**rec, **({"supplement": True} if n > MAIN_PAGES else {}), "url": URL.format(n)})
    # "id." never reaches back from the supplement into the main part.
    lost = sum(resolve_ids([r for r in records if r.get("supplement", False) == s]) for s in (False, True))
    OUT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")
    langs = Counter(r["origin"][0].get("language", "unresolved id.") for r in records if "origin" in r)
    print(f"{len(records)} entries -> {OUT.relative_to(ROOT)}; unreadable: {len(bad)}", *bad[:10], sep="\n  ")
    print(f"unresolved id.: {lost}")
    print("suspect id.:", sum(m.get("id_suspect", False) for r in records for m in r.get("origin", [])))
    print("origin printed but unread:", sum(r.get("origin_unread", False) for r in records))
    print("no origin given:", sum("origin" not in r and "origin_unread" not in r for r in records))
    print("first origin by language:", dict(langs.most_common()))


if __name__ == "__main__":
    main()
