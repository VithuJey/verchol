// Runs on each click of the toolbar button: marks the page, or takes the marks away again.
(() => {
  if (globalThis.verchol) {
    globalThis.verchol.stop();
    return;
  }

  // Tamil and unclear words stay unmarked.
  const MARKED = {
    foreign: "Foreign",
    hybrid: "Hybrid",
    foreign_or_hybrid: "Foreign or hybrid",
    other_dravidian: "From another Dravidian language",
    contested: "Contested",
    by_meaning: "Depends on the meaning",
  };
  const PART = {
    tamil: "Tamil",
    foreign: "foreign",
    hybrid: "hybrid",
    foreign_or_hybrid: "foreign or hybrid",
    other_dravidian: "other Dravidian",
    contested: "contested",
    unclear: "unclear",
  };
  const BATCH = 2000;
  const found = new Map(); // text node -> [{ start, end, word }]
  let results = {};
  let stopped = false;

  const host = document.createElement("div");
  host.style.cssText = "all: initial; position: fixed; z-index: 2147483647; inset: 0 auto auto 0; pointer-events: none;";
  const root = host.attachShadow({ mode: "closed" });
  root.innerHTML = `<style>
    div { position: fixed; max-width: min(26rem, 90vw); padding: 10px 14px; border-radius: 4px; background: #16211d;
          color: #fff; font: 14px/1.5 system-ui, "Noto Sans Tamil", sans-serif; overflow-wrap: anywhere; }
    div[hidden] { display: none; }
    p { margin: 0; } p + p { margin-top: 6px; }
    .word { font-size: 18px; } .soft { color: #c3d0ca; }
  </style><div role="tooltip" hidden></div>`;
  const tip = root.querySelector("div");
  document.documentElement.append(host);

  const line = (text, className = "") => {
    const p = document.createElement("p");
    p.textContent = text; // never HTML: this text comes from outside the extension
    p.className = className;
    return p;
  };

  const place = (x, y) => {
    tip.hidden = false;
    const { width, height } = tip.getBoundingClientRect();
    tip.style.left = `${Math.max(8, Math.min(x, innerWidth - width - 8))}px`;
    tip.style.top = `${y + 22 + height > innerHeight ? Math.max(8, y - height - 14) : y + 22}px`;
  };

  const describe = (r) => {
    if (r.label === "by_meaning") {
      const shown = r.meanings.slice(0, 5).map((m) => {
        const origin = `${PART[m.label]}${m.language ? ` from ${m.language}` : ""}${m.source ? ` (${m.source})` : ""}`;
        return line(`${m.gloss || m.headword}: ${origin}`);
      });
      const more = r.meanings.length - shown.length;
      return [line(r.headword, "word"), line(MARKED[r.label], "soft"), ...shown, ...(more > 0 ? [line(`And ${more} more.`, "soft")] : [])];
    }
    if (r.label === "contested") {
      const side = (says, list) => [line(says), ...list.map((e) => line(`${e.source} ${e.entry}: ${e.says}`, "soft"))];
      return [line(r.headword, "word"), line(MARKED[r.label], "soft"), ...(r.gloss ? [line(r.gloss, "soft")] : []),
        ...side(`Foreign${r.language ? ` from ${r.language}` : ""}`, r.evidence), ...side("Tamil", r.tamil)];
    }
    const language = r.language ? ` ${r.label === "hybrid" ? "with" : "from"} ${r.language}` : "";
    const lines = [line(r.headword, "word"), line(MARKED[r.label] + language)];
    if (r.gloss) lines.push(line(r.gloss, "soft"));
    if (r.parts.length) {
      lines.push(line(r.parts.map((p) => `${p.form} (${PART[p.label]})`).join(" + ")));
    }
    for (const e of r.evidence.slice(0, 4)) lines.push(line(`${e.source} ${e.entry}: ${e.says}`, "soft"));
    if (r.note) lines.push(line(`${r.note[0].toUpperCase()}${r.note.slice(1)}.`, "soft"));
    return lines;
  };

  const wordAt = (x, y) => {
    const at = document.caretPositionFromPoint(x, y);
    const hit = at && found.get(at.offsetNode)?.find((w) => at.offset >= w.start && at.offset <= w.end);
    if (!hit || !MARKED[results[hit.word]?.label]) return null;
    const range = new Range();
    try {
      range.setStart(at.offsetNode, hit.start);
      range.setEnd(at.offsetNode, hit.end);
    } catch {
      return null; // the page has changed this text since
    }
    // The caret snaps to the nearest text, so check that the pointer is really on the word.
    const on = [...range.getClientRects()].some((b) => x >= b.left && x <= b.right && y >= b.top - 2 && y <= b.bottom + 6);
    return on ? results[hit.word] : null;
  };

  let shown = null;
  let frame = 0;
  const onMove = (e) => {
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => {
      const r = wordAt(e.clientX, e.clientY);
      if (r !== shown) tip.replaceChildren(...(r ? describe(r) : []));
      shown = r;
      if (r) place(e.clientX, e.clientY);
      else tip.hidden = true;
    });
  };
  const onScroll = () => { tip.hidden = true; shown = null; };

  const badge = (text) => chrome.runtime.sendMessage({ type: "badge", text });
  const stop = () => {
    stopped = true;
    cancelAnimationFrame(frame);
    removeEventListener("mousemove", onMove);
    removeEventListener("scroll", onScroll, true);
    for (const label of Object.keys(MARKED)) CSS.highlights.delete(`verchol-${label}`);
    host.remove();
    badge("");
    delete globalThis.verchol;
  };
  globalThis.verchol = { stop };

  const collect = () => {
    const words = new Set();
    const skip = "script, style, noscript, textarea, input, select, [contenteditable]";
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      if (node.parentElement?.closest(skip)) continue;
      const here = [];
      // Zero-width joiners inside a word are typing marks, not letters.
      for (const m of node.data.matchAll(/[\u0B82-\u0BD7][\u0B82-\u0BD7\u200B-\u200D]*/g)) {
        const word = m[0].replace(/[\u200B-\u200D]/g, "").normalize("NFC");
        here.push({ start: m.index, end: m.index + m[0].length, word });
        words.add(word);
      }
      if (here.length) found.set(node, here);
    }
    return [...words];
  };

  const run = async () => {
    badge("…");
    const words = collect();
    for (let i = 0; i < words.length; i += BATCH) {
      const answer = await chrome.runtime.sendMessage({ type: "words", words: words.slice(i, i + BATCH) });
      if (stopped) return;
      if (!answer || answer.error) {
        tip.replaceChildren(line(answer?.error ?? "The Verchol engine did not answer."));
        place(innerWidth, 0);
        badge("!");
        setTimeout(() => !stopped && stop(), 6000);
        return;
      }
      results = { ...results, ...answer.results };
    }
    const marks = Object.fromEntries(Object.keys(MARKED).map((label) => [label, new Highlight()]));
    let count = 0;
    for (const [node, here] of found) {
      for (const { start, end, word } of here) {
        const mark = marks[results[word]?.label];
        if (!mark || end > node.length) continue;
        const range = new Range();
        range.setStart(node, start);
        range.setEnd(node, end);
        mark.add(range);
        count += 1;
      }
    }
    for (const [label, mark] of Object.entries(marks)) CSS.highlights.set(`verchol-${label}`, mark);
    addEventListener("mousemove", onMove, { passive: true });
    addEventListener("scroll", onScroll, { capture: true, passive: true });
    badge(count > 999 ? "999+" : String(count));
  };
  run();
})();
