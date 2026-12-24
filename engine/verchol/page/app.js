// The review page. No build step: the engine serves these files as they are.

const LABELS = {
  tamil: "Tamil",
  other_dravidian: "Other Dravidian",
  foreign: "Foreign",
  hybrid: "Hybrid",
  foreign_or_hybrid: "Foreign or hybrid",
  by_meaning: "Depends on the meaning",
  unclear: "Unclear",
};
const ANSWERS = ["tamil", "other_dravidian", "foreign", "hybrid"]; // keys 1 to 4
const PAGE = 50;
const NAME = "verchol-reviewer";
const site = globalThis.verchol; // set by netlify/snapshot.js where there is no engine
const main = document.getElementById("main");

// ---------- helpers ----------

/** h("p", { class: "x", onclick: f }, "text", node). Text is never read as HTML. */
function h(tag, props = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v === undefined || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? "" : v);
  }
  el.append(...children.flat().filter((x) => x !== undefined && x !== null && x !== false && x !== ""));
  return el;
}

async function call(path, body) {
  if (site) return site.call(path, body);
  let response;
  try {
    response = await fetch(path, body && {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch {
    throw new Error("The engine isn't answering. Start it with verchol serve, then try again.");
  }
  if (response.ok) return response.json();
  const detail = await response.json().then((x) => x.detail, () => null);
  throw new Error(typeof detail === "string" ? detail : `The engine answered with an error (${response.status}).`);
}

const number = (n) => n.toLocaleString("en");
/** Without homonym numbers and the hyphen of a verb stem, for large type. */
const bare = (form) => form.replace(/[¹²³⁴⁵⁶⁷⁸⁹⁰]|-$|-(?=மை$)/g, "");

// ---------- pieces ----------

/** The word, each part underlined in the colour of its label. */
function marked(word, decision) {
  const parts = decision?.parts.length ? decision.parts : [{ form: word, label: decision?.label ?? "unclear" }];
  return h("span", { class: "marked" }, parts.map((p) =>
    h("span", { class: `mark ${p.label}`, title: LABELS[p.label], lang: "ta" }, bare(p.form))));
}

function verdict(label, language) {
  return h("span", { class: `verdict ${label}` }, LABELS[label],
    language && h("span", { class: "verdict-language" }, ` ${label === "hybrid" ? "with" : "from"} ${language}`));
}

function sources(evidence) {
  return h("ul", { class: "sources" }, evidence.map((e) => h("li", {},
    e.url
      ? h("a", { href: e.url, target: "_blank", rel: "noreferrer" }, `${e.source} ${e.entry}`)
      : h("strong", {}, `${e.source} ${e.entry}`),
    h("span", { class: "quote" }, e.says))));
}

/** titled: the word is already shown above, with its parts and any disagreement. */
function senseCard({ headword, gloss, decision }, titled) {
  return h("article", { class: "sense" },
    h("h3", { lang: "ta" }, headword),
    h("p", { class: "quote" }, gloss || "No meaning given"),
    verdict(decision.label, decision.language),
    !titled && decision.parts.length > 0 && h("p", { class: "sense-parts" }, marked(headword, decision)),
    sources(decision.evidence),
    !titled && decision.check && h("p", { class: "check" }, `${decision.check}.`));
}

/** What the Etymological Dictionary says: shown if already asked, else a button that asks. */
function etymology(word, entries) {
  const box = h("div", {});
  const show = (list) => box.replaceChildren(...(list.length
    ? list.map((e) => h("article", { class: "sense" },
        h("h3", { lang: "ta" }, e.headword),
        e.meaning && h("p", { class: "quote" }, e.meaning),
        h("p", { class: e.origin ? "quote" : "none" }, e.origin || "No origin given")))
    : [h("p", { class: "none" }, "Not listed.")]));
  if (entries) show(entries);
  else if (site) box.append(h("a", { href: "https://sorkuvai.tn.gov.in/", target: "_blank", rel: "noreferrer" }, "Look it up at sorkuvai.tn.gov.in"));
  else {
    const button = h("button", { class: "plain", onclick: async () => {
      button.disabled = true;
      button.textContent = "Asking";
      try {
        show(await call("origin/etymology", { word }));
      } catch (e) {
        box.replaceChildren(h("p", { class: "none", role: "alert" }, e.message));
      }
    } }, "Ask sorkuvai.tn.gov.in");
    box.append(button);
  }
  return h("section", {},
    h("h2", {}, "Tamil Etymological Dictionary"),
    h("p", { class: "none caution" }, "It derives many loanwords from Tamil roots too, so it does not decide labels."),
    box);
}

function decide(onAnswer, onSkip) {
  const name = h("input", { value: localStorage.getItem(NAME) ?? "", oninput: () => {
    localStorage.setItem(NAME, name.value);
    enable();
  } });
  const passphrase = site && h("input", { type: "password", autocomplete: "current-password", value: localStorage.getItem(site.PASSPHRASE) ?? "",
    oninput: () => localStorage.setItem(site.PASSPHRASE, passphrase.value) });
  const reason = h("input");
  const language = h("input");
  const answer = (label) => {
    if (box.inert || !name.value.trim()) return;
    onAnswer({ label, reviewer: name.value.trim(), language: language.value,
      reason: reason.value.trim() || "Decided from the evidence shown" });
  };
  const buttons = ANSWERS.map((label, i) =>
    h("button", { class: `answer ${label}`, onclick: () => answer(label) }, LABELS[label], h("kbd", {}, String(i + 1))));
  const missing = h("p", { class: "check" }, "Add your name to decide. It is kept with each decision.");
  const enable = () => {
    const ok = Boolean(name.value.trim());
    for (const b of buttons) b.disabled = !ok;
    missing.hidden = ok;
  };
  enable();
  const box = h("section", { class: "decide", "aria-label": "Your decision" },
    h("div", { class: "answers" }, buttons, h("button", { class: "skip", onclick: onSkip }, "Skip ", h("kbd", {}, "S"))),
    h("div", { class: "notes" },
      h("label", {}, "Reason, if you want to add one", reason),
      h("label", {}, "Source language", language),
      h("label", {}, "Your name", name),
      site && h("label", {}, "Passphrase", passphrase)),
    missing);
  return { box, answer };
}

function questionView(q, open) {
  const single = q.id.startsWith("mtl:");
  const own = single ? q.lexicon[0]?.decision : undefined;
  const waits = q.words > 0 && ` ${number(q.words)} other ${q.words === 1 ? "word waits" : "words wait"} for the answer.`;
  return [
    h("h1", { tabindex: "-1" }, marked(q.form, own)),
    h("p", { class: "lead" },
      own?.check ? `${own.check}.` : single ? "Is this word Tamil or foreign?" : "Which word is this, and is it Tamil or foreign?",
      waits),
    q.hint && h("p", { class: "none" }, `${q.hint}.`),
    !single && h("p", { class: "warning" },
      "Your answer applies to every word below. If this part is not the same word in all of them, open those words and decide them one by one."),
    h("div", { class: "evidence" },
      h("section", {}, h("h2", {}, "DEDR"), q.dedr.length ? sources(q.dedr) : h("p", { class: "none" }, "Not listed.")),
      h("section", {}, h("h2", {}, "Madras Tamil Lexicon"),
        q.lexicon.length ? q.lexicon.map((s) => senseCard(s, single)) : h("p", { class: "none" }, "Not listed as a word of its own.")),
      h("section", {}, h("h2", {}, "Wiktionary"), q.wiktionary.length ? sources(q.wiktionary) : h("p", { class: "none" }, "No origin given.")),
      etymology(q.word, q.etymology)),
    q.waiting.length > 0 && h("section", { class: "waiting" },
      h("h2", {}, "Words that use it"),
      h("ul", {}, q.waiting.map((s) => h("li", {}, h("button", { onclick: () => open(s.id) },
        marked(s.headword, s.decision), h("span", { class: "queue-gloss" }, s.gloss))))),
      q.words > q.waiting.length && h("p", { class: "none" }, `And ${number(q.words - q.waiting.length)} more.`)),
  ].filter(Boolean);
}

// ---------- pages ----------

/** Each page returns a function for the keys it handles. */
function review(path, empty) {
  const queue = h("aside", { class: "queue", "aria-label": "List" });
  const status = h("div", { role: "status" });
  const body = h("div", { class: "question-body" }, h("p", { class: "loading" }, site ? "Loading." : "Reading the dictionaries. The first time takes up to 20 seconds."));
  main.className = "review";
  main.replaceChildren(queue, h("div", { class: "question" }, status, body));

  const skipped = new Set();
  let limit = PAGE;
  let list;
  let id;
  let form;

  const fail = (e, retry) => status.replaceChildren(
    h("p", { class: "error" }, e.message, h("button", { onclick: () => { status.replaceChildren(); retry(); } }, "Try again")));

  const drawList = () => {
    const top = queue.scrollTop;
    queue.replaceChildren(
      h("p", { class: "queue-total" }, `${number(list.total)} to decide.`,
        path === "origin/queue" && list.unsettled !== undefined && ` ${number(list.unsettled)} words wait for them.`),
      h("ol", {}, list.items.map((x) => h("li", {},
        h("button", { "aria-current": x.id === id && "true", onclick: () => open(x.id) },
          h("span", { class: "queue-form", lang: "ta" }, x.form),
          x.words !== undefined && h("span", { class: "queue-words" }, String(x.words)),
          h("span", { class: "queue-gloss" }, x.gloss))))),
      ...(list.items.length < list.total
        ? [h("button", { class: "plain more", onclick: () => { limit += PAGE; refresh().catch((e) => fail(e, refresh)); } }, `Show ${PAGE} more`)]
        : []));
    queue.scrollTop = top;
  };

  const refresh = async () => {
    list = await call(`${path}?limit=${limit}`);
    drawList();
  };

  const nextAfter = (from) => {
    const free = (x) => x.id !== id && !skipped.has(x.id);
    return (list.items.slice(Math.max(0, from)).find(free) ?? list.items.find(free))?.id;
  };

  const open = async (next) => {
    id = next;
    drawList();
    if (!id) {
      form = undefined;
      body.replaceChildren(h("p", { class: "loading" }, empty));
      return;
    }
    try {
      const q = await call(`origin/question?id=${encodeURIComponent(next)}`);
      if (id !== next) return; // another word was opened meanwhile
      form = decide((a) => save(q, a), skip);
      body.replaceChildren(...questionView(q, open), form.box);
      body.parentElement.scrollTop = 0;
      body.querySelector("h1").focus();
    } catch (e) {
      fail(e, () => open(next));
    }
  };

  const skip = () => {
    skipped.add(id);
    const next = nextAfter(list.items.findIndex((x) => x.id === id) + 1);
    if (next) open(next);
  };

  const save = async (q, answer) => {
    const { box } = form;
    box.inert = true;
    const at = list.items.findIndex((x) => x.id === q.id);
    const before = list.unsettled;
    let unsettled;
    try {
      ({ unsettled } = await call("origin/reviews", { id: q.id, ...answer }));
    } catch (e) { // not saved: keep what was typed
      box.inert = false;
      fail(e, () => save(q, answer));
      return;
    }
    try {
      const settled = before === undefined ? 0 : before - unsettled;
      status.replaceChildren(h("p", { class: "done" },
        h("span", {}, h("span", { lang: "ta" }, bare(q.form)), ` saved as ${LABELS[answer.label]}`,
          settled > 0 && `, which settled ${number(settled)} ${settled === 1 ? "word" : "words"}`, ".",
          site && q.words > 0 && " The words that wait for it follow at the next update."),
        h("button", { onclick: async (e) => {
          e.target.disabled = true;
          try {
            await call("origin/reviews", { id: q.id, label: "unclear", reason: "Undone", reviewer: answer.reviewer });
            status.replaceChildren();
            await refresh();
            await open(q.id);
          } catch (x) {
            fail(x, () => open(q.id));
          }
        } }, "Undo")));
      await refresh();
      await open(nextAfter(at));
    } catch (e) {
      fail(e, () => open(q.id));
    }
  };

  const start = () => refresh().then(() => open(list.items[0]?.id)).catch((e) => fail(e, start));
  start();
  return (key) => {
    const label = ANSWERS[Number(key) - 1];
    if (label) form?.answer(label);
    else if (key === "s" && id) skip();
  };
}

function lookUp() {
  const input = h("input", { id: "word", lang: "ta", placeholder: "எலிப்பாஷாணம்", autocomplete: "off" });
  const button = h("button", {}, "Look up");
  const out = h("div", { role: "status" });
  const submit = async (e) => {
    e.preventDefault();
    const word = input.value.trim();
    if (!word) return;
    button.disabled = true;
    try {
      const r = await call(`origin/words/${encodeURIComponent(word)}`);
      const only = r.senses.length === 1 ? r.senses[0] : undefined;
      const notes = [only?.decision.check, r.note].filter(Boolean).map((x) => `${x[0].toUpperCase()}${x.slice(1)}.`);
      out.replaceChildren(
        h("h1", {}, marked(only?.headword ?? r.word, only?.decision ?? { label: r.label, parts: [] })),
        h("p", { class: "lead" }, verdict(r.label, only?.decision.language), notes.map((x) => h("span", { class: "note" }, x))),
        h("div", { class: "senses" }, r.senses.map((s) => senseCard(s, Boolean(only)))));
    } catch (x) {
      out.replaceChildren(h("p", { class: "error" }, x.message));
    } finally {
      button.disabled = false;
    }
  };
  main.className = "lookup";
  main.replaceChildren(
    h("form", { onsubmit: submit }, h("label", { for: "word" }, "Tamil word, with or without endings"), h("div", {}, input, button)),
    out);
  input.focus();
  return () => {};
}

// Labels in the order of the list below a checked text. Tamil words are not listed.
const GROUPS = [
  ["Foreign and hybrid", ["foreign", "foreign_or_hybrid", "hybrid"]],
  ["Depends on the meaning", ["by_meaning"]],
  ["From another Dravidian language", ["other_dravidian"]],
  ["Unclear", ["unclear"]],
];
const BATCH = 2000;
let text = ""; // kept while the page is open

function checkText() {
  const area = h("textarea", { id: "text", lang: "ta", rows: "7", oninput: () => { text = area.value; } });
  area.value = text;
  const button = h("button", {}, "Check");
  const status = h("div", { role: "status" });
  const out = h("div", {});

  const row = (word, r, times) => {
    const body = h("div", { class: "senses" });
    const load = async () => {
      if (!box.open || body.childElementCount) return;
      body.replaceChildren(h("p", { class: "none" }, "Loading."));
      try {
        const full = await call(`origin/words/${encodeURIComponent(word)}`);
        body.replaceChildren(...full.senses.map((s) => senseCard(s)));
      } catch (e) {
        body.replaceChildren();
        box.open = false;
        status.replaceChildren(h("p", { class: "error" }, e.message));
      }
    };
    const box = h("details", { class: "found", ontoggle: load }, h("summary", {},
      h("span", { class: `mark ${r.label}`, lang: "ta" }, word),
      verdict(r.label, r.language),
      h("span", { class: "none" }, [r.source, times > 1 && `${number(times)} times`].filter(Boolean).join(", "))), body);
    return box;
  };

  const submit = async (e) => {
    e.preventDefault();
    const pieces = []; // plain text, or [as written, word]
    const times = new Map();
    let end = 0;
    // Zero-width joiners inside a word are typing marks, not letters.
    for (const m of text.matchAll(/[\u0B82-\u0BD7][\u0B82-\u0BD7\u200B-\u200D]*/g)) {
      const word = m[0].replace(/[\u200B-\u200D]/g, "").normalize("NFC");
      pieces.push(text.slice(end, m.index), [m[0], word]);
      end = m.index + m[0].length;
      times.set(word, (times.get(word) ?? 0) + 1);
    }
    pieces.push(text.slice(end));
    if (!times.size) {
      out.replaceChildren();
      status.replaceChildren(h("p", { class: "error" }, "There is no Tamil word in this text."));
      return;
    }
    button.disabled = true;
    status.replaceChildren(h("p", { class: "loading" }, site ? "Checking." : "Checking. The first time takes up to 20 seconds."));
    try {
      const words = [...times.keys()];
      const found = {};
      for (let i = 0; i < words.length; i += BATCH) {
        Object.assign(found, await call("origin/words", { words: words.slice(i, i + BATCH) }));
      }
      for (const r of Object.values(found)) {
        r.source ??= r.evidence[0]?.source ?? "";
        if (r.label === "by_meaning") r.language = r.source = ""; // each meaning has its own
      }
      const rows = new Map();
      const groups = GROUPS.map(([title, labels]) => {
        const here = words.filter((w) => labels.includes(found[w]?.label));
        for (const w of here) rows.set(w, row(w, found[w], times.get(w)));
        return here.length > 0 && h("section", {}, h("h2", {}, `${title} (${number(here.length)})`), here.map((w) => rows.get(w)));
      });
      const count = (labels) => words.filter((w) => labels.includes(found[w]?.label)).length;
      const show = (w) => {
        const box = rows.get(w);
        box.open = true;
        box.scrollIntoView({ block: "center" });
        box.querySelector("summary").focus({ preventScroll: true });
      };
      status.replaceChildren(h("p", { class: "lead" },
        `Different words: ${number(words.length)}. `,
        [["foreign or hybrid", GROUPS[0][1]], ["depending on the meaning", ["by_meaning"]], ["from another Dravidian language", ["other_dravidian"]],
          ["Tamil", ["tamil"]], ["unclear", ["unclear"]]]
          .map(([name, labels]) => [count(labels), name]).filter(([n]) => n > 0).map(([n, name]) => `${number(n)} ${name}`).join(", "), "."));
      out.replaceChildren(
        h("p", { class: "text", lang: "ta" }, pieces.map((p) => (typeof p === "string" ? p
          : rows.has(p[1]) ? h("span", { class: `mark ${found[p[1]].label}`, title: LABELS[found[p[1]].label], onclick: () => show(p[1]) }, p[0]) : p[0]))),
        ...groups.filter(Boolean));
    } catch (x) {
      out.replaceChildren();
      status.replaceChildren(h("p", { class: "error" }, x.message));
    } finally {
      button.disabled = false;
    }
  };

  main.className = "lookup";
  main.replaceChildren(
    h("form", { onsubmit: submit }, h("label", { for: "text" }, "Paste a Tamil text to see its loanwords"), area,
      h("div", { class: "send" }, button, site && h("span", { class: "none" }, "Your text stays in this browser."))),
    status, out);
  area.focus();
  return () => {};
}

const PAGES = {
  "#roots": () => review("origin/queue", "Nothing is waiting for you."),
  "#grantha": () => review("origin/grantha", "No word with a Grantha letter is waiting for you."),
  "#disagreements": () => review("origin/checks", "The dictionaries have no open disagreements."),
  "#text": checkText,
  "#word": lookUp,
};
let onKey = () => {};

function route() {
  const page = PAGES[location.hash] ? location.hash : "#roots";
  for (const a of document.querySelectorAll(".nav a")) {
    if (a.hash === page) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  }
  onKey = PAGES[page]();
}

addEventListener("hashchange", route);
addEventListener("keydown", (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey || e.repeat || e.target.closest?.("input")) return;
  onKey(e.key.toLowerCase());
});
route();
