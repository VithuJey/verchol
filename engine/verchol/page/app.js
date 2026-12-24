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

// Labels in the order of the list below a checked text. Tamil words are not underlined or listed.
const GROUPS = [
  ["Foreign and hybrid", ["foreign", "foreign_or_hybrid", "hybrid"]],
  ["Depends on the meaning", ["by_meaning"]],
  ["From another Dravidian language", ["other_dravidian"]],
  ["Unclear", ["unclear"]],
];
const COUNTS = [
  ["foreign or hybrid", GROUPS[0][1]],
  ["depending on the meaning", ["by_meaning"]],
  ["from another Dravidian language", ["other_dravidian"]],
  ["Tamil", ["tamil"]],
  ["unclear", ["unclear"]],
];
const BATCH = 2000;
const PAUSE = 500; // ms without typing before new words are checked
const draft = { title: "", text: "" }; // kept while the page is open

/** A small box beside a word, with where the word comes from. */
function wordBox() {
  const body = h("div", { class: "tip-body" });
  const box = h("div", { class: "tip", popover: "auto", role: "dialog", tabindex: "-1" }, body);
  let current;

  const place = (at) => {
    const edge = 12;
    const gap = 6;
    const width = document.documentElement.clientWidth;
    const left = Math.max(edge, Math.min(at.left, width - box.offsetWidth - edge));
    const below = innerHeight - at.bottom;
    const above = below < box.offsetHeight + gap + edge && at.top > below;
    box.style.left = `${left + scrollX}px`;
    box.style.top = `${(above ? at.top - box.offsetHeight - gap : at.bottom + gap) + scrollY}px`;
  };

  /** at: where the word is on the screen. */
  const open = async (word, r, at) => {
    const mine = current = {};
    const x = scrollX;
    const y = scrollY;
    const fill = (...content) => {
      if (current !== mine || !box.isConnected) return; // another word was opened, or the page was left
      body.replaceChildren(...content);
      place(new DOMRect(at.x + x - scrollX, at.y + y - scrollY, at.width, at.height));
    };
    box.setAttribute("aria-label", word);
    box.showPopover();
    body.scrollTop = 0;
    fill(verdict(r.label, r.language), h("p", { class: "none" }, "Loading."));
    try {
      const { senses } = await call(`origin/words/${encodeURIComponent(word)}`);
      fill(senses.length > 1 && h("p", { class: "tip-verdict" }, verdict(r.label, r.language)) || "", ...senses.map((s) => senseCard(s)));
    } catch (e) {
      fill(h("p", { role: "alert" }, e.message));
    }
  };
  return { box, open, close: () => { current = undefined; box.hidePopover(); } };
}

/** A page to write on: a title and a text. The underlines are drawn on a copy of each that lies behind it. */
function checkText() {
  const known = new Map(); // word -> its label
  const sheet = (key, placeholder) => ({
    key,
    area: h("textarea", { lang: "ta", rows: "1", spellcheck: "false", autocomplete: "off", placeholder, "aria-label": key === "title" ? "Title" : "Text" }),
    copy: h("div", { class: "sheet-copy", lang: "ta", "aria-hidden": "true" }),
    typing: -1, // where a word is being typed: not underlined before it is finished
  });
  const title = sheet("title", "Untitled");
  const body = sheet("text", "Type or paste a Tamil text");
  const sheets = [title, body];
  const status = h("div", { role: "status" });
  const summary = h("summary", {});
  const list = h("div", {});
  const words = h("details", { class: "words", hidden: true }, summary, list);
  const tip = wordBox();
  let timer;
  let busy = false;
  let listed; // what the list shows

  /** The Tamil words of a text: [start, end, word]. */
  const find = (text) => [...text.matchAll(/[\u0B82-\u0BD7][\u0B82-\u0BD7\u200B-\u200D]*/g)].map((m) =>
    // Zero-width joiners inside a word are typing marks, not letters.
    [m.index, m.index + m[0].length, m[0].replace(/[\u200B-\u200D]/g, "").normalize("NFC")]);

  const drawSheet = ({ key, copy, typing }) => {
    const text = draft[key];
    const pieces = [];
    let end = 0;
    for (const [from, to, word] of find(text)) {
      const label = known.get(word)?.label;
      if (!label || label === "tamil" || (from < typing && typing <= to)) continue;
      pieces.push(text.slice(end, from), h("span", { class: `mark ${label}`, "data-word": word }, text.slice(from, to)));
      end = to;
    }
    copy.replaceChildren(...pieces, `${text.slice(end)}\u200B`); // the last line counts even when it is empty
  };

  const drawList = (found) => {
    const times = new Map();
    for (const [, , word] of found) if (known.has(word)) times.set(word, (times.get(word) ?? 0) + 1);
    const now = [...times].join();
    if (now === listed) return;
    listed = now;
    const all = [...times.keys()];
    const having = (labels) => all.filter((w) => labels.includes(known.get(w).label));
    const row = (word) => {
      const r = known.get(word);
      const button = h("button", { onclick: () => {
        tip.open(word, r, button.firstChild.getBoundingClientRect());
        tip.box.focus({ preventScroll: true });
      } },
        h("span", { class: `mark ${r.label}`, lang: "ta" }, word),
        verdict(r.label, r.language),
        h("span", { class: "none" }, [r.source, times.get(word) > 1 && `${number(times.get(word))} times`].filter(Boolean).join(", ")));
      return h("li", {}, button);
    };
    words.hidden = !all.length;
    status.replaceChildren();
    summary.replaceChildren(`${number(all.length)} ${all.length === 1 ? "word" : "different words"}: `,
      COUNTS.map(([name, labels]) => [having(labels).length, name]).filter(([n]) => n > 0)
        .map(([n, name]) => `${number(n)} ${name}`).join(", "));
    list.replaceChildren(...GROUPS.map(([title, labels]) => [title, having(labels)]).filter(([, here]) => here.length > 0)
      .map(([title, here]) => h("section", {}, h("h2", {}, `${title} (${number(here.length)})`), h("ul", { class: "found" }, here.map(row)))));
  };

  const check = async () => {
    clearTimeout(timer);
    for (const s of sheets) s.typing = -1;
    if (busy) return; // looks at the text again when it is done
    busy = true;
    try {
      for (;;) {
        const found = sheets.flatMap((s) => find(draft[s.key]));
        const fresh = [...new Set(found.map(([, , word]) => word))].filter((w) => !known.has(w)).slice(0, BATCH);
        if (!fresh.length) {
          sheets.forEach(drawSheet);
          drawList(found);
          return;
        }
        if (!known.size) status.replaceChildren(h("p", { class: "loading" }, site ? "Loading the dictionaries." : "Reading the dictionaries. The first time takes up to 20 seconds."));
        const labelled = await call("origin/words", { words: fresh });
        for (const word of fresh) {
          const r = labelled[word] ?? { label: "unclear", language: "", source: "" }; // too long for the engine
          r.source ??= r.evidence[0]?.source ?? "";
          if (r.label === "by_meaning") r.language = r.source = ""; // each meaning has its own
          known.set(word, r);
        }
      }
    } catch (e) {
      listed = undefined;
      status.replaceChildren(h("p", { class: "error" }, e.message, h("button", { onclick: check }, "Try again")));
    } finally {
      busy = false;
    }
  };

  // A sheet lies over its copy, so ask which underlined word is below the pointer.
  const under = (e) => document.elementsFromPoint(e.clientX, e.clientY).find((x) => x.parentElement?.className === "sheet-copy");
  let editing = false;
  for (const s of sheets) {
    const { area, key } = s;
    area.addEventListener("input", (e) => {
      draft[key] = area.value;
      tip.close();
      clearTimeout(timer);
      const typed = e.inputType !== "insertFromPaste" && e.inputType !== "insertFromDrop";
      s.typing = typed ? area.selectionStart : -1;
      drawSheet(s); // the words known so far move along at once
      timer = setTimeout(check, typed ? PAUSE : 0);
    });
    area.addEventListener("pointerdown", () => { editing = document.activeElement === area; });
    area.addEventListener("pointermove", (e) => area.classList.toggle("on-word", Boolean(under(e))));
    area.addEventListener("click", (e) => {
      const mark = under(e);
      if (!mark || area.selectionStart !== area.selectionEnd) return;
      if (e.pointerType === "touch" && !editing) area.blur(); // or the keyboard would cover the box
      const lines = [...mark.getClientRects()]; // a long word can be broken over two lines
      const word = mark.dataset.word;
      tip.open(word, known.get(word), lines.find((r) => e.clientY <= r.bottom) ?? lines[0]);
    });
  }
  // Title and text read as one page: Enter and the arrow keys move between them.
  const go = (e, { area }, at) => {
    e.preventDefault();
    area.focus();
    area.setSelectionRange(at, at);
  };
  title.area.addEventListener("keydown", (e) => {
    if (e.isComposing || e.shiftKey) return;
    if (e.key === "Enter" || (e.key === "ArrowDown" && title.area.selectionEnd === draft.title.length)) go(e, body, 0);
  });
  body.area.addEventListener("keydown", (e) => {
    if (e.key === "ArrowUp" && !e.isComposing && !e.shiftKey && body.area.selectionEnd === 0) go(e, title, draft.title.length);
  });

  main.className = "pad";
  main.replaceChildren(
    h("div", { class: "sheet sheet-title" }, title.copy, title.area),
    h("div", { class: "sheet sheet-text" }, body.copy, body.area),
    h("footer", {}, status, words,
      h("p", {}, "Click an underlined word to see where it comes from.", site && " Your text stays in this browser.")),
    tip.box);
  for (const s of sheets) {
    s.area.value = draft[s.key];
    drawSheet(s);
  }
  if (draft.title || draft.text) check();
  body.area.focus();
  return () => {};
}

const FRONT = "#text";
const PAGES = {
  "#roots": () => review("origin/queue", "Nothing is waiting for you."),
  "#grantha": () => review("origin/grantha", "No word with a Grantha letter is waiting for you."),
  "#disagreements": () => review("origin/checks", "The dictionaries have no open disagreements."),
  "#text": checkText,
  "#word": lookUp,
};
let onKey = () => {};

const drawer = document.getElementById("drawer");
const links = [...drawer.querySelectorAll("a")];
document.getElementById("settings").addEventListener("click", () => drawer.showModal());
// The body fills the drawer, so a click on the dialog itself is one beside it.
drawer.addEventListener("click", (e) => { if (e.target === drawer || e.target.closest("a, button")) drawer.close(); });

function route() {
  const page = PAGES[location.hash] ? location.hash : FRONT;
  drawer.close();
  for (const a of links) {
    if (a.hash === page) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  }
  const name = page === FRONT ? "" : links.find((a) => a.hash === page).querySelector("strong").textContent;
  document.getElementById("here").textContent = name;
  document.title = name ? `${name} · வேர்ச்சொல் Verchol` : "வேர்ச்சொல் Verchol";
  onKey = PAGES[page]();
}

addEventListener("hashchange", route);
addEventListener("keydown", (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey || e.repeat || drawer.open || e.target.closest?.("input")) return;
  onKey(e.key.toLowerCase());
});
route();
