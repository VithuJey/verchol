"""Remove case and verb endings, accepting only what a dictionary lists (DECISIONS.md D-18).

Works on the transliteration. Nouns: ending off, then the stem changes undone (காலத்த்- -> காலம்).
Verbs: the tense marker must suit the class the Lexicon prints, -தல் or -த்தல், so that
வருகிறான் finds வரு-தல் and நடக்கிறான் finds நட-த்தல்.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator

# is it listed? (transliterated stem, "noun" | "weak" | "strong") -> bool
Listed = Callable[[str, str], bool]

VOWEL = "aāiīuūeēoōAĀIĪUŪEĒOŌ"
MIN_STEM = 3

_CASES = sorted(
    "ai āl ōṭu oṭu uṭaṉ uṭaiya il ilē iliruntu iliruntē iṉ iṉatu iṉuṭaiya atu iṭam iṭamiruntu ukku ukkāka ukkāṉa "
    "ukkuḷ ukkuḷḷē ukkiṭaiyē kku kkāka kkāṉa kkuḷ āka āṉa āy ākavē iṉāl iṉai iṉpaṭi iṟku iṟkāka iṟkāṉa iṟkuḷ "
    "āṉatu āṉavai āṉavar āṉavarkaḷ illāta illāmal uḷḷa uṭaiyavar uṭaiyavarkaḷ um ākum āyiṟṟu".split(), key=len, reverse=True)
_CLITICS = ("um", "ē", "ō", "tāṉ", "āvatu", "ām", "ā")
# Words of grammar that Tamil writes together with the word before: செல்லும்போது, வழக்கம்போல, இதுவென்று, பிறிதொரு (D-26).
_JOINED = tuple(
    "pōla pōlavē pōṉṟa pōtu pōtum poḻutu varai varaikkum varaiyil varaiyilum piṉ piṉṉar piṟaku kūṭa "
    "eṉṟu eṉṟum eṉṟa eṉa eṉavē eṉpatu ellām illai alla aṟṟa ilāta ūṭāka āki ēṉum oru oṉṟu".split())

_PERSON = r"(?:ēṉ|āy|āṉ|āḷ|ār|ārkaḷ|ōm|īr|īrkaḷ|aṉar|aṉa|atu|a|avaṉ|avaḷ|avar|avarkaḷ|avai|avaṟṟ|āl|ataṉ|atāl|atai|" \
          r"ataṟku|ataṟkāka|ataṟkāṉa|atil|atiliruntu|atuṭaṉ|atuṭaṉē|apaṭi|apōtu|āka|ālum|atāka|amai|amaiyāl|" \
          r"avaṟṟ(?:ai|āl|il|iṉ|iṟku|ukku|ukkāka|ōṭu|uṭaṉ))"
_NEGATIVE = r"(?:āta|ātu|āmal|ātē|ātīrkaḷ|ātavar|ātavarkaḷ|āviṭṭāl|āviṭil|ātatu|ātatāl)"
_INFINITIVE = r"(?:a|avē|alām|avum|avillai|aliṉ|āṉ)?"
_WEAK = re.compile(rf"(?:(?:kiṟ|kiṉṟ|nt|t|iṉ|v){_PERSON}|iya(?:tu|vaṉ|vaḷ|var|varkaḷ|vai|taṉ|tāl|tai|taṟku|til|poḻutu)?|"
                   rf"i|ntu|tu|um|{_NEGATIVE}|a(?:vē|vum|villai|lām)?|al|tal|utal|ātal|vatu|attakka|"
                   r"(?:u?ṅ)kaḷ|pavar|pavarkaḷ|pavai|pavaṟṟ(?:ai|āl|il|iṉ|iṟku|ukku|ukkāka|ōṭu|uṭaṉ)|vōr|ñar)$")
_STRONG = re.compile(rf"(?:(?:kkiṟ|kkiṉṟ|tt|nt|pp){_PERSON}|ttu|ntu|kkum|kk{_NEGATIVE}|kka(?:vē|vum|villai|lām|ttakka)?|"
                     r"ttal|kkai|ppu|ppavar|ppavarkaḷ|ppōr|u?ṅkaḷ)$")
# Verbs added after a participle or an infinitive carry no meaning of their own here.
_HELPERS = re.compile(
    r"(?<=[iu])[ky]?(?:k?koṇṭ|k?koḷ|viṭṭ|viṭu|iru(?=kk|nt|pp|$)|uḷḷ|vaitt|vaikk|pōṉ|pōk|vant|varu|tarukiṟ|koṭu|pārt|tīrt|aruḷ)\S*$|"
    r"(?<=nt|tt|ṇṭ|ṉṟ|ṭṭ|ṟṟ)(?:iru(?=kk|nt|pp|$)|uḷḷ)\S*$|"  # அமர்ந்து + இருக்கிறது
    r"(?<=a)(?:v(?:iru(?=kk|nt|pp|$)|uḷḷ)|p?paṭ[ṭu]|vēṇṭ|k?kūṭ|muṭi|mudi|vai|vait|c?cey|t?toṭaṅk|iyal|vill)\S*$")


def _nominatives(o: str) -> Iterator[str]:
    """Dictionary forms an oblique stem may come from."""
    yield o
    if o[-1] in "yv" and o[-2:-1] and o[-2] in VOWEL:
        yield o[:-1]
    if o.endswith("att"):
        yield o[:-2] + "m"
    if o.endswith("attu"):
        yield o[:-3] + "m"
    if o[-1] not in VOWEL:
        yield o + "u"
    if len(o) > 2 and o[-1] == o[-2]:
        yield o[:-1]
        if o[-1] in "ṭṟ":
            yield o[:-1] + "u"
    if o.endswith("aṉ") and len(o) > 5:
        yield o[:-1] + "m"


def _singulars(n: str) -> Iterator[str]:
    yield n
    for plural in ("kaḷ", "kaḷu"):
        if n.endswith(plural) and len(n) > len(plural) + 1:
            s = n[: -len(plural)]
            yield s
            last = {"ṅ": "m", "ṭ": "ḷ", "ṟ": "l"}.get(s[-1])
            if last:
                yield s[:-1] + last
            if s[-1] == "k":
                yield s[:-1]


def _short(word: str, listed: Listed) -> list[str]:
    """Nouns that lose their last letter before another noun: உலக வரலாறு, சோழ நாடு, நாட்டு மக்கள், இந்திய அரசு."""
    if len(word) > 5 and word[-1] in "kctp" and word[-2] in VOWEL:
        word = word[:-1]
    if len(word) < 4:
        return []
    if word.endswith("iya") or len(word) > 6 and word[-1] == "a":
        if listed(word[:-1] + "ā", "noun"):
            return [word[:-1] + "ā"]  # இந்திய, அமெரிக்க
    if word[-1] == "a":
        return [s for s in (word + "m", word + "ṉ") if listed(s, "noun")]
    if word.endswith(("ṭṭu", "ṟṟu")):
        return [s for s in (word[:-2] + "u",) if listed(s, "noun")]
    return []


def _noun(word: str, listed: Listed) -> Iterator[tuple[int, str]]:
    obliques = [word] + [word[: -len(c)] for c in _CASES if word.endswith(c)]
    for o in obliques:
        if len(o) < 2:
            continue
        for n in _nominatives(o):
            for s in _singulars(n):
                if len(s) >= MIN_STEM and s != word and listed(s, "noun"):
                    yield len(o), s
                elif len(s) > 4 and s.endswith("ar") and not listed(s, "noun") and listed(s[:-1] + "ṉ", "noun"):
                    yield len(o), s[:-1] + "ṉ"  # வீரர், வீரர்கள் -> வீரன்


def _verb_stems(rest: str) -> Iterator[str]:
    yield rest
    if rest and rest[-1] in "yv" and rest[-2:-1] and rest[-2] in VOWEL:
        yield rest[:-1]
    if rest and rest[-1] not in VOWEL:
        yield rest + "u"
        if len(rest) > 2 and rest[-1] == rest[-2]:
            yield rest[:-1]


# Past stems that change shape: எழுது is regular, but செல் -> சென்ற்-, கொள் -> கொண்ட்-, பெறு -> பெற்ற்-, போடு -> போட்ட்-
_FUSED = (("ṉṟ", ("l", "ṉ")), ("ṇṭ", ("ḷ", "ṇ")), ("ṟṟ", ("l", "ṟu")), ("ṭṭ", ("ḷ", "ṭu")), ("ṉṉ", ("ṉ",)))
# கேள் + க்க -> கேட்க, நில் + க்கிறான் -> நிற்கிறான்
_HARD = (("ṭk", "ḷ"), ("ṟk", "l"), ("ṭp", "ḷ"), ("ṟp", "l"))
_AFTER_HARD = re.compile(
    rf"(?:(?:iṟ|iṉṟ){_PERSON}|um|{_NEGATIVE}|a(?:vē|vum|villai|lām)?|avar|avarkaḷ|{_PERSON})$")
_AFTER_PAST = re.compile(rf"(?:{_PERSON}|u|um)$")


# Forms no rule gives: (start of the word, dictionary form, is it a verb)
_IRREGULAR = (("vant", "vā", True), ("varukiṟ", "vā", True), ("varukiṉṟ", "vā", True), ("varuv", "vā", True),
              ("varum", "vā", True), ("tant", "tā", True), ("tarukiṟ", "tā", True), ("tarukiṉṟ", "tā", True),
              ("taruv", "tā", True), ("tarum", "tā", True),
              ("vāruṅk", "vā", True), ("tāruṅk", "tā", True),
              ("iṉṉor", "iṉṉum", False), ("iṉṉoṉṟ", "iṉṉum", False), ("illāmal", "illai", False), ("illāta", "illai", False),
              # the forms before an ending of அது and its plural அவை
              ("ataṉ", "atu", False), ("itaṉ", "itu", False), ("etaṉ", "etu", False),
              ("avaṟṟ", "atu", False), ("ivaṟṟ", "itu", False), ("evaṟṟ", "etu", False),
              ("avvaḷav", "aḷavu", False), ("ivvaḷav", "aḷavu", False), ("evvaḷav", "aḷavu", False),
              ("avvappōtu", "appōtu", False),
              ("ataṟk", "atu", False), ("itaṟk", "itu", False), ("etaṟk", "etu", False),
              ("atellām", "atu", False), ("itellām", "itu", False),
              ("uṅkaḷ", "nīṅkaḷ", False), ("umakk", "nīr", False), ("ummuṭ", "nīr", False), ("ummai", "nīr", False),
              ("umatu", "nīr", False), ("eṉatu", "nāṉ", False), ("uṉatu", "nī", False),
              ("eṉakk", "nāṉ", False), ("eṉṉ", "nāṉ", False), ("uṉakk", "nī", False), ("uṉṉ", "nī", False),
              ("namakk", "nām", False), ("nammai", "nām", False), ("tamakk", "tām", False), ("taṉakk", "tāṉ", False))

# Verbs too short for the rules, whole words only: என்றார், போய்விட்டது, ஆயிற்று, உள்ளனர், எதுவும்
_WHOLE = tuple((re.compile(rf"(?:{pattern})$"), stem, verb) for pattern, stem, verb in (
    (rf"eṉ(?:(?:ṟ|kiṟ|kiṉṟ|p|v){_PERSON}|ṟum|pavar|pavarkaḷ|kiṟavarkaḷ|um|āmal|a[kctp]?|avē|avum|appaṭ\S+)", "eṉ", True),
    (rf"pō(?:(?:kiṟ|kiṉṟ|ṉ|v){_PERSON}|ka|kavē|kum|kalām|kavillai|kāt\S+|kāmal|yiṟṟu|yiṉa|"
     r"y(?:[kctp]|viṭ\S+|k?ko(?:ṇṭ|ḷ)\S+)?)", "pō", True),
    (rf"ā(?:(?:kiṟ|kiṉṟ|ṉ|v){_PERSON}|ka|kum|kalām|kāt\S+|kāmal|yiṟṟu|yiṉa|kiya(?!m)\S*)", "ā", True),
    (rf"kaṇṭ{_PERSON}", "kāṇ", True), (rf"coṉṉ{_PERSON}", "col", True), (r"vara(?:vē|vum|lām|villai)?", "vā", True),
    (r"tara(?:vē|vum|lām|villai)?", "tā", True),
    (rf"uḷḷ(?:{_PERSON}|aṉa|avarkaḷ)", "uḷ", False),
    (r"ēt(?:ō|āvatu|ēṉum|um)", "ētu", False), ("atē", "atu", False), ("itē", "itu", False), ("ippa", "ippōtu", False)))


# Verbs built with ஆகு "become", which the Lexicon prints as உருவா-தல்: உருவாகிறது, குணமாகி, காலமானார். The forms that
# also say "as, being, is" stay with the noun (காலமாக, அழகான), except for the few verbs named here (D-33).
_BECOME = tuple(re.compile(rf"({base}ā)(?:{forms})$") for base, forms in (
    (".{2,}", r"(?:kiṟ|kiṉṟ)" + _PERSON + r"|ku(?:tal\S*)?|ki[kctp]?|ki(?:viṭ|yiru|yuḷḷ|k?koṇṭ|k?koḷ)\S+|ṉ(?:ēṉ|āṉ|āḷ|ār|ārkaḷ|ōm|aṉar)|"
              r"v(?:ēṉ|āṉ|āḷ|ār|ārkaḷ|ōm)|kāmal|kāta|kātu|kavillai|yiṟṟu|yiṉa|tal(?:ai|āl|iṉ|ukku|um)?"),
    ("(?:uruv|uṇṭ|uḷḷ|veḷiy)", rf"ka[kctp]?|kavē|kavum|kalām|kum|ṉ{_PERSON}|v{_PERSON}|kiya\S*")))
_MAKING = re.compile(r"(.{2,}ākk)a(?:m|mum|mē|tt\S+|ṅkaḷ\S*)$")  # உருவாக்கம் "making", from உருவாக்கு


def _verb(word: str, listed: Listed) -> Iterator[tuple[int, str]]:
    for pattern, kind in ((_STRONG, "strong"), (_WEAK, "weak")):
        for at in range(2, len(word)):
            if pattern.match(word, at):
                for s in _verb_stems(word[:at]):
                    if s == word[:at] + "u" and word[at] not in VOWEL:
                        continue  # -உ is lost only before a vowel: பேசுகிறான் but பேசினான்
                    if len(s) >= 2 and listed(s, kind):
                        # கொடுக்கும் is கொடு + க்கும் as well as a possible கொடுக்கு + உம்: keep both
                        yield at - 2 if kind == "weak" and s.endswith("kku") else at, s
    for at in range(3, len(word)):
        if _AFTER_PAST.match(word, at):
            for fused, finals in _FUSED:
                if word[:at].endswith(fused):
                    for final in finals:
                        s = word[: at - 2] + final
                        # strong verbs in -l and -ḷ: நில் -> நின்ற்-, கேள் -> கேட்ட்-
                        for kind in ("weak", "strong") if final in ("l", "ḷ") else ("weak",):
                            if len(s) >= 3 and listed(s, kind):
                                yield at, s
        if _AFTER_HARD.match(word, at):
            for hard, final in _HARD:
                if word[:at].endswith(hard):
                    s = word[: at - 2] + final
                    yield from ((at, s) for kind in ("weak", "strong") if len(s) >= 3 and listed(s, kind))


def _readings(word: str, listed: Listed) -> Iterator[tuple[str, bool]]:
    """The word, without a joining consonant, words of grammar, clitics and helper verbs, least removed first,
    and whether a helper verb is gone, so that a verb must be left."""
    seen = {word: None}
    if len(word) > 4 and word[-1] in "kctp" and word[-2] in VOWEL:
        seen[word[:-1]] = None
    for tails in (_JOINED, _JOINED, _CLITICS):  # அது-வரைக்கும், பிறிது-ஒன்று-இலாத
        for w in list(seen):
            for c in tails:
                if w.endswith(c) and len(w) > len(c) + 2:
                    rest = w[: -len(c)]
                    seen[rest] = None
                    if rest[-1] in "yv" and rest[-2] in VOWEL:
                        seen[rest[:-1]] = None
                    elif rest[-1] not in VOWEL and not listed(rest, "noun"):  # தானே is தான், not தானு
                        seen[rest + "u"] = None
    helped: dict[str, None] = {}
    for w in seen:
        m = _HELPERS.search(w)
        if m and m.start() > 3:
            rest = w[: m.start()]
            helped[rest if rest[-1] in VOWEL else rest + "u"] = None
    yield from ((w, False) for w in seen)
    yield from ((w, True) for w in helped if w not in seen)


def strip(word: str, listed: Listed) -> list[tuple[str, bool]]:
    """(stem, is it a verb), for each dictionary word that ``word`` may be a form of."""
    made = _MAKING.match(word)
    if made and listed(made[1] + "u", "weak"):
        return [(made[1] + "u", True)]
    return _strip(word, listed) or _pointed(word, listed) or [(s, False) for s in _short(word, listed)]


def _strip(word: str, listed: Listed) -> list[tuple[str, bool]]:
    """The reading that keeps most of the word.

    A bare noun does not hide a verb form spelled alike: வைத்துப் is a noun in the Lexicon and also வை-.
    """
    best: dict[tuple[str, bool], None] = {}
    verbs: dict[tuple[str, bool], None] = {}
    size = verb_size = 0
    bare = False
    for start, stem, verb in _IRREGULAR:
        if word.startswith(start) and any(listed(stem, k) for k in (("weak", "strong") if verb else ("noun",))):
            return [(stem, verb)]
    readings = list(_readings(word, listed))
    for w, _ in readings:
        for pattern in _BECOME:
            if (m := pattern.match(w)) and listed(m[1], "weak") and (w == word or not w.endswith("ku")):  # ஒன்றாகும்: "is one"
                return [(m[1], True)]
    for w, helped in readings:
        for pattern, stem, verb in _WHOLE:
            if not helped and pattern.match(w) and any(
                    listed(stem, k) for k in (("weak", "strong") if verb else ("noun",))):
                return [(stem, verb)]
    for w, helped in readings:
        found = [(n, s, True) for n, s in _verb(w, listed)]
        if not (helped and found):  # கோத்துக்கொண்டு is from கோ-, not from a noun கோத்து
            whole = w != word and listed(w, "noun")
            found = [(n, s, False) for n, s in _noun(w, listed) if not (whole and n == len(w))] + found
            if whole:
                found.append((len(w), w, False))
        for n, s, verb in found:
            if n > size:
                best, size, bare = {}, n, False
            if n == size:
                best[s, verb] = None
                bare = bare or s == w
            if verb and n > verb_size:
                verbs, verb_size = {}, n
            if verb and n == verb_size:
                verbs[s, True] = None
    return list(best | verbs if bare else best)


def _pointed(word: str, listed: Listed) -> list[tuple[str, bool]]:
    """Without அ, இ or எ "that, this, which" joined to a noun: எப்பொருளிலும், அவ்வளவாக."""
    if len(word) < 6 or word[0] not in "aie" or word[1] != word[2] or word[1] in VOWEL:
        return []
    rest = word[2:]
    return [(rest, False)] if listed(rest, "noun") else [x for x in _strip(rest, listed) if not x[1]]
