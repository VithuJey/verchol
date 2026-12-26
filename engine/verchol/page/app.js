// The review page. No build step: the engine serves these files as they are.

import { chain, means, page as schoolPage, stem, view } from "./sorkuvai.js";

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
/** Verbs in ஆ that are not built with ஆகு "become". */
const NOT_BECOME = /^(?:கைவா|மடவா|கடா|பா|சா|துழா|வினா|முகஞ்சா|கண்சா)$/;
/** A verb as it is said, not as the Lexicon prints it: இரு¹-த்தல் is இரு¹, உருவா-தல் is உருவாகு (D-33). */
function spoken(headword) {
  if (!/-\s*(?:த்)?தல்/.test(headword)) return headword;
  const form = headword.replace(/\([^)]*\)|\[[^\]]*\]|[\s¹²³⁴⁵⁶⁷⁸⁹⁰]/g, "").replace(/-.*/, "");
  const become = /ா[¹²³⁴⁵⁶⁷⁸⁹⁰]*-தல்$|^ஆ[¹²³⁴⁵⁶⁷⁸⁹⁰]*-தல்$/.test(headword) && !NOT_BECOME.test(form);
  return form + (become ? "கு" : "") + (headword.match(/[¹²³⁴⁵⁶⁷⁸⁹⁰]+/)?.[0] ?? "");
}

// ---------- pieces ----------

/** The word, each part marked by its label. */
function marked(word, decision) {
  const parts = decision?.parts.length ? decision.parts : [{ form: word, label: decision?.label ?? "unclear" }];
  return h("span", { class: "marked" }, parts.map((p) =>
    h("span", { class: `mark ${p.label}`, title: LABELS[p.label], lang: "ta" }, bare(p.form))));
}

/** What a word is built from, each part with its meaning. */
function built(headword, { parts }) {
  const last = (p, i) => i === parts.length - 1 && /-\s*(?:த்)?தல்/.test(headword) && bare(p.form) === "ஆ";
  return h("div", { class: "built" }, parts.flatMap((p, i) => [i > 0 && h("span", { class: "plus" }, "+"),
    h("span", { class: "piece" }, h("span", { class: `mark ${p.label}`, title: LABELS[p.label], lang: "ta" }, last(p, i) ? "ஆகு" : bare(p.form)),
      p.gloss && h("span", { class: "piece-gloss" }, p.gloss))]));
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

/** The label of a contested word but for Sorkuvai: hybrid, if a part of it is Tamil anyway (D-35). */
const before = ({ parts }) => (parts.some((p) => ["tamil", "other_dravidian"].includes(p.label)) ? "hybrid" : "foreign");

/** The two sides of a contested word, each with its sources (D-29). */
function sides({ evidence, language, parts }, also) {
  return h("div", { class: "sides" },
    h("div", {}, verdict(before({ parts }), language), sources(evidence)),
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
const raised = (form) => form.replace(/(?<=[\u0b80-\u0bff]\d*)\d/g, (d) => "⁰¹²³⁴⁵⁶⁷⁸⁹"[d]);

/** One entry of the Etymological Dictionary. */
function schoolEntry({ headword, meaning, origin, see }) {
  const [label, says] = VIEWS[view(origin)] ?? [];
  return h("article", { class: "sense" },
    h("h3", { lang: "ta" }, raised(headword)),
    see && h("p", { class: "none" }, "See ", h("span", { lang: "ta" }, raised(see))),
    meaning && h("p", { class: "quote" }, meaning),
    says && h("span", { class: `verdict ${label}` }, says),
    h("p", { class: origin ? "quote" : "none" }, origin || "No origin given"));
}

/** The words from Sanskrit behind a word, with their meanings: of a hybrid the whole and its parts from Sanskrit. */
function fromSanskrit(senses) {
  const found = new Map();
  for (const { headword, gloss, decision } of senses) {
    if (!["foreign", "hybrid", "foreign_or_hybrid", "contested"].includes(decision.label) || !decision.language.includes("Sanskrit")) continue;
    const whole = stem(headword);
    if (whole) found.set(whole, [...(found.get(whole) ?? []), gloss]);
    if (before(decision) !== "hybrid") continue;
    for (const { form, language } of decision.parts) {
      const word = language.includes("Sanskrit") && stem(form);
      if (word && !found.has(word)) found.set(word, []);
    }
  }
  return [...found];
}

// ---------- one word: the box in the notepad, and the page with the full explanation (D-32) ----------

const SCHOOL = "Sorkuvai"; // SOURCE in sorkuvai.py
/** A meaning without the "See" at its end, whose target is not kept. */
const said = (gloss) => gloss?.replace(/[.;,\s]*\bSee$/, "") || "No meaning given";
/** The meaning to show first, and the others that the entry prints. */
function meanings({ gloss, more = "", usual }) {
  const all = [said(gloss), ...more.split("; ").map((x) => x.replace(/^\d+\.\s*/, "").replace(/[.;,\s]*\b(?:See|q\.v\.?)$/, "").trim()).filter(Boolean)];
  const first = all.includes(usual) ? usual : all[0];
  return [first, all.filter((x) => x !== first)];
}
const alsoMeans = (sense, most = Infinity) => {
  const rest = meanings(sense)[1];
  return rest.length > 0 && h("p", { class: "none" }, `Also: ${rest.slice(0, most).join("; ")}${rest.length > most ? "; …" : ""}`);
};
const LOAN = /(?:borrowed|derived|inherited|from)[^.]*(?:Sanskrit|Pali|Prakrit)|: (?:Sanskrit|Pali|Prakrit) /i;
const out = { target: "_blank", rel: "noreferrer" };

/** The steps of a derivation, in the order in which it is said to have happened. */
function path(steps) {
  return h("p", { class: "path" }, steps.flatMap((x, i) => [i > 0 && h("span", { class: "step", "aria-label": "became" }, "→"), h("span", {}, raised(x))]));
}

/** What a source says, taken apart: the steps from the first form to the word, as far as they are printed. */
function claim(e, headword) {
  if (e.source === SCHOOL) {
    const at = e.says.indexOf(": ");
    const origin = e.says.slice(at + 2);
    return { ...e, meaning: e.says.slice(0, at), origin, steps: chain(origin, stem(e.entry)), under: stem(e.entry) !== stem(headword) && raised(e.entry) };
  }
  const form = e.says.match(/^from (?:\p{Lu}[\p{L}-]*\s)+(.+)$/u)?.[1];
  const word = bare(spoken(headword));
  const cause = form && word === `${bare(form)}க்கு` && bare(form).endsWith("ா"); // உருவாக்கு, from உருவா-, which is உருவாகு
  return { ...e, steps: form ? [cause ? `${bare(form)}கு` : bare(form), word] : [] };
}

/** The sides of a word: who calls it what. */
function sidesOf({ headword, decision, also = [], other = [] }) {
  const { label, language, evidence } = decision;
  const claims = (list) => list.map((e) => claim(e, headword));
  if (label === "contested") {
    const loan = other.filter((e) => LOAN.test(e.says));
    const none = other.filter((e) => !loan.includes(e));
    const label = before(decision);
    return [{ label, language, claims: claims([...evidence, ...loan]), parts: label === "hybrid" ? decision : undefined }, { label: "tamil", claims: claims(also) },
      ...(none.length ? [{ claims: claims(none) }] : [])];
  }
  const agrees = (e) => ["foreign", "hybrid", "foreign_or_hybrid"].includes(label) && LOAN.test(e.says);
  const apart = also.filter((e) => !agrees(e));
  return [{ label, language, claims: claims([...evidence, ...also.filter(agrees)]), parts: decision.parts.length ? decision : undefined },
    ...(apart.length ? [{ claims: claims(apart) }] : [])];
}

const sideTitle = ({ label, language }) => (label ? verdict(label, language) : h("span", { class: "none" }, "Takes no side"));
const link = (e, text = e.source) => (e.url ? h("a", { href: e.url, ...out }, text) : text);

/** One side in the box: its derivation, then its sources by name. */
function sideCard(side, headword) {
  const { claims, parts, label } = side;
  const steps = claims.find((c) => c.steps.length)?.steps;
  const names = [...new Map(claims.map((c) => [c.source, c])).values()];
  const under = claims.find((c) => c.under);
  return h("section", { class: `side ${label ?? ""}` },
    (label !== "unclear" || names.length > 0) && h("h3", {}, sideTitle(side)),
    parts ? built(headword, parts) : steps ? path(steps) : claims[0] && h("p", { class: "quote brief" }, claims[0].origin ?? claims[0].says),
    names.length ? h("p", { class: "who" }, names.flatMap((c, i) => [i > 0 && ", ", link(c)]), under && [", under ", h("span", { lang: "ta" }, under.under), ` “${under.meaning}”`])
      : h("p", { class: "who" }, "No source gives its origin."));
}

/** What the school says where it does not make a word contested. entries: undefined while it is being asked, or an error. */
function schoolLine(form, glosses, entries) {
  const line = (...text) => h("p", { class: "school-line" }, h("a", { href: schoolPage(form), ...out }, SCHOOL), ...text);
  if (!entries) return line(` is being asked about ${form}.`);
  if (entries instanceof Error) return line(`: ${entries.message}`);
  if (!entries.length) return line(` has no entry for ${form} online.`);
  const same = glosses.length ? entries.filter((e) => glosses.some((g) => means(e, g))) : entries;
  if (!same.length) return line(` lists ${form}, but not with this meaning.`);
  const told = same.find((e) => view(e.origin));
  if (!told) return line(` lists ${form} without an origin that can be read.`);
  const steps = chain(told.origin, stem(told.headword));
  return h("div", {}, line(view(told.origin) === "loan" ? " calls it a loan too:" : ` on ${form}:`),
    steps.length ? path(steps) : h("p", { class: "quote brief" }, told.origin));
}

/** Everything there is on a word. The first answer comes at once, the second when the school was asked too. */
async function* facts(word) {
  const ask = () => call(`origin/words/${encodeURIComponent(word)}`);
  const first = await ask();
  const forms = fromSanskrit(first.senses);
  if (!forms.length) {
    yield { ...first, schools: [] };
    return;
  }
  yield { ...first, schools: forms.map(([form, glosses]) => ({ form, glosses })) };
  const schools = await Promise.all(forms.map(async ([form, glosses]) =>
    ({ form, glosses, entries: await call("origin/etymology", { word: form }).catch((e) => e) })));
  yield { ...await ask(), schools }; // the answer can have made it contested
}

/** The meaning that the label rests on, and the others. */
function mainSense({ senses, label }) {
  const main = senses.find((s) => s.decision.label === label) ?? senses[0];
  return [main, senses.filter((s) => s !== main)];
}

const formOf = (word, { note, senses }) => note === "ending removed" && bare(spoken(senses[0].headword)) !== word
  && h("p", { class: "none" }, h("span", { lang: "ta" }, word), " is a form of ", h("span", { lang: "ta" }, bare(spoken(senses[0].headword))), ".");

function meaningRow(sense) {
  const { headword, decision } = sense;
  return h("li", {}, h("span", { class: "row-form", lang: "ta" }, spoken(headword)), h("span", { class: "row-gloss" }, meanings(sense)[0]), verdict(decision.label, decision.language));
}

/** The box: one screen, who says what. */
function wordCard(word, r) {
  const [main, others] = mainSense(r);
  const split = r.label === "by_meaning";
  const rows = split ? r.senses : others;
  const shown = rows.slice(0, split ? 6 : 3);
  const lines = main.decision.label === "contested" || split ? [] : r.schools.filter((s, i) => i > 0 || r.schools.length < 2 || s.entries?.length !== 0);
  return [
    h("header", { class: "card-head" }, h("h2", { lang: "ta" }, bare(split ? word : spoken(main.headword))), verdict(r.label)),
    formOf(word, r) || "",
    split ? h("p", { class: "quote" }, "The same spelling is more than one word:") : main.gloss && h("p", { class: "quote" }, meanings(main)[0]),
    !split && alsoMeans(main, 4),
    !split && h("div", { class: "sides" }, sidesOf(main).map((s) => sideCard(s, main.headword))),
    ...lines.map((s) => schoolLine(s.form, s.glosses, s.entries)),
    !split && rows.length > 0 && h("h3", { class: "rows-title" }, "Also listed"),
    rows.length > 0 && h("ul", { class: "rows" }, shown.map(meaningRow)),
    rows.length > shown.length && h("p", { class: "none" }, `And ${rows.length - shown.length} more.`),
  ].filter(Boolean);
}

const ABOUT = {
  DEDR: "A Dravidian Etymological Dictionary by Burrow and Emeneau, second edition, 1984. It lists words that the Dravidian languages share, so Verchol asks it first.",
  "Madras Tamil Lexicon": "The dictionary of the University of Madras, 1924 to 1936, with a supplement in 1939. It names the language that a loan comes from. It prints a verb as its stem with தல் or த்தல், which is not a part of the word: உருவா-தல் is உருவாகு.",
  Wiktionary: "A dictionary written by volunteers. It decides only where DEDR and the Madras Tamil Lexicon leave a word open.",
  [SCHOOL]: "செந்தமிழ்ச் சொற்பிறப்பியல் பேரகரமுதலி, the etymological dictionary of the Government of Tamil Nadu, which follows Devaneya Pavanar. Verchol looks the word up at sorkuvai.tn.gov.in and quotes the derivation and the argument as they stand there. It traces many words to Tamil roots that the other dictionaries call loans. Where it does so for the same meaning, the word is marked as contested.",
  Spelling: "Some letters, and some letters at the start of a word, occur only in loans.",
  "Owner's review": "Decided by hand on the review pages, with a reason.",
};
const LEAD = {
  tamil: () => "The sources have it as Tamil.",
  other_dravidian: (l) => `It comes from ${l || "another Dravidian language"}, a relative of Tamil.`,
  foreign: (l) => `A loan${l ? ` from ${l}` : ""}.`,
  hybrid: (l) => `Built from Tamil and a loan${l ? ` from ${l}` : ""}.`,
  foreign_or_hybrid: () => "A loan, fully or partly.",
  contested: (l, d) => before(d) === "hybrid" ? `The sources disagree: some have a part of it from ${l || "another language"}, others the whole from Tamil.` : `The sources disagree: some have it from ${l || "another language"}, others from Tamil.`,
  by_meaning: () => "The same spelling is more than one word, and they have different origins.",
  unclear: () => "No source settles where it comes from.",
};

/** What one source says, in full. entries: the school's, which also hold its argument. */
function statement(c, headword, entries, open) {
  const e = c.source === SCHOOL && entries.find((x) => x.headword === c.entry && c.says.endsWith(x.origin));
  return h("li", {},
    h("h4", {}, link(c, `${c.source}, ${raised(c.entry)}`)),
    c.source === SCHOOL ? [
      c.under && h("p", { class: "none" }, "The dictionary sends the reader there from ", h("span", { lang: "ta" }, bare(headword)), "."),
      h("p", { class: "quote" }, `“${c.meaning}”`),
      c.steps.join(" → ") !== c.origin.replace(/\.$/, "") && h("p", { class: "quote", lang: "ta" }, c.origin),
      e?.why && h("details", { open }, h("summary", {}, "Its argument"), h("p", { class: "quote", lang: "ta" }, e.why)),
    ] : [h("p", { class: "quote" }, c.says),
      c.says.endsWith(" + …") && h("p", { class: "none" }, "The Lexicon leaves out what stands after the +. Verchol takes it from the hyphen in the Lexicon's spelling.")]);
}

function senseSection(sense, schools, open) {
  const { headword, gloss, decision } = sense;
  const [first] = meanings(sense);
  const own = schools.filter((s) => decision.parts.some((p) => stem(p.form) === s.form) || stem(headword) === s.form);
  const entries = own.flatMap((s) => (Array.isArray(s.entries) ? s.entries : []));
  return h("section", { class: "meaning" },
    h("h2", {}, h("span", { lang: "ta" }, spoken(headword)), " ", h("span", { class: "meaning-gloss" }, first)),
    alsoMeans(sense),
    h("div", { class: "sides" }, sidesOf(sense).map((side) => {
      const steps = side.claims.find((c) => c.steps.length)?.steps;
      return h("section", { class: `side ${side.label ?? ""}` },
        h("h3", {}, sideTitle(side)),
        side.parts ? built(headword, side.parts) : steps && path(steps),
        side.claims.length ? h("ul", { class: "statements" }, side.claims.map((c) => statement(c, headword, entries, open))) : h("p", { class: "none" }, "No source gives its origin."));
    })),
    decision.check && h("p", { class: "check" }, `${decision.check}.`),
    decision.label !== "contested" && own.map((s) => schoolLine(s.form, s.form !== stem(headword) || !gloss ? [] : [gloss], s.entries)));
}

/** A word on a page of its own, to read and to link to. */
function wordPage(word) {
  main.className = "word";
  main.replaceChildren(h("p", { class: "loading", role: "status" }, site ? "Loading." : "Reading the dictionaries. The first time takes up to 20 seconds."));
  const here = location.hash;
  const draw = (r) => {
    const [first, others] = mainSense(r);
    const { decision } = first;
    const used = new Set(r.senses.flatMap((s) => [...s.decision.evidence, ...(s.also ?? []), ...(s.other ?? [])].map((e) => e.source)));
    if (r.schools.length) used.add(SCHOOL);
    const quoted = new Set(r.senses.flatMap((s) => (s.also ?? []).filter((e) => e.source === SCHOOL).map((e) => e.entry + e.says.slice(e.says.indexOf(": ")))));
    const rest = r.schools.flatMap((s) => (Array.isArray(s.entries) ? s.entries : [])).filter((e) => !quoted.has(`${e.headword}: ${e.origin}`));
    main.replaceChildren(...[
      h("h1", { lang: "ta" }, marked(word, r.label === "hybrid" && r.senses.length === 1 && stem(first.headword) === word ? decision : { label: r.label, parts: [] })),
      h("p", { class: "lead" }, verdict(r.label), ". ", LEAD[r.label](decision.language, decision)),
      formOf(word, r),
      ...[first, ...others].map((s) => senseSection(s, r.schools, s === first)),
      rest.length > 0 && h("details", { class: "rest" }, h("summary", {}, `${rest.length} other ${rest.length > 1 ? "entries" : "entry"} of ${SCHOOL} for this spelling`),
        h("div", { class: "rest-list" }, rest.map(schoolEntry))),
      used.size > 0 && h("section", { class: "about" }, h("h2", {}, "About these sources"),
        h("dl", {}, Object.entries(ABOUT).filter(([name]) => used.has(name)).map(([name, text]) => h("div", {}, h("dt", {}, name), h("dd", {}, text))))),
    ].filter(Boolean));
  };
  const load = async () => {
    try {
      for await (const r of facts(word)) {
        if (location.hash !== here) return; // the page was left
        draw(r);
      }
    } catch (e) {
      main.replaceChildren(h("p", { class: "error" }, e.message, h("button", { onclick: load }, "Try again")));
    }
  };
  load();
  return () => {};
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
    h("h2", {}, "Sorkuvai, the Tamil Etymological Dictionary"),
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
  const more = h("a", { class: "tip-more", target: "_blank" }, "Full explanation in a new tab");
  const box = h("div", { class: "tip", popover: "auto", role: "dialog", tabindex: "-1" }, body, more);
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
    more.href = `#word/${encodeURIComponent(word)}`;
    if (!box.matches(":popover-open")) box.showPopover();
    body.scrollTop = 0;
    fill(h("header", { class: "card-head" }, h("h2", { lang: "ta" }, word), verdict(r.label, r.language)), h("p", { class: "none" }, "Loading."));
    try {
      for await (const found of facts(word)) {
        fill(...wordCard(word, found));
        if (found.label === "contested" && r.label !== "contested") onChange();
      }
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

/** The word of an address such as #word/ஆயுதம். */
function wanted() {
  if (!location.hash.startsWith("#word/")) return "";
  try {
    return decodeURIComponent(location.hash.slice(6)).normalize("NFC").match(/^[\u0b82-\u0bd7]{1,100}$/)?.[0] ?? "";
  } catch {
    return "";
  }
}

const menu = document.getElementById("menu");
const links = [...menu.querySelectorAll("a")];
menu.addEventListener("click", (e) => { if (e.target.closest("a")) menu.hidePopover(); });

function route() {
  const word = wanted();
  if (word) {
    for (const a of links) a.removeAttribute("aria-current");
    document.getElementById("here").textContent = "";
    document.title = `${word} · வேர்ச்சொல் Verchol`;
    onKey = wordPage(word);
    scrollTo(0, 0);
    return;
  }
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
