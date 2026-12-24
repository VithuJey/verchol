// The review page. No build step: the engine serves these files as they are.

import { alike, stem, view } from "./sorkuvai.js";

const LABELS = {
  tamil: "Tamil",
  other_dravidian: "Other Dravidian",
  foreign: "Foreign",
  hybrid: "Hybrid",
  foreign_or_hybrid: "Foreign, fully or partly",
  contested: "Contested",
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

/** The word, each part marked by its label. */
function marked(word, decision) {
  const parts = decision?.parts.length ? decision.parts : [{ form: word, label: decision?.label ?? "unclear" }];
  return h("span", { class: "marked" }, parts.map((p) =>
    h("span", { class: `mark ${p.label}`, title: LABELS[p.label], lang: "ta" }, bare(p.form))));
}

function verdict(label, language) {
  return h("span", { class: `verdict ${label}` }, LABELS[label],
    language && label !== "contested" && h("span", { class: "verdict-language" }, ` ${label === "hybrid" ? "with" : "from"} ${language}`));
}

function sources(evidence) {
  return h("ul", { class: "sources" }, evidence.map((e) => h("li", {},
    e.url
      ? h("a", { href: e.url, target: "_blank", rel: "noreferrer" }, `${e.source} ${e.entry}`)
      : h("strong", {}, `${e.source} ${e.entry}`),
    h("span", { class: "quote" }, e.says))));
}

/** The two sides of a contested word, each with its sources (D-29). */
function sides({ evidence, language }, also) {
  return h("div", { class: "sides" },
    h("div", {}, verdict("foreign", language), sources(evidence)),
    h("div", {}, verdict("tamil"), sources(also)));
}

/** titled: the word is already shown above, with its parts and any disagreement. */
function senseCard({ headword, gloss, decision, also = [], other = [] }, titled) {
  return h("article", { class: "sense" },
    h("h3", { lang: "ta" }, headword),
    h("p", { class: "quote" }, gloss || "No meaning given"),
    verdict(decision.label, decision.language),
    !titled && decision.parts.length > 0 && h("p", { class: "sense-parts" }, marked(headword, decision)),
    decision.label === "contested" ? sides(decision, also) : sources(decision.evidence),
    !titled && decision.check && h("p", { class: "check" }, `${decision.check}.`),
    (decision.label === "contested" ? other : also).length > 0 && [h("p", { class: "check" }, "Another source, which did not decide:"),
      sources(decision.label === "contested" ? other : also)]);
}

const VIEWS = { tamil: ["tamil", "Tamil"], lent: ["tamil", "Tamil, and lent to Sanskrit"], loan: ["foreign", "A loan too"] };
const raised = (form) => form.replace(/\d/g, (d) => "⁰¹²³⁴⁵⁶⁷⁸⁹"[d]);

/** One entry of the Etymological Dictionary. */
function schoolEntry({ headword, meaning, origin }) {
  const [label, says] = VIEWS[view(origin)] ?? [];
  return h("article", { class: "sense" },
    h("h3", { lang: "ta" }, raised(headword)),
    meaning && h("p", { class: "quote" }, meaning),
    says && h("span", { class: `verdict ${label}` }, says),
    h("p", { class: origin ? "quote" : "none" }, origin || "No origin given"));
}

/** What Pavanar's school says about a word from Sanskrit, the entries with the same meaning first. */
function school(word, glosses) {
  const line = h("p", { class: "tip-verdict", hidden: true });
  const box = h("section", { class: "school" }, h("h2", {}, "Pavanar's school"), h("p", { class: "none caution" }, "In the ",
    h("a", { href: "https://sorkuvai.tn.gov.in/", target: "_blank", rel: "noreferrer" }, "Tamil Etymological Dictionary")));
  const waiting = h("p", { class: "none", role: "status" }, `Looking up ${word}.`);
  box.append(waiting);
  const load = async () => {
    try {
      const entries = await call("origin/etymology", { word });
      const same = entries.filter((e) => glosses.some((g) => alike(g, e.meaning)));
      const shown = same.length ? same : entries.filter((e) => e.origin);
      const rest = entries.filter((e) => !shown.includes(e));
      const more = rest.length > 0 && h("button", { class: "plain", onclick: () => more.replaceWith(...rest.map(schoolEntry)) },
        `Show ${rest.length} other ${rest.length > 1 ? "meanings" : "meaning"}`);
      const views = [...new Set(shown.map((e) => view(e.origin)).filter(Boolean))];
      if (views.length) {
        const [label, says] = views.length > 1 ? ["by_meaning", LABELS.by_meaning] : VIEWS[views[0]];
        line.append(h("button", { class: "school-link", onclick: () => box.scrollIntoView({ block: "start" }) }, "Pavanar's school"), ": ",
          h("span", { class: `verdict ${label}` }, says));
        line.hidden = false;
      }
      waiting.replaceWith(...[
        !entries.length && h("p", { class: "none" }, `Its dictionary has no entry for ${word} online.`),
        entries.length > 0 && glosses.length > 0 && !same.length && h("p", { class: "none" }, "Listed, but not clearly with this meaning."),
        ...shown.map(schoolEntry), more,
      ].filter(Boolean));
    } catch (e) {
      waiting.textContent = e.message;
    }
  };
  return { line, box, load };
}

/** The Sanskrit words behind a word, with their meanings: of a hybrid only the parts from Sanskrit. */
function fromSanskrit(senses) {
  const found = new Map();
  for (const { headword, gloss, decision } of senses) {
    if (!["foreign", "hybrid", "foreign_or_hybrid", "contested"].includes(decision.label) || !decision.language.includes("Sanskrit")) continue;
    const parts = decision.label === "hybrid" ? decision.parts.filter((p) => p.language.includes("Sanskrit") && /^[\u0b82-\u0bd7]/.test(p.form)) : [];
    for (const form of parts.length ? parts.map((p) => p.form) : [headword]) {
      const word = stem(form);
      if (word) found.set(word, [...(found.get(word) ?? []), ...(parts.length ? [] : [gloss])]);
    }
  }
  return [...found];
}

/** What the Etymological Dictionary says: shown if already asked, else a button that asks. */
function etymology(word, entries) {
  const box = h("div", {});
  const show = (list) => box.replaceChildren(...(list.length ? list.map(schoolEntry) : [h("p", { class: "none" }, "Not listed.")]));
  if (entries) show(entries);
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
    h("h2", {}, "Tamil Etymological Dictionary, Pavanar's school"),
    h("p", { class: "none caution" }, "It derives many loanwords from Tamil roots too, so a loan that it calls Tamil is marked as contested."),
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

const BATCH = 2000;
const PAUSE = 500; // ms without typing before new words are checked
const draft = { title: "", text: "" }; // kept while the page is open

/** The share of each label in percent, adding up to 100. */
function shares(labels) {
  const parts = Object.keys(LABELS).map((label) => {
    const exact = (100 * labels.filter((x) => x === label).length) / labels.length;
    return { label, exact, percent: Math.floor(exact) };
  }).filter((x) => x.exact > 0);
  let left = 100 - parts.reduce((sum, x) => sum + x.percent, 0);
  for (const x of parts.toSorted((a, b) => (b.exact % 1) - (a.exact % 1))) if (left-- > 0) x.percent += 1;
  return parts;
}

/** A small box beside a word, with where the word comes from. onChange(): when looking a word
 *  up has made it contested. */
function wordBox(onChange) {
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
    const settle = () => {
      if (current === mine) place(new DOMRect(at.x + x - scrollX, at.y + y - scrollY, at.width, at.height));
    };
    const fill = (...content) => {
      if (current !== mine || !box.isConnected) return; // another word was opened, or the page was left
      body.replaceChildren(...content);
      settle();
    };
    box.setAttribute("aria-label", word);
    if (!box.matches(":popover-open")) box.showPopover();
    body.scrollTop = 0;
    fill(verdict(r.label, r.language), h("p", { class: "none" }, "Loading."));
    try {
      const { senses } = await call(`origin/words/${encodeURIComponent(word)}`);
      const schools = fromSanskrit(senses).map(([form, glosses]) => school(form, glosses));
      fill((senses.length > 1 || schools.length > 0) && h("p", { class: "tip-verdict" }, verdict(r.label, r.language)) || "", ...(r.label === "contested" ? [] : schools.map((s) => s.line)), ...senses.map((s) => senseCard(s)),
        ...schools.map((s) => s.box));
      await Promise.all(schools.map((s) => s.load().then(settle)));
      if (!schools.length || r.label === "contested") return;
      const now = (await call("origin/words", { words: [word] }))[word];
      if (now?.label !== "contested") return;
      onChange();
      if (current === mine) await open(word, now, new DOMRect(at.x + x - scrollX, at.y + y - scrollY, at.width, at.height));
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
    area: h("textarea", { lang: "ta", rows: "1", spellcheck: "false", autocomplete: "off", placeholder, "aria-label": key === "title" ? "Title" : "Text", "aria-keyshortcuts": "Control+Enter" }),
    copy: h("div", { class: "sheet-copy", lang: "ta", "aria-hidden": "true" }),
    typing: -1, // where a word is being typed: not marked before it is finished
  });
  const title = sheet("title", "Untitled");
  const body = sheet("text", "Type or paste a Tamil text");
  const sheets = [title, body];
  const status = h("div", { role: "status" });
  const types = h("p", { class: "types" });
  const tip = wordBox(() => {
    known.clear(); // its other forms change with it
    check();
  });
  let timer;
  let busy = false;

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

  /** Every word counts as often as it is used. The names are marked like the words, so this is also the key.
   *  Whether a loan is one fully or only partly is said in the word's own box. */
  const drawTypes = (found) => types.replaceChildren(...shares(found.map(([, , word]) => known.get(word).label)
    .map((label) => (label === "foreign_or_hybrid" ? "foreign" : label))).map(({ label, percent }) =>
    h("span", {}, h("strong", {}, percent ? `${percent}%` : "<1%"), " ", h("span", { class: `mark ${label}` }, LABELS[label]))));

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
          status.replaceChildren();
          drawTypes(found);
          return;
        }
        if (!known.size) status.replaceChildren(h("p", { class: "loading" }, site ? "Loading the dictionaries." : "Reading the dictionaries. The first time takes up to 20 seconds."));
        const labelled = await call("origin/words", { words: fresh });
        for (const word of fresh) {
          const r = labelled[word] ?? { label: "unclear", language: "" }; // too long for the engine
          if (r.label === "by_meaning" || r.label === "contested") r.language = ""; // each meaning has its own
          known.set(word, r);
        }
      }
    } catch (e) {
      status.replaceChildren(h("p", { class: "error" }, e.message, h("button", { onclick: check }, "Try again")));
    } finally {
      busy = false;
    }
  };

  // A sheet lies over its copy, so ask which marked word is below the pointer.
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
    area.addEventListener("keydown", (e) => { // the same without a mouse: the word at the cursor
      if (e.key !== "Enter" || !(e.ctrlKey || e.metaKey)) return;
      e.preventDefault();
      let end = 0;
      const mark = [...s.copy.childNodes].find((x) => (end += x.textContent.length) >= area.selectionStart
        && x.nodeType === Node.ELEMENT_NODE);
      if (!mark || end - mark.textContent.length > area.selectionStart) return;
      tip.open(mark.dataset.word, known.get(mark.dataset.word), mark.getClientRects()[0]);
      tip.box.focus({ preventScroll: true });
    });
  }
  // Title and text read as one page: Enter and the arrow keys move between them.
  const go = (e, { area }, at) => {
    e.preventDefault();
    area.focus();
    area.setSelectionRange(at, at);
  };
  title.area.addEventListener("keydown", (e) => {
    if (e.isComposing || e.shiftKey || e.ctrlKey || e.metaKey) return;
    if (e.key === "Enter" || (e.key === "ArrowDown" && title.area.selectionEnd === draft.title.length)) go(e, body, 0);
  });
  body.area.addEventListener("keydown", (e) => {
    if (e.key === "ArrowUp" && !e.isComposing && !e.shiftKey && body.area.selectionEnd === 0) go(e, title, draft.title.length);
  });

  main.className = "pad";
  main.replaceChildren(
    h("div", { class: "sheet sheet-title" }, title.copy, title.area),
    h("div", { class: "sheet sheet-text" }, body.copy, body.area),
    h("footer", {}, status, types,
      h("p", {}, "Click a marked word to see where it comes from.", site && " Your text stays in this browser. Only a Sanskrit word that you click is looked up at sorkuvai.tn.gov.in.")),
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
};
let onKey = () => {};

const menu = document.getElementById("menu");
const links = [...menu.querySelectorAll("a")];
menu.addEventListener("click", (e) => { if (e.target.closest("a")) menu.hidePopover(); });

function route() {
  const page = PAGES[location.hash] ? location.hash : FRONT;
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
  if (e.ctrlKey || e.metaKey || e.altKey || e.repeat || menu.matches(":popover-open") || e.target.closest?.("input")) return;
  onKey(e.key.toLowerCase());
});
route();
