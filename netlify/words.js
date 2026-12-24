// Finds the label of any word of a text without the engine, from the index that
// scripts/build_site.py writes. The control flow follows endings.py and OriginEngine._overall;
// all lists and patterns come from there, and test_site.py checks that both give the same.

export function translit(text, { vowels, signs, consonants, pulli }) {
  let out = "";
  for (let i = 0; i < text.length; i += 1) {
    const c = text[i];
    if (c in consonants) out += consonants[c] + (text[i + 1] === pulli || text[i + 1] in signs ? "" : "a");
    else if (c in signs) out += signs[c];
    else if (c !== pulli) out += vowels[c] ?? c;
  }
  return out;
}

/** strip(word, listed) as in endings.py: [[stem, is it a verb], ...]. */
export function stripper(rules) {
  const { cases, clitics, fused, irregular, min_stem: minStem } = rules;
  const vowel = (c) => c !== undefined && rules.vowel.includes(c);
  const glide = (s) => (s.at(-1) === "y" || s.at(-1) === "v") && vowel(s.at(-2));
  const patterns = [["strong", rules.strong], ["weak", rules.weak]].map(([kind, p]) => [kind, new RegExp(p, "y")]);
  const afterPast = new RegExp(rules.after_past, "y");
  const helpers = new RegExp(rules.helpers);
  const matches = (pattern, word, at) => {
    pattern.lastIndex = at;
    return pattern.test(word);
  };

  function* nominatives(o) {
    yield o;
    if (glide(o)) yield o.slice(0, -1);
    if (o.endsWith("att")) yield `${o.slice(0, -2)}m`;
    if (o.endsWith("attu")) yield `${o.slice(0, -3)}m`;
    if (!vowel(o.at(-1))) yield `${o}u`;
    if (o.length > 2 && o.at(-1) === o.at(-2)) {
      yield o.slice(0, -1);
      if ("ṭṟ".includes(o.at(-1))) yield `${o.slice(0, -1)}u`;
    }
    if (o.endsWith("aṉ") && o.length > 5) yield `${o.slice(0, -1)}m`;
  }

  function* singulars(n) {
    yield n;
    for (const plural of ["kaḷ", "kaḷu"]) {
      if (!n.endsWith(plural) || n.length <= plural.length + 1) continue;
      const s = n.slice(0, -plural.length);
      yield s;
      const last = { ṅ: "m", ṭ: "ḷ", ṟ: "l" }[s.at(-1)];
      if (last) yield s.slice(0, -1) + last;
      if (s.at(-1) === "k") yield s.slice(0, -1);
    }
  }

  function* nouns(word, listed) {
    for (const o of [word, ...cases.filter((c) => word.endsWith(c)).map((c) => word.slice(0, -c.length))]) {
      if (o.length < 2) continue;
      for (const n of nominatives(o)) {
        for (const s of singulars(n)) if (s.length >= minStem && s !== word && listed(s, "noun")) yield [o.length, s, false];
      }
    }
  }

  function* verbStems(rest) {
    yield rest;
    if (glide(rest)) yield rest.slice(0, -1);
    if (!vowel(rest.at(-1))) {
      yield `${rest}u`;
      if (rest.length > 2 && rest.at(-1) === rest.at(-2)) yield rest.slice(0, -1);
    }
  }

  function* verbs(word, listed) {
    for (const [kind, pattern] of patterns) {
      for (let at = 2; at < word.length; at += 1) {
        if (!matches(pattern, word, at)) continue;
        for (const s of verbStems(word.slice(0, at))) {
          if (s.length >= 2 && listed(s, kind)) yield [kind === "weak" && s.endsWith("kku") ? at - 2 : at, s, true];
        }
      }
    }
    for (let at = 3; at < word.length; at += 1) {
      if (!matches(afterPast, word, at)) continue;
      for (const [past, finals] of fused) {
        if (!word.slice(0, at).endsWith(past)) continue;
        for (const final of finals) {
          const s = word.slice(0, at - 2) + final;
          for (const kind of "lḷ".includes(final) ? ["weak", "strong"] : ["weak"]) {
            if (s.length >= 3 && listed(s, kind)) yield [at, s, true];
          }
        }
      }
    }
  }

  function readings(word) {
    const seen = new Set([word]);
    if (word.length > 4 && "kctp".includes(word.at(-1)) && vowel(word.at(-2))) seen.add(word.slice(0, -1));
    for (const w of [...seen]) {
      for (const c of clitics) {
        if (!w.endsWith(c) || w.length <= c.length + 2) continue;
        const rest = w.slice(0, -c.length);
        seen.add(rest);
        if (glide(rest)) seen.add(rest.slice(0, -1));
        else if (!vowel(rest.at(-1))) seen.add(`${rest}u`);
      }
    }
    for (const w of [...seen]) {
      const at = w.search(helpers);
      if (at > 3) seen.add(w.slice(0, at));
    }
    return seen;
  }

  return (word, listed) => {
    for (const [start, stem, verb] of irregular) {
      if (word.startsWith(start) && (verb ? ["weak", "strong"] : ["noun"]).some((k) => listed(stem, k))) return [[stem, verb]];
    }
    let best = new Map();
    let onlyVerbs = new Map();
    let size = 0;
    let verbSize = 0;
    let bare = false;
    for (const w of readings(word)) {
      const found = [...nouns(w, listed), ...verbs(w, listed)];
      if (w !== word && listed(w, "noun")) found.push([w.length, w, false]);
      for (const [n, s, verb] of found) {
        const key = `${s} ${verb}`;
        if (n > size) [best, size, bare] = [new Map(), n, false];
        if (n === size) {
          best.set(key, [s, verb]);
          bare ||= s === w;
        }
        if (verb && n > verbSize) [onlyVerbs, verbSize] = [new Map(), n];
        if (verb && n === verbSize) onlyVerbs.set(key, [s, verb]);
      }
    }
    return [...(bare ? new Map([...best, ...onlyVerbs]) : best).values()];
  };
}

/** What the index says about a word: { label, language, source, stems }, stems being [spelling, is it a verb]. */
export function reader(index) {
  const { labels, languages, sources, rules } = index;
  const strip = stripper(rules);
  const grantha = new RegExp(rules.grantha);
  const words = new Map();
  const romans = new Map();
  const wiktionary = new Map(); // what only Wiktionary lists, asked when the Lexicon has nothing
  index.words.split("\n").forEach((line, order) => {
    const [spelling, ...rest] = line.split(" ");
    words.set(spelling, { spelling, order, rest });
    const roman = translit(spelling, rules.translit);
    const list = "xy".includes(rest[1][0]) ? wiktionary : romans;
    if (!list.has(roman)) list.set(roman, []);
    list.get(roman).push(spelling);
  });
  // "n1s,12,3": kind (n noun, w or s or b verb; x noun and y verb for what only Wiktionary lists), its main meaning unclear or not, settled labels, language, source
  const groups = (entry) => entry.rest.slice(1).map((code) => {
    const [head, mask, language, source] = code.split(",");
    return { kind: head[0], mainUnclear: head[1] === "1", mask: parseInt(mask, 36), order: entry.order,
      language: languages[parseInt(language, 36)] ?? "", source: sources[parseInt(source, 36)] ?? "" };
  });
  const isVerb = (g) => "wsby".includes(g.kind);
  const listedIn = (list) => (roman, kind) => list.get(roman)?.some((w) => groups(words.get(w)).some((g) =>
    (kind === "noun" ? !isVerb(g) : "by".includes(g.kind) || g.kind === kind[0]))) ?? false;

  /** One label for several meanings, as OriginEngine._overall. */
  const overall = (all, mainUnclear) => {
    let found = labels.filter((_, i) => all.some((g) => g.mask & (1 << i)));
    const loans = found.filter((l) => l !== "foreign_or_hybrid");
    if (found.length > 1 && loans.length === 1 && (loans[0] === "foreign" || loans[0] === "hybrid")) found = ["foreign_or_hybrid"];
    if (found.length > 1) return "by_meaning";
    return found.length && !mainUnclear ? found[0] : "unclear";
  };
  const result = (all, mainUnclear, stems) => {
    const label = overall(all, mainUnclear);
    const shown = all.find((g) => overall([g], g.mainUnclear) === label) ?? {};
    return { label, language: shown.language ?? "", source: shown.source ?? "", stems };
  };

  const first = new RegExp(`^(?:${rules.first})`);
  const sound = new RegExp(rules.sound);
  const signs = new RegExp(rules.sign, "g");
  /** As OriginEngine._starts_foreign. */
  const startsForeign = (word) => {
    if (!first.test(word) || sound.test(word) || word.replace(signs, "").length < 3) return false;
    return !["இ", "உ", "அ"].flatMap((v) => [v + word, v + word.replace(/^ர/, "ற")]).map(decide)
      .some((r) => r.stems.length && ["tamil", "other_dravidian", "by_meaning"].includes(r.label));
  };

  const decide = (word) => {
    const own = words.get(word);
    if (own) return result(groups(own), own.rest[0] === "1", [[word, null]]);
    for (const list of [romans, wiktionary]) {
      const stems = strip(translit(word, rules.translit), listedIn(list))
        .flatMap(([roman, verb]) => (list.get(roman) ?? []).map((w) => [w, verb]))
        .sort((a, b) => words.get(a[0]).order - words.get(b[0]).order);
      const all = stems.flatMap(([w, verb]) => groups(words.get(w)).filter((g) => isVerb(g) === verb));
      if (all.length) return result(all, all[0].mainUnclear, stems);
    }
    if (grantha.test(word) || startsForeign(word)) return { label: "foreign", language: "", source: "Spelling", stems: [] };
    return { label: "unclear", language: "", source: "", stems: [] };
  };
  return decide;
}
