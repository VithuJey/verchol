// Decisions made on the website, in the format of data/reviews/origin.jsonl. Append-only.
// Anyone can read which items are decided; saving and the full log need the passphrase.
import { createHash, timingSafeEqual } from "node:crypto";
import { getStore } from "@netlify/blobs";

export const config = { path: "/api/reviews" };

const LABELS = ["tamil", "other_dravidian", "foreign", "hybrid", "unclear"]; // unclear withdraws
const LONGEST = { id: 200, reason: 1000, reviewer: 100, language: 100 };
const KEY = "origin";

const answer = (status, body) => Response.json(body, { status, headers: { "cache-control": "no-store" } });

/** null if the passphrase is right, else the refusal. */
function refuse(request) {
  const wanted = (process.env.VERCHOL_PASSPHRASE ?? "").trim();
  if (!wanted) return answer(503, { detail: "Saving is off: VERCHOL_PASSPHRASE is not set in Netlify." });
  let given = "";
  try {
    given = decodeURIComponent(request.headers.get("x-passphrase") ?? "").trim();
  } catch {
    // not encoded as the page does it: wrong
  }
  const digest = (text) => createHash("sha256").update(text).digest();
  return timingSafeEqual(digest(given), digest(wanted)) ? null : answer(401, { detail: "The passphrase is not right." });
}

/** The record to keep, or a string that says what is wrong with it. */
function read(body) {
  const text = Object.fromEntries(Object.keys(LONGEST).map((k) => [k, typeof body?.[k] === "string" ? body[k].trim() : ""]));
  if (!/^(mtl|part|which|word):./.test(text.id)) return "Unknown item.";
  if (!LABELS.includes(body.label)) return "Unknown label.";
  if (!text.reason || !text.reviewer) return "A review needs a reason and a reviewer.";
  const long = Object.keys(LONGEST).find((k) => text[k].length > LONGEST[k]);
  if (long) return `Too long: ${long}.`;
  return {
    id: text.id, label: body.label, reason: text.reason, reviewer: text.reviewer,
    date: new Date().toISOString().slice(0, 10), ...(text.language && { language: text.language }),
  };
}

export default async (request) => {
  const store = getStore({ name: "reviews", consistency: "strong" });
  const load = async () => (await store.getWithMetadata(KEY, { type: "json" })) ?? { data: [], etag: undefined };

  if (request.method === "GET") {
    if (new URL(request.url).searchParams.has("full")) return refuse(request) ?? answer(200, (await load()).data);
    return answer(200, Object.fromEntries((await load()).data.map((r) => [r.id, r.label]))); // the last one counts
  }
  if (request.method !== "POST") return answer(405, { detail: "Use GET or POST." });
  const refusal = refuse(request);
  if (refusal) return refusal;
  const record = read(await request.json().catch(() => null));
  if (typeof record === "string") return answer(422, { detail: record });
  for (let i = 0; i < 5; i += 1) { // again if someone else saved in between
    const { data, etag } = await load();
    const { modified } = await store.setJSON(KEY, [...data, record], etag ? { onlyIfMatch: etag } : { onlyIfNew: true });
    if (modified) return answer(200, record);
  }
  return answer(503, { detail: "Not saved, because others were saving at the same time. Try again." });
};
