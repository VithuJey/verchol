// The Tamil Etymological Dictionary, which follows Devaneya Pavanar's school (DECISIONS.md D-19, D-27).

const ENTITIES = { nbsp: " ", amp: "&", lt: "<", gt: ">", quot: '"' };
const unescape = (text) => text.replace(/&(?:#(\d+)|(\w+));/g, (all, code, name) => (code ? String.fromCodePoint(code) : ENTITIES[name] ?? all));

const TAMIL = "[\\u0b80-\\u0bff]";
const LANGUAGE = "(?:Skt|Pkt|Pali|Pāli|Ar|Arab|Pers?|U|H|Hind|E|ME|Port|Fr|Dut|Mhr|Mar|Ma|Ka|Te|Tu|L|Gk?|M|K|T)\\.";
const SEE = new RegExp(`(?:^|[;:.,)])\\s*(?:\\d+\\.\\s*)?(${TAMIL}+)\\s*(\\d*)(?:-${TAMIL}+)?\\s*பார்க்க`);

/** The English of a line, as _english() in sorkuvai.py. */
function englishOf(line) {
  const text = line.replace(new RegExp(`\\([^()]*${TAMIL}[^()]*\\)`, "g"), " ").replace(new RegExp(`^.*${TAMIL}`), "").replaceAll("{}", "")
    .replace(/^[\s\d;:.,)\]'’”]+/, "").replace(/\s+/g, " ").replace(/[.,;: ]+$/, "");
  if (new RegExp(`^${LANGUAGE}`).test(text) || /(?:^|;)\s*see\b/i.test(text)) return "";
  return /[a-z]{3}/.test(text.replace(/\([^()]*\)/g, "")) ? text : ""; // not "(aux.)" alone
}

/** The entries in an answer of its site, as parse() in sorkuvai.py. */
export function parse(answer) {
  const out = new Map();
  for (const text of (Array.isArray(answer.list2) ? answer.list2 : []).flatMap((group) => group.list)) {
    const lines = text.split(/<BR>/i).map((x) => unescape(x.replace(/<[^>]+>/g, "")).replace(/\u00a0/g, " ").trim()).filter(Boolean);
    if (!lines.length) continue;
    const body = lines.slice(2);
    const at = body.findIndex((x) => x.startsWith("["));
    const before = at < 0 ? body : body.slice(0, at);
    const english = [...new Set(before.map(englishOf).filter(Boolean))];
    if (!english.length) english.push(...body.filter((x) => !/[\u0b80-\u0bff]/.test(x) && englishOf(x)).slice(0, 1).map((x) => x.replace(/[.,; ]+$/, "")));
    const whole = lines.slice(1).join(" ").replaceAll(");", ")");
    const found = [...whole.matchAll(/\[(.+?)(?:\]|$)/g)].filter(([, b]) => /→|=|\+|–| - |Skt|வ\.|E\.|<|>/.test(b));
    const origin = [...new Set(found.map(([, b]) => b.trim().replace(/\{\}/g, "").replace(/-→/g, "→").replace(/\s+/g, " ").replace(/[-;,\s]+$/, "").trim()))].join(" / ");
    const headword = (lines[0].match(/^[\u0b80-\u0bff]+[\d௦]*/)?.[0] ?? lines[0]).replace("௦", "0");
    const last = found.at(-1);
    const why = last ? whole.slice(last.index + last[0].length).replace(/^[\s.,;\]]+/, "").replace(/\s+/g, " ").trim() : "";
    const see = last ? null : before.map((x) => x.match(SEE)).find(Boolean);
    const entry = { headword, meaning: english[0] ?? "", origin, more: english.slice(1).join(" / "), see: see ? see[1] + see[2] : "",
      why: /[\u0b80-\u0bff].{24}/.test(why) && !/^[\u0b80-\u0bff]+\d*\s*பார்க்க/.test(why) ? why : "" };
    out.set(JSON.stringify(Object.values(entry)), entry);
  }
  return [...out.values()];
}

/** With "see ஆய்தம்2" replaced by that entry, as follow() in sorkuvai.py. ask(word): a promise of its entries. */
export async function follow(entries, ask) {
  const out = await Promise.all(entries.map(async (e) => {
    if (!e.see || e.meaning) return [e];
    const word = e.see.replace(/\d+$/, "");
    const found = (await ask(word).catch(() => [])).filter((x) => x.headword === e.see || (e.see === word && x.headword.replace(/\d+$/, "") === word));
    return found.length ? found : [e];
  }));
  return [...new Map(out.flat().map((e) => [JSON.stringify(Object.values(e)), e])).values()];
}

const OTHER = "(?:Skt|Pkt|Pali|Pāli|Ar|Pers?|U|H|Hind|E|ME|Port|Fr|Dut|Mhr|Mar|வ)\\.";
/** As view() in sorkuvai.py. What a printed derivation says: "loan" into Tamil, "lent" from Tamil, "tamil", or "" if it can't be told.
 *  "குரு + நாடி" alone only names the parts of a word, not where they come from. */
export function view(origin) {
  const text = origin.replace(/\([^()]*\)/g, " ").replace(/(?:வ\.\s*மொ\.\s*வ|த\.\s*வ|வ\.\s*வ|வே\.\s*க|தமி\.?\s*வ)\.?[\s\d,.]*/g, " ");
  if (/^\s*([\u0b80-\u0bff]+)\d*\s*→\s*\1(?:-\S*|\d*)[\s.]*$/.test(text)) return ""; // "வெகு → வெகு-த்தல்", "கருடன்1 → கருடன்2": the same word
  if (new RegExp(`^\\s*${OTHER}|→\\s*த\\.`).test(text)) return "loan";
  if (new RegExp(`→\\s*${OTHER}`).test(text)) return "lent";
  if (new RegExp(OTHER).test(text)) return "";
  return /[\u0b80-\u0bff][^→–]*(?:→|–|\s-\s)[^→–]*[\u0b80-\u0bff]/.test(text) || /[\u0b80-\u0bff]\s*=\s*\S*[\u0b80-\u0bff]/.test(text) ? "tamil" : "";
}

/** The steps of a derivation that lead to a word: the last row of arrows that ends in it. [] if none does. */
export function chain(origin, word) {
  const rows = [...origin.replace(/\([^()]*\)/g, " ").matchAll(/(?:Skt\.\s*[^\s→]+|[\u0b80-\u0bff]+\d*)(?:\s*→\s*(?:த\.\s*|வ\.\s*|Skt\.\s*)?[\u0b80-\u0bff\p{Script=Latin}\u0300-\u036f-]+\d*)+/gu)]
    .map(([row]) => row.split("→").map((x) => x.replace(/^\s*(?:த|வ)\.\s*/, "").trim()));
  return rows.findLast((row) => row.at(-1).replace(/\d+$/, "") === word) ?? [];
}

/** The word that a derivation starts from: சமம் of "சமம் → சமர்". */
export const start = (origin) => origin.replace(/\([^()]*\)/g, " ").match(/[\u0b82-\u0bd7]+/)?.[0] ?? "";

/** Whether it derives the word as a whole, "பெரு(மை) → பெருமிதம்", and does not put it together from parts. */
const whole = ({ headword, origin }) => !origin.includes("+")
  && new RegExp(`→\\s*${headword.replace(/\d+$/, "")}(?![\u0b80-\u0bff])`).test(origin);

const COMMON = new Set("the and with for from which that used its his her one any all not very other kind sort such person thing things etc see also being having made make become get give put take".split(" "));
const words = (text) => new Set((text.toLowerCase().match(/[a-z]{3,}/g) ?? []).filter((w) => !COMMON.has(w)).map((w) => w.replace(/s$/, "")));
/** The word without homonym number and dictionary ending. */
export const stem = (form) => form.replace(/-(?=மை)/, "").match(/^[\u0b82-\u0bd7]+/)?.[0];

/** The page of a word on the dictionary's own site. */
export const page = (word) => `https://sorkuvai.tn.gov.in/?q=${encodeURIComponent(word.replace(/\d+$/, ""))}&l=en`;

/** The meaning that an entry shares with a gloss, or "". One of its later meanings must share half its words, as in OriginEngine._defended. */
export function means({ meaning, more }, gloss) {
  const first = (text) => text.toLowerCase().split(",")[0].trim();
  const wanted = words(gloss);
  if (alike(gloss, meaning)) return meaning;
  return [meaning, ...(more ? more.split(" / ") : [])].find((text) => {
    const has = words(text);
    return (gloss && first(gloss) === first(text)) || (has.size > 0 && 2 * [...has].filter((w) => wanted.has(w)).length >= has.size);
  }) ?? "";
}

/** A loan, contested if these entries have it from Tamil, else null. As OriginEngine._defended, except that a loan
 *  they start from always counts against them. label(word): what a word is marked as. */
export function contest(sense, entries, label) {
  const { decision, gloss, also = [] } = sense;
  if (!["foreign", "hybrid", "foreign_or_hybrid"].includes(decision.label) || decision.evidence.some((e) => e.source === "Owner's review")) return null;
  const same = entries.filter((e) => view(e.origin) && means(e, gloss));
  if (same.some((e) => view(e.origin) === "loan")) return null;
  // Of a word that is only partly a loan, "திரு + மலை" only names the parts (D-35).
  const found = same.filter((e) => (decision.label === "foreign" || whole(e))
    && (start(e.origin) === stem(sense.headword) || !["foreign", "hybrid", "foreign_or_hybrid"].includes(label(start(e.origin)))));
  const [loan, other] = [true, false].map((x) => also.filter((e) => /(?:borrowed|derived|inherited|from)[^.]*(?:Sanskrit|Pali|Prakrit)/i.test(e.says) === x));
  return found.length ? { ...sense, decision: { ...decision, label: "contested", evidence: [...decision.evidence, ...loan] }, other, also: found.map((e) => (
    { source: "Sorkuvai", entry: e.headword, says: `${means(e, gloss)}: ${e.origin}`, url: page(e.headword) })) } : null;
}

/** Whether two meanings have a word in common. */
export function alike(a, b) {
  const other = words(b);
  return [...words(a)].some((w) => other.has(w));
}
