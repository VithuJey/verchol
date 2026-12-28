"""Parse cached DEDR pages (scripts/fetch_dsal.py) into data/dedr/dedr.jsonl.

Follows DEDR's own conventions (front matter, section numbers in brackets):

- Italic sigla (Ta., Ma., ...) open each language's forms [46]; forms are bold.
- " / " opens the closing note on Indo-Aryan, which is not Dravidian evidence [9].
  It is kept as printed in ``"indo_aryan_note"``.
- ``"gloss"`` is the English printed after a form or a run of forms, "id." included.
- "?" before a siglum or form marks it as doubtful [48]: kept, ``"doubtful": true``.
- "k(r)uḷḷu" and a vowel with macron + breve each stand for two forms [47].
- "uruvam = uru n." gives uruvam the meaning "= uru n": that of uru as a noun.
- Four groups are missing online. They are copied from the printed book, with
  ``"print_only": true`` and ``"page"`` in place of an address (D-36).
- Appendix groups 1-61 are of Indo-Aryan or other non-Dravidian origin [51]:
  written as "App. 1" ... with ``"appendix": true``.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "dedr"
OUT = ROOT / "data" / "dedr" / "dedr.jsonl"
URL = "https://dsal.uchicago.edu/cgi-bin/app/burrow_query.py?page={}"

# Sigla from front matter section 52. Branches follow the usual four-way
# grouping (DEDR gives only an order); see docs/DECISIONS.md D-13.
LANGUAGES = {
    "Ta.": ("Tamil", "South"), "Ma.": ("Malayalam", "South"), "Ir.": ("Iruḷa", "South"),
    "PālKu.": ("Pālu Kuṟumba", "South"), "PāKu.": ("Pālu Kuṟumba", "South"),
    "ĀlKu.": ("Ālu Kuṟumba", "South"), "Kurub.": ("Beṭṭa Kuruba", "South"),
    "Ko.": ("Kota", "South"), "To.": ("Toda", "South"), "Ka.": ("Kannada", "South"),
    "Koḍ.": ("Koḍagu", "South"), "Tu.": ("Tulu", "South"), "Bel.": ("Belari", "South"),
    "Kor.": ("Koraga", "South"),
    "Te.": ("Telugu", "South-Central"), "Go.": ("Gondi", "South-Central"),
    "Konḍa": ("Konḍa", "South-Central"), "Pe.": ("Pengo", "South-Central"),
    "Manḍ.": ("Manḍa", "South-Central"), "Kui": ("Kui", "South-Central"),
    "Kuwi": ("Kuwi", "South-Central"),
    "Kol.": ("Kolami", "Central"), "Nk.": ("Naikṛi", "Central"),
    "Nk. (Ch.)": ("Naiki of Chanda", "Central"), "Pa.": ("Parji", "Central"),
    "Ga.": ("Gadba", "Central"),
    "Kur.": ("Kuṛux", "North"), "Malt.": ("Malto", "North"), "Br.": ("Brahui", "North"),
}
SIGLA = re.compile(
    r"(?<!\w)(" + "|".join(re.escape(s) for s in sorted(LANGUAGES, key=len, reverse=True)) + r")(?!\w)"
)

LONG_SHORT = re.compile("\u0304[\u0306\u02d8]|\u0306\u0304")  # macron + breve
DOUBT = re.compile(r"(?:^|[\s;,.])\?\s*$")  # a free-standing "?", not a gloss like "who?"

# Section 51: groups 1-5557, no 4054 (moved to App. 46), plus 13 "A" numbers.
EXPECTED = (
    {str(n) for n in range(1, 5558) if n != 4054}
    | {f"{n}A" for n in (583, 854, 1273, 1634, 1693, 3160, 3326, 3431, 3621, 4145, 4265, 5400, 5410)}
    | {f"App. {n}" for n in range(1, 62)}
)

# Entry numbers misprinted online, settled by their place in the sequence:
# (page, printed) -> number.
MISPRINTED = {(197, "1287"): "2187", (197, "1288"): "2188", (250, "2835"): "2885",
              (487, "5282"): "5382", (438, "4896(a)"): "4896"}
# Absent from the online pages, copied from the printed second edition: page and text (D-36).
PRINTED = {
    "1119": (105, "<b><i>Ta.</i> kaṭalāṭi</b> <i>Achyranthes aspera</i>. <b><i>Ma.</i> kaṭalāṭi</b> id. DED 940."),
    "3993": (355, "<b><i>Ko.</i> palc</b> <i>Hypericum mysorense</i>. <b><i>To.</i> paṟc</b> id. DED 3293."),
    "4055": (361, "<b><i>Ta.</i> pācam</b> eye of a needle, sewing, thread. <b><i>Ko.</i> pa·c</b> eye of a needle; "
                  "vulva (as a riddling word). DED 3339."),
    "4453": (394, "<b><i>Ka.</i> pogaḍe, pagaḍe</b> <i>Mimusops elengi</i>. <b><i>Te.</i> pogaḍa</b> id. DED 3148."),
}
# Not in the data yet: 4055 makes compounds of பாசம் "bond" unclear, which is for the owner to settle (D-36).
HELD = {"4055"}
# Letters the online edition gives only by a code of its own font, as the book prints them (D-36).
GLYPHS = {"Q": "θ", "D": "δ", "d": "δ", "E": "ɛ", "e": "ɛ", "G": "γ", "TRA/PPAGA": "τράππαγα"}


class Runs(HTMLParser):
    """Entry markup -> [(text, bold, italic)]. Tags overlap and are sometimes left open,
    so each is a switch, not a stack."""

    def __init__(self, markup: str):
        super().__init__(convert_charrefs=True)
        self.on: Counter[str] = Counter()
        self.runs: list[tuple[str, bool, bool]] = []
        self.feed(markup)
        self.close()

    def handle_starttag(self, tag, attrs):
        self.on[tag] = 1

    def handle_endtag(self, tag):
        self.on[tag] = 0

    def handle_data(self, data):
        if self.on["number"]:
            return
        if self.on["super"] or self.on["sup"]:
            data = f"\x02{data}\x02"  # homonym / source index, not part of a form
        if self.on["at"]:
            data = GLYPHS.get(data.strip(), "\ufffd")  # one we cannot name is kept visible, not guessed
        self.runs.append((data, self.on["b"] > 0, self.on["i"] > 0))


def variants(form: str) -> list[str]:
    """Expand optional phonemes, "k(r)uḷḷu" / "vār(u)", and either-length vowels (section 47)."""
    form = unicodedata.normalize("NFD", form)
    outs = [form]
    if re.search(r"\([^()\s]+\)", form):
        outs = [re.sub(r"[()]", "", form), re.sub(r"\([^()\s]+\)", "", form)]
    res: list[str] = []
    for o in outs:
        if LONG_SHORT.search(o):
            res += [LONG_SHORT.sub("\u0304", o), LONG_SHORT.sub("", o)]
        else:
            res.append(o)
    return [unicodedata.normalize("NFC", r) for r in res]


# English in bold is a markup slip in the source, not a form.
ENGLISH = re.compile(r"(?:^|\s)(?:the|of|to|with|from|is|are|used|usually|also|by|for)(?:\s|$)")
dropped: list[str] = []


def split_forms(bold: str) -> list[str]:
    bold = re.sub("\x02[^\x02]*\x02", "", bold)
    # "(ōti-)", "(-pp-, -tt-)", "[...]" are stems and remarks, not citation forms;
    # a bracket glued to a letter, "k(r)uḷḷu", is an optional phoneme.
    bold = re.sub(r"(?<![^\s,;])\([^()]*\)(?=[\s,;.]|$)|\([^()]*\s[^()]*\)|\[[^\]]*\]?", " ", bold)
    out: list[str] = []
    for part in re.split(r"[,;/=]|(?:^|\s)or\s", bold):
        part = re.sub(r"\s*·\s*", "·", part)  # length mark printed with spaces in the appendix
        part = re.sub(r"\s+", " ", part).strip(" .:?!'\"")
        if part.count("(") != part.count(")"):
            part = part.strip("()")
        if " " in part and (ENGLISH.search(part) or part.count(" ") > 3):
            dropped.append(part)
        elif part and re.search(r"\w", part) and not re.search(r"\d|^DED", part):
            out += [v for v in variants(part) if v not in out]
    return out


def siglum(text: str) -> re.Match | None:
    """Last siglum outside brackets: in "Go. (Ma.)" the bracket names a dialect."""
    found = None
    for m in SIGLA.finditer(text):
        if text.count("(", 0, m.start()) <= text.count(")", 0, m.start()):
            found = m
    return found


# DSAL sometimes loses the italics of a siglum. In plain text it is one only when
# it opens a sentence and directly precedes the forms: "... id. Go. (Mu.) <b>".
PLAIN_SIGLUM = re.compile(
    r"(?:^\s*|[.;\])]\s+|\?\s*)(" + SIGLA.pattern[len(r"(?<!\w)(") : -len(r")(?!\w)")] + r")\s*(?:\([^()]*\)\s*)*$"
)
CROSS_REF = re.compile(r"\b(?:[Cc]f\.|[Ss]ee|or with|go with|with (?:group )?\d+)(?:\W|$)")
POINTS_ELSEWHERE = re.compile(r"(?:\d[A-Z]?|\b[Cc]f\.|\b[Ss]ee|\bwith|\band)\s*$")
# The Indo-Aryan note follows a finished sentence; "avaṉ/avvōṉ" and "iv/ ivai" are alternatives.
IA_NOTE = re.compile(r"(?:^|\s)/\s*(?=[A-Z(\[])|\s/\s*$")


# "uruvam = uru n.": as uru when it is a noun
SAME_AS = re.compile(r"=\s*([^\s=,;]+)\s*$")
GRAMMAR = re.compile(r"\s*(?:n|vb|adj|adv|tr|intr|caus)\.")


def close_bracket(text: str, depth: int) -> tuple[str, int]:
    """Drop text up to where an already open bracket closes."""
    for i, ch in enumerate(text):
        depth += (ch in "([") - (ch in ")]")
        if depth == 0:
            return text[i + 1 :], 0
    return "", depth


def open_bracket(text: str) -> tuple[str, int]:
    """Cut text at a bracket that is still open at its end."""
    stack: list[int] = []
    for i, ch in enumerate(text):
        if ch in "([":
            stack.append(i)
        elif ch in ")]" and stack:
            stack.pop()
    return (text[: stack[0]], len(stack)) if stack else (text, 0)


def parse_entry(markup: str) -> list[dict]:
    return parse(markup)[0]


def tidy(text: str) -> str:
    text = re.sub("\x02[^\x02]*\x02", "", text)
    return re.sub(r"\s+", " ", text).strip(" .;,:")


def parse(markup: str) -> tuple[list[dict], str]:
    """Forms of an entry, and its closing note on Indo-Aryan."""
    # "<->" is a hyphen at a printed line end: "care<-> fulness", but "pola<-> [polap-]".
    markup = re.sub(r"(?<=\S)(?:<->|&lt;-&gt;)\s+(?=\w|\(\w)", "", markup)
    markup = re.sub(r"\s*(?:<->|&lt;-&gt;)", "-", markup)
    runs: list[list] = []
    for text, bold, italic in Runs(markup).runs:  # join neighbours of one style
        bold = bold and not italic  # italics are sigla, species or grammar, bold or not
        if runs and runs[-1][1:] == [bold, italic]:
            runs[-1][0] += text
        else:
            runs.append([text, bold, italic])

    forms: list[dict] = []
    lang: str | None = None
    doubtful_lang = doubtful_form = cross_ref = False
    depth = 0  # open brackets carried over from earlier runs
    prev = ""
    note_text = ""
    glossing: list[dict] = []  # forms whose English is being read

    def add(text: str) -> None:
        nonlocal doubtful_form, glossing
        if not lang or cross_ref:
            return
        language, branch = LANGUAGES[lang]
        for form in split_forms(text):
            rec = {"language": language, "branch": branch, "form": form}
            if doubtful_lang or doubtful_form:
                rec["doubtful"] = True
            same = next((f for f in forms if {k: v for k, v in f.items() if k != "gloss"} == rec), None)
            if same is None:
                forms.append(rec)
                glossing.append(rec)
            elif same not in glossing:
                same["gloss"] = same.get("gloss", "") + "; "
                glossing.append(same)
            doubtful_form = False

    def gloss(text: str) -> None:
        for f in glossing:
            f["gloss"] = f.get("gloss", "") + text

    def rest(i: int, text: str) -> str:
        return re.split(r"\bDED[SN]?\b|\bDEN\b", text + "".join(r[0] for r in runs[i + 1 :]))[0]

    after_siglum = False
    for i, (text, bold, italic) in enumerate(runs):
        # A bracket the source never closes must not swallow the next language.
        if depth and italic and SIGLA.fullmatch(text.strip()) and re.search(r"[.;]\s*$", prev):
            depth = 0
        if depth:
            whole = text
            text, depth = close_bracket(text, depth)
            if depth:
                prev = whole
                continue
        text, depth = open_bracket(text)
        if italic:
            if m := siglum(text):
                glossing = []
                before = text[: m.start()].strip() or prev
                if POINTS_ELSEWHERE.search(before):
                    cross_ref = True
                else:
                    lang = m[1]
                    doubtful_lang = bool(DOUBT.search(before))
                    doubtful_form = cross_ref = False
                    after_siglum = not text[m.end() :].strip()
                    prev = text
                    continue
            else:
                gloss(text)
        elif bold:
            unglossed = [f for f in glossing if not tidy(f.get("gloss", ""))]
            glossing = []
            note = re.search(r"\s/\s", text) if re.search(r"\s/\s+(?:Cf\.|Skt\.)", text) else None
            if note:
                note_text = rest(i, text[note.end() :])
                text = text[: note.start()]
            # A siglum caught inside the bold: "<b>Ka. aḍalu</b>".
            pos = 0
            for m in re.finditer(r"(?:^|(?<=\s))(?:" + SIGLA.pattern + r")(?=\s|$)", text):
                add(text[pos : m.start()])
                lang, pos = m[1], m.end()
                doubtful_lang = bool(DOUBT.search(text[: m.start()] or prev))
                doubtful_form = cross_ref = False
            text = text[pos:]
            same = SAME_AS.search(text)
            after = runs[i + 1][0] if i + 1 < len(runs) else ""
            if same and GRAMMAR.match(after) and any(f["form"] == same[1] and lang and
                                                     f["language"] == LANGUAGES[lang][0] for f in forms):
                add(text[: same.start()])
                gloss(f"= {same[1]} ")
            else:
                add(text)
            glossing = glossing or unglossed  # "maruntu (in cpds. maruttu-) medicine"
            if note:
                break
        else:
            note = IA_NOTE.search(text)
            if note:
                gloss(text[: note.start()])
                note_text = rest(i, text[note.end() :])
                break
            named = PLAIN_SIGLUM.search(text)
            gloss(re.split(r"\bDED[SN]?\b|\bDEN\b|\?\s*$", text[: named.start(1)] if named else text)[0])
            if named or CROSS_REF.search(text):
                glossing = []
            if lang == "Nk." and re.match(r"\s*\(Ch\.\)", text):
                lang = "Nk. (Ch.)"
            if re.search(r"\bDED[SN]?\b|\bDEN\b", text):
                break
            doubtful_form = bool(DOUBT.search(text))
            m = PLAIN_SIGLUM.search(text)
            if m and not text[: m.start(1)].strip() and not re.search(r"(?<![Cc]f)[.;)\]?]\s*$", prev):
                m = None  # mid-sentence: the name belongs to a remark
            if after_siglum and (words := re.match(r"\s*([^\s,.;(]+(?:, [^\s,.;(]+)*)(?:\.|\s*\(|\s*$)", text)):
                add(words[1])  # forms whose bold is missing (entries 475, 812)
            if m and not re.search(r"\b[Cc]f\.\s*$", text[: m.start(1)]):
                lang = m[1]
                doubtful_lang = bool(DOUBT.search(text[: m.start(1)] or prev))
                doubtful_form = cross_ref = False
            elif CROSS_REF.search(text):
                cross_ref = True  # the forms that follow belong to another group
        if text.strip():
            after_siglum = False
        prev = text or prev
    for f in forms:
        if gloss_text := tidy(f.pop("gloss", "")):
            f["gloss"] = gloss_text
    return forms, tidy(note_text)


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    records: list[dict] = []
    for page in sorted(RAW.glob("*.html")):
        n = int(page.stem)
        for markup in re.findall(r'<span class="new_p">(.*?)</span>', page.read_text(encoding="utf-8"), re.S):
            if markup.startswith("Supplement to DBIA"):  # heading of the appendix
                continue
            m = re.match(r"\s*<number>\s*(\S+?)\s*</number>", markup)
            if not m:  # section (b), (c)... of the entry above
                if not re.match(r"\s*(?:<[^>]+>|\()*\s*[a-z]\W", markup):
                    print(f"page {n}: unnumbered block added to {records[-1]['entry']}: {markup[:90]}")
                more, note = parse(markup)
                known = {(f["language"], f["form"], f.get("doubtful")) for f in records[-1]["forms"]}
                records[-1]["forms"] += [
                    f for f in more if (f["language"], f["form"], f.get("doubtful")) not in known]
                if note:
                    records[-1]["indo_aryan_note"] = "; ".join(
                        x for x in (records[-1].get("indo_aryan_note"), note) if x)
                continue
            appendix = n >= 509  # front matter: Appendix starts on p. 509
            if appendix and int(re.match(r"\d+", m[1])[0]) > 61:
                appendix = False  # last main groups share page 509
            number = f"App. {m[1]}" if appendix else MISPRINTED.get((n, m[1]), m[1])
            if records and records[-1]["entry"] == number:
                continue  # entries with sections are printed again for each one
            if "[see App. " in markup:
                continue  # 4054 is a pointer to App. 46
            forms, note = parse(markup)
            rec = {"entry": number, "url": URL.format(n), "forms": forms}
            if note:
                rec["indo_aryan_note"] = note
            if appendix:
                rec["appendix"] = True
            records.append(rec)
    for number, (page, markup) in PRINTED.items():
        if number in HELD:
            continue
        at = next(k for k, r in enumerate(records) if int(re.match(r"\d+", r["entry"])[0]) > int(number))
        records.insert(at, {"entry": number, "page": page, "print_only": True, "forms": parse_entry(markup)})
    found = Counter(r["entry"] for r in records)
    print("missing entries:", sorted(EXPECTED - HELD - found.keys()) or "none", "(held back:", *sorted(HELD), end=")\n")
    print("unexpected entries:", sorted(found.keys() - EXPECTED) or "none")
    print("duplicate entries:", sorted(k for k, n in found.items() if n > 1) or "none")
    print(f"dropped as English: {len(dropped)}", *dropped, sep="\n  ")
    print("entries without forms:", [r["entry"] for r in records if not r["forms"]] or "none")
    OUT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")
    print(f"{len(records)} entries, {sum(len(r['forms']) for r in records)} forms -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
