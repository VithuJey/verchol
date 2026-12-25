// On the website there is no engine: app.js asks this file, which reads the results that
// scripts/build_site.py wrote and keeps decisions through netlify/functions/reviews.mjs.

import { contest, follow, parse, stem } from "./sorkuvai.js";
import { reader } from "./words.js";

const PASSPHRASE = "verchol-passphrase";
const files = new Map(); // address -> promise of its content
let decided; // item -> label, saved since this snapshot was made or before

async function read(address, options) {
  let response;
  try {
    response = await fetch(address, options);
  } catch {
    throw new Error("The site can't be reached. Check your connection, then try again.");
  }
  if (response.ok) return response.json();
  const detail = await response.json().then((x) => x.detail, () => null);
  throw new Error(detail ?? `The site answered with an error (${response.status}).`);
}

function once(address) {
  if (!files.has(address)) {
    files.set(address, read(address).catch((e) => {
      files.delete(address);
      throw e;
    }));
  }
  return files.get(address);
}

/** The file that holds a key: FNV-1a of its UTF-8 bytes, as in build_site.py. */
function shard(key, count) {
  let hash = 0x811c9dc5;
  for (const byte of new TextEncoder().encode(key)) hash = Math.imul(hash ^ byte, 0x01000193) >>> 0;
  return hash % count;
}

async function find(kind, key) {
  const { [kind]: count } = await once("data/index.json");
  return (await once(`data/${kind}/${shard(key, count)}.json`))[key];
}

let words; // promise of the function that labels any word
const label = () => (words ??= once("data/text.json").then(reader).catch((e) => {
  words = undefined;
  throw e;
}));

const asked = new Map(); // word -> what the Etymological Dictionary's site has just said about it
const contested = new Set(); // words that this made contested

/** Takes in the answers that came after this snapshot was made (D-29). */
async function upToDate(result) {
  const read = await label();
  const senses = result.senses.map((s) => (asked.has(stem(s.headword)) && contest(s, asked.get(stem(s.headword)), (w) => read(w).label)) || s);
  return { ...result, senses, label: senses[0] !== result.senses[0] ? "contested" : result.label };
}

/** One word with all its meanings, as the engine's /origin/words/{word}. */
const lookUp = async (word) => upToDate(await stored(word));

async function stored(word) {
  const listed = await find("words", word);
  if (listed) return listed;
  const result = (await label())(word);
  if (result.stems.length) {
    const senses = await Promise.all(result.stems.map(async ([stem, verb]) =>
      (await find("words", stem)).senses.filter((s) => s.verb === verb || s.id.startsWith("word:"))));
    return { word, label: result.label, senses: senses.flat(), note: "ending removed" };
  }
  const alone = (decision, note) => ({ word, label: result.label, note,
    senses: [{ id: `word:${word}`, headword: word, gloss: "", decision: { label: result.label, language: "", parts: [], check: "", ...decision } }] });
  if (result.dedr) return alone({ evidence: await find("words", result.dedr) }, "matched by spelling only");
  if (result.parts) {
    const found = await Promise.all(result.parts.map(async ([form, label]) =>
      ({ form, label, decision: (await find("words", form)).senses.find((s) => [label, label === "foreign" && "contested"].includes(s.decision.label))?.decision })));
    return alone({
      language: [...new Set(found.map((p) => p.decision?.language).filter(Boolean))].join(", "),
      parts: found.map(({ form, label, decision }) => ({ form, label, language: decision?.language ?? "" })),
      evidence: found.flatMap((p) => p.decision?.evidence ?? []),
    }, "not listed: split into listed words");
  }
  const evidence = result.label === "foreign" ? [{ source: "Spelling", entry: word, says: /[ஜஶஷஸஹ]|க்ஷ/.test(word) ? "Grantha letter" : `no Tamil word begins with ${word.match(/^.[\u0bbe-\u0bcd\u0bd7]?/)[0]}`, url: "" }] : [];
  return alone({ evidence }, "in none of the dictionaries");
}

/** The Tamil Etymological Dictionary: what the repository keeps, else its own site, which allows this. */
async function etymology(word) {
  if (asked.has(word)) return asked.get(word);
  const kept = await find("etymology", word);
  if (kept) return kept;
  asked.set(word, await follow(await ask(word), async (other) => (await find("etymology", other)) ?? ask(other)));
  if ((await lookUp(word)).label === "contested") contested.add(word);
  return asked.get(word);
}

async function ask(word) {
  const answer = await once(`https://sorkuvai.tn.gov.in/api?q=${encodeURIComponent(word)}`).catch(() => ({}));
  if (["Success", "No Result Found", "Invalid Input"].includes(answer.status)) return parse(answer);
  files.delete(`https://sorkuvai.tn.gov.in/api?q=${encodeURIComponent(word)}`);
  throw new Error(answer.status === "Limit Exceeded"
    ? "The dictionary site's daily limit is used up. Try again tomorrow."
    : "The dictionary site did not answer. Try again later.");
}

async function call(path, body) {
  const url = new URL(path, "https://x/");
  const [, kind, word] = url.pathname.slice(1).split("/");
  if (kind === "queue" || kind === "grantha" || kind === "checks") {
    decided ??= await read("api/reviews");
    const items = (await once(`data/${kind}.json`)).filter((x) => (decided[x.id] ?? "unclear") === "unclear");
    return { total: items.length, items: items.slice(0, Number(url.searchParams.get("limit"))) };
  }
  if (kind === "question") {
    const question = await find("questions", url.searchParams.get("id"));
    if (!question) throw new Error("This item is not in the current data.");
    return question;
  }
  if (kind === "etymology") return etymology(body.word);
  if (kind === "words") {
    if (!body) return lookUp(decodeURIComponent(word).normalize("NFC"));
    const labelled = await label();
    return Object.fromEntries(body.words.map((w) => [w, labelled(w)]).map(([w, r]) =>
      [w, contested.has(r.stems[0]?.[0]) ? { ...r, label: "contested" } : r]));
  }
  if (kind === "reviews") {
    const saved = await read("api/reviews", {
      method: "POST",
      headers: { "content-type": "application/json", "x-passphrase": encodeURIComponent(localStorage.getItem(PASSPHRASE) ?? "") },
      body: JSON.stringify(body),
    });
    decided = { ...decided, [saved.id]: saved.label };
    return saved;
  }
  throw new Error(`Not on the website: ${path}`);
}

globalThis.verchol = { call, PASSPHRASE };
