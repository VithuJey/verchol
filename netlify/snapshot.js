// On the website there is no engine: app.js asks this file, which reads the results that
// scripts/build_site.py wrote and keeps decisions through netlify/functions/reviews.mjs.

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
  if (kind === "words") {
    const key = decodeURIComponent(word).normalize("NFC");
    return (await find("words", key)) ?? { word: key, label: "unclear", senses: [], note: "not listed in this form; try it without endings" };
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
