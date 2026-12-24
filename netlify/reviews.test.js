import assert from "node:assert/strict";
import { mkdtemp } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, before, test } from "node:test";
import { setEnvironmentContext } from "@netlify/blobs";
import { BlobsServer } from "@netlify/blobs/server";
import reviews from "./functions/reviews.mjs";

let blobs;
before(async () => {
  blobs = new BlobsServer({ directory: await mkdtemp(join(tmpdir(), "verchol-")), token: "t" });
  const { port } = await blobs.start();
  const edgeURL = `http://localhost:${port}`;
  setEnvironmentContext({ edgeURL, uncachedEdgeURL: edgeURL, siteID: "s", token: "t" });
  process.env.VERCHOL_PASSPHRASE = "வேர்";
});
after(() => blobs.stop());

const review = { id: "mtl:1:x", label: "tamil", reason: "r", reviewer: "Test" };
const send = (body, passphrase = "வேர்") => reviews(new Request("https://x/api/reviews", {
  method: "POST", headers: { "x-passphrase": encodeURIComponent(passphrase) }, body: JSON.stringify(body) }));
const get = (query = "", headers = {}) => reviews(new Request(`https://x/api/reviews${query}`, { headers }));

test("nothing is saved without the passphrase, or when none is set", async () => {
  assert.equal((await send(review, "wrong")).status, 401);
  const { VERCHOL_PASSPHRASE } = process.env;
  delete process.env.VERCHOL_PASSPHRASE;
  assert.equal((await send(review, "")).status, 503);
  process.env.VERCHOL_PASSPHRASE = VERCHOL_PASSPHRASE;
  assert.deepEqual(await (await get()).json(), {});
});

test("bad records are refused", async () => {
  for (const bad of [null, {}, { ...review, id: "x" }, { ...review, label: "sanskrit" }, { ...review, reviewer: " " }, { ...review, reason: "r".repeat(1001) }])
    assert.equal((await send(bad)).status, 422);
});

test("decisions are only added, the last one counts, and the full log needs the passphrase", async () => {
  assert.equal((await send(review)).status, 200);
  assert.equal((await send({ ...review, label: "foreign", language: "Urdu", extra: 1 })).status, 200);
  assert.deepEqual(await (await get()).json(), { "mtl:1:x": "foreign" });
  assert.equal((await get("?full")).status, 401);
  const log = await (await get("?full", { "x-passphrase": encodeURIComponent("வேர்") })).json();
  assert.deepEqual(log.map((r) => Object.keys(r)), [["id", "label", "reason", "reviewer", "date"], ["id", "label", "reason", "reviewer", "date", "language"]]);
});

test("a decision saved by someone else in between is kept", async () => {
  const { fetch } = globalThis;
  let between = 0;
  globalThis.fetch = async (url, options) => {
    if (options?.method?.toLowerCase() === "put" && !between++) assert.equal((await send({ ...review, id: "mtl:9:theirs" })).status, 200);
    return fetch(url, options);
  };
  try {
    assert.equal((await send({ ...review, id: "mtl:9:mine" })).status, 200);
  } finally {
    globalThis.fetch = fetch;
  }
  assert.ok(between > 2); // mine, theirs, mine again
  const kept = await (await get()).json();
  assert.ok("mtl:9:theirs" in kept && "mtl:9:mine" in kept);
});
