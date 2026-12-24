// The Tamil Etymological Dictionary, which follows Devaneya Pavanar's school (DECISIONS.md D-19, D-27).

const ENTITIES = { nbsp: " ", amp: "&", lt: "<", gt: ">", quot: '"' };
const unescape = (text) => text.replace(/&(?:#(\d+)|(\w+));/g, (all, code, name) => (code ? String.fromCodePoint(code) : ENTITIES[name] ?? all));

/** The entries in an answer of its site, as parse() in sorkuvai.py. */
export function parse(answer) {
  const out = new Map();
  for (const text of (Array.isArray(answer.list2) ? answer.list2 : []).flatMap((group) => group.list)) {
    const lines = text.split(/<BR>/i).map((x) => unescape(x.replace(/<[^>]+>/g, "")).replace(/\u00a0/g, " ").trim()).filter(Boolean);
    if (!lines.length) continue;
    const english = lines.slice(2).find((x) => !/[\u0b80-\u0bff]/.test(x) && /[a-z]{3}/.test(x)) ?? "";
    const whole = lines.slice(1).join(" ").replaceAll(");", ")");
    const origin = [...new Set([...whole.matchAll(/\[(.+?)(?:\]|$)/g)].map(([, b]) => b.trim())
      .filter((b) => /→|=|\+|–| - |Skt|வ\.|E\.|<|>/.test(b))
      .map((b) => b.replace(/\{\}/g, "").replace(/-→/g, "→").replace(/\s+/g, " ").replace(/[-;,\s]+$/, "").trim()))].join(" / ");
    const headword = (lines[0].match(/^[\u0b80-\u0bff]+[\d௦]*/)?.[0] ?? lines[0]).replace("௦", "0");
    const entry = { headword, meaning: english.replace(/[.,; ]+$/, ""), origin };
    out.set(JSON.stringify(Object.values(entry)), entry);
  }
  return [...out.values()];
}

const OTHER = "(?:Skt|Pkt|Pali|Pāli|Ar|Pers?|U|H|Hind|E|ME|Port|Fr|Dut|Mhr|Mar|வ)\\.";
/** As view() in sorkuvai.py. What a printed derivation says: "loan" into Tamil, "lent" from Tamil, "tamil", or "" if it can't be told.
 *  "குரு + நாடி" alone only names the parts of a word, not where they come from. */
export function view(origin) {
  const text = origin.replace(/\([^()]*\)/g, " ").replace(/(?:வ\.\s*மொ\.\s*வ|த\.\s*வ|வ\.\s*வ|வே\.\s*க|தமி\.?\s*வ)\.?[\s\d,.]*/g, " ");
  if (new RegExp(`^\\s*${OTHER}|→\\s*த\\.`).test(text)) return "loan";
  if (new RegExp(`→\\s*${OTHER}`).test(text)) return "lent";
  if (new RegExp(OTHER).test(text)) return "";
  return /[\u0b80-\u0bff][^→–]*(?:→|–|\s-\s)[^→–]*[\u0b80-\u0bff]/.test(text) || /[\u0b80-\u0bff]\s*=\s*\S*[\u0b80-\u0bff]/.test(text) ? "tamil" : "";
}

/** The word that a derivation starts from: சமம் of "சமம் → சமர்". */
export const start = (origin) => origin.replace(/\([^()]*\)/g, " ").match(/[\u0b82-\u0bd7]+/)?.[0] ?? "";

const COMMON = new Set("the and with for from which that used its his her one any all not very other kind sort such person thing things etc see also being having made make become get give put take".split(" "));
const words = (text) => new Set((text.toLowerCase().match(/[a-z]{3,}/g) ?? []).filter((w) => !COMMON.has(w)).map((w) => w.replace(/s$/, "")));
/** The word without homonym number and dictionary ending. */
export const stem = (form) => form.replace(/-(?=மை)/, "").match(/^[\u0b82-\u0bd7]+/)?.[0];

const URL = "https://sorkuvai.tn.gov.in/";
/** A loan, contested if these entries have it from Tamil, else null. As OriginEngine._defended, except that a loan
 *  they start from always counts against them. label(word): what a word is marked as. */
export function contest(sense, entries, label) {
  const { decision, gloss, also = [] } = sense;
  if (decision.label !== "foreign" || decision.evidence.some((e) => e.source === "Owner's review")) return null;
  const first = (text) => text.toLowerCase().split(",")[0];
  const same = entries.filter((e) => view(e.origin) && (alike(gloss, e.meaning) || (gloss && first(gloss) === first(e.meaning))));
  if (same.some((e) => view(e.origin) === "loan")) return null;
  const found = same.filter((e) => start(e.origin) === stem(sense.headword) || !["foreign", "hybrid", "foreign_or_hybrid"].includes(label(start(e.origin))));
  const [loan, other] = [true, false].map((x) => also.filter((e) => /(?:borrowed|derived|inherited|from)[^.]*(?:Sanskrit|Pali|Prakrit)/i.test(e.says) === x));
  return found.length ? { ...sense, decision: { ...decision, label: "contested", evidence: [...decision.evidence, ...loan] }, other, also: found.map((e) => (
    { source: "Pavanar's school", entry: e.headword, says: `${e.meaning}: ${e.origin}`, url: URL })) } : null;
}

/** Whether two meanings have a word in common. */
export function alike(a, b) {
  const other = words(b);
  return [...words(a)].some((w) => other.has(w));
}
