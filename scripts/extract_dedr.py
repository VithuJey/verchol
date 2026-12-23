"""Parse cached DEDR pages (scripts/fetch_dedr.py) into data/dedr/dedr.jsonl.

Follows DEDR's own conventions (front matter, section numbers in brackets):

- Italic sigla (Ta., Ma., ...) open each language's forms [46]; forms are bold.
- " / " opens the closing note on Indo-Aryan, which is not Dravidian evidence [9].
- "?" before a siglum or form marks it as doubtful [48]: kept, ``"doubtful": true``.
- "k(r)uḷḷu" and a vowel with macron + breve each stand for two forms [47].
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

DOUBT = re.compile(r"(?:^|[\s;,.])\?\s*$")  # a free-standing "?", not a gloss like "who?"

# Section 51: groups 1-5557, no 4054 (moved to App. 46), plus 13 "A" numbers.
EXPECTED = (
    {str(n) for n in range(1, 5558) if n != 4054}
    | {f"{n}A" for n in (583, 854, 1273, 1634, 1693, 3160, 3326, 3431, 3621, 4145, 4265, 5400, 5410)}
    | {f"App. {n}" for n in range(1, 62)}
)


class Runs(HTMLParser):
    """Entry markup -> [(text, bold, italic)]. Tags may overlap, so count depth per tag."""

    def __init__(self, markup: str):
        super().__init__(convert_charrefs=True)
        self.depth: Counter[str] = Counter()
        self.runs: list[tuple[str, bool, bool]] = []
        self.feed(markup)
        self.close()

    def handle_starttag(self, tag, attrs):
        self.depth[tag] += 1

    def handle_endtag(self, tag):
        self.depth[tag] = max(0, self.depth[tag] - 1)

    def handle_data(self, data):
        if self.depth["number"]:
            return
        if self.depth["super"] or self.depth["sup"]:
            data = f"\x02{data}\x02"  # homonym / source index, not part of a form
        if self.depth["at"]:
            data = "\ufffd"  # a glyph DSAL has not encoded; kept visible, not guessed
        self.runs.append((data, self.depth["b"] > 0, self.depth["i"] > 0))


def variants(form: str) -> list[str]:
    """Expand optional phonemes and either-length vowels (section 47)."""
    form = unicodedata.normalize("NFD", form)
    outs = [form]
    if re.search(r"\w\(\w+\)|\(\w+\)\w", form):
        outs = [re.sub(r"\((\w[^()]*)\)", r"\1", form), re.sub(r"\(\w[^()]*\)", "", form)]
    res: list[str] = []
    for o in outs:
        if "\u0304\u0306" in o or "\u0306\u0304" in o:
            both = re.compile("\u0304\u0306|\u0306\u0304")
            res += [both.sub("\u0304", o), both.sub("", o)]
        else:
            res.append(o)
    return [unicodedata.normalize("NFC", r) for r in res]


def split_forms(bold: str) -> list[str]:
    bold = re.sub("\x02[^\x02]*\x02", "", bold)
    # "(ōti-)", "(-pp-, -tt-)", "[...]" are stems and remarks, not citation forms;
    # a bracket glued to a letter, "k(r)uḷḷu", is an optional phoneme.
    bold = re.sub(r"(?<![^\s,;])\([^()]*\)(?!\w)|\[[^\]]*\]?", " ", bold)
    out: list[str] = []
    for part in re.split(r"[,;/]", bold):
        part = re.sub(r"\s*·\s*", "·", part)  # length mark printed with spaces in the appendix
        part = re.sub(r"\s+", " ", part).strip(" .:?!=()'\"")
        if part and re.search(r"\w", part) and not re.search(r"\d|^DED", part):
            out += [v for v in variants(part) if v not in out]
    return out


def siglum(text: str) -> re.Match | None:
    """Last siglum outside brackets: in "Go. (Ma.)" the bracket names a dialect."""
    found = None
    for m in SIGLA.finditer(text):
        if text.count("(", 0, m.start()) <= text.count(")", 0, m.start()):
            found = m
    return found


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
    runs: list[list] = []
    for text, bold, italic in Runs(markup).runs:  # join neighbours of one style
        if runs and runs[-1][1:] == [bold, italic]:
            runs[-1][0] += text
        else:
            runs.append([text, bold, italic])

    forms: list[dict] = []
    lang: str | None = None
    doubtful_lang = doubtful_form = cross_ref = False
    depth = 0  # open brackets carried over from earlier runs
    prev = ""
    for text, bold, italic in runs:
        if depth:
            text, depth = close_bracket(text, depth)
            if depth:
                continue
        text, depth = open_bracket(text)
        if italic:
            if m := siglum(text):
                lang = m[1]
                doubtful_lang = bool(DOUBT.search(text[: m.start()] or prev))
                doubtful_form = cross_ref = False
            prev = text
            continue
        ia_note = re.search(r"(?:^|\s)/(?:\s|$)", text)
        if ia_note:
            text = text[: ia_note.start()]
        if not bold:
            if lang == "Nk." and re.match(r"\s*\(Ch\.\)", text):
                lang = "Nk. (Ch.)"
            if re.search(r"\bDED[SN]?\b|\bDEN\b", text):
                break
            if re.search(r"\b(?:[Cc]f\.|[Ss]ee|or with)(?:\s|$)", text):
                cross_ref = True  # the forms that follow belong to another group
            doubtful_form = bool(DOUBT.search(text))
        elif lang and not cross_ref:
            language, branch = LANGUAGES[lang]
            for form in split_forms(text):
                rec = {"language": language, "branch": branch, "form": form}
                if doubtful_lang or doubtful_form:
                    rec["doubtful"] = True
                if rec not in forms:
                    forms.append(rec)
                doubtful_form = False
        prev = text
        if ia_note:
            break
    return forms


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    records: list[dict] = []
    for page in sorted(RAW.glob("*.html")):
        n = int(page.stem)
        for markup in re.findall(r'<span class="new_p">(.*?)</span>', page.read_text(encoding="utf-8"), re.S):
            m = re.match(r"\s*<number>\s*(\S+?)\s*</number>", markup)
            if not m:
                raise SystemExit(f"page {n}: entry without a number: {markup[:80]}")
            appendix = n >= 509  # front matter: Appendix starts on p. 509
            if appendix and int(re.match(r"\d+", m[1])[0]) > 61:
                appendix = False  # last main groups share page 509
            rec = {"entry": f"App. {m[1]}" if appendix else m[1], "url": URL.format(n),
                   "forms": parse_entry(markup)}
            if appendix:
                rec["appendix"] = True
            records.append(rec)
    found = Counter(r["entry"] for r in records)
    print("missing entries:", sorted(EXPECTED - found.keys()) or "none")
    print("unexpected entries:", sorted(found.keys() - EXPECTED) or "none")
    print("duplicate entries:", sorted(k for k, n in found.items() if n > 1) or "none")
    print("entries without forms:", [r["entry"] for r in records if not r["forms"]] or "none")
    OUT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")
    print(f"{len(records)} entries, {sum(len(r['forms']) for r in records)} forms -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
