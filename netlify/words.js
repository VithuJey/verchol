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
  const { cases, clitics, joined, fused, irregular, min_stem: minStem } = rules;
  const vowel = (c) => c !== undefined && rules.vowel.includes(c);
  const glide = (s) => (s.at(-1) === "y" || s.at(-1) === "v") && vowel(s.at(-2));
  const patterns = [["strong", rules.strong], ["weak", rules.weak]].map(([kind, p]) => [kind, new RegExp(p, "y")]);
  const afterPast = new RegExp(rules.after_past, "y");
  const afterHard = new RegExp(rules.after_hard, "y");
  const wholes = rules.whole.map(([p, stem, verb]) => [new RegExp(`^${p}`), stem, verb]);
  const becomes = rules.become.map((p) => new RegExp(`^${p}`));
  const making = new RegExp(`^${rules.making}`);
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
        for (const s of singulars(n)) {
          if (s.length >= minStem && s !== word && listed(s, "noun")) yield [o.length, s, false];
          else if (s.length > 4 && s.endsWith("ar") && !listed(s, "noun") && listed(`${s.slice(0, -1)}ṉ`, "noun")) {
            yield [o.length, `${s.slice(0, -1)}ṉ`, false];
          }
        }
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
          if (s === `${word.slice(0, at)}u` && !vowel(word[at])) continue;
          if (s.length >= 2 && listed(s, kind)) yield [kind === "weak" && s.endsWith("kku") ? at - 2 : at, s, true];
        }
      }
    }
    for (let at = 3; at < word.length; at += 1) {
      if (matches(afterHard, word, at)) {
        for (const [hard, final] of rules.hard) {
          const s = word.slice(0, at - 2) + final;
          if (!word.slice(0, at).endsWith(hard) || s.length < 3) continue;
          for (const kind of ["weak", "strong"]) if (listed(s, kind)) yield [at, s, true];
        }
      }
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

  /** The word with less and less on it, and whether a helper verb is gone. */
  function readings(word, listed) {
    const seen = new Set([word]);
    if (word.length > 4 && "kctp".includes(word.at(-1)) && vowel(word.at(-2))) seen.add(word.slice(0, -1));
    for (const tails of [joined, joined, clitics]) {
      for (const w of [...seen]) {
        for (const c of tails) {
          if (!w.endsWith(c) || w.length <= c.length + 2) continue;
          const rest = w.slice(0, -c.length);
          seen.add(rest);
          if (glide(rest)) seen.add(rest.slice(0, -1));
          else if (!vowel(rest.at(-1)) && !listed(rest, "noun")) seen.add(`${rest}u`);
        }
      }
    }
    const helped = new Set();
    for (const w of seen) {
      const at = w.search(helpers);
      if (at > 3) helped.add(vowel(w[at - 1]) ? w.slice(0, at) : `${w.slice(0, at)}u`);
    }
    return [...[...seen].map((w) => [w, false]), ...[...helped].filter((w) => !seen.has(w)).map((w) => [w, true])];
  }

  /** Without அ, இ or எ "that, this, which" joined to a noun. */
  function pointed(word, listed) {
    if (word.length < 6 || !"aie".includes(word[0]) || word[1] !== word[2] || vowel(word[1])) return [];
    const rest = word.slice(2);
    return listed(rest, "noun") ? [[rest, false]] : most(rest, listed).filter(([, verb]) => !verb);
  }

  /** As endings._short: உலக வரலாறு, நாட்டு மக்கள். */
  function short(word, listed) {
    const w = word.length > 5 && "kctp".includes(word.at(-1)) && vowel(word.at(-2)) ? word.slice(0, -1) : word;
    if (w.length < 4) return [];
    const country = `${w.slice(0, -1)}ā`;
    if ((w.endsWith("iya") || (w.length > 6 && w.at(-1) === "a")) && listed(country, "noun")) return [country];
    const full = w.at(-1) === "a" ? [`${w}m`, `${w}ṉ`] : w.endsWith("ṭṭu") || w.endsWith("ṟṟu") ? [`${w.slice(0, -2)}u`] : [];
    return full.filter((s) => listed(s, "noun"));
  }

  const most = (word, listed) => {
    for (const [start, stem, verb] of irregular) {
      if (word.startsWith(start) && (verb ? ["weak", "strong"] : ["noun"]).some((k) => listed(stem, k))) return [[stem, verb]];
    }
    let best = new Map();
    let onlyVerbs = new Map();
    let size = 0;
    let verbSize = 0;
    let bare = false;
    const all = readings(word, listed);
    for (const [w] of all) {
      for (const pattern of becomes) {
        const stem = w.match(pattern)?.[1];
        if (stem && listed(stem, "weak") && (w === word || !w.endsWith("ku"))) return [[stem, true]];
      }
    }
    for (const [w, helped] of all) {
      for (const [pattern, stem, verb] of wholes) {
        if (!helped && pattern.test(w) && (verb ? ["weak", "strong"] : ["noun"]).some((k) => listed(stem, k))) return [[stem, verb]];
      }
    }
    for (const [w, helped] of all) {
      const found = [...verbs(w, listed)];
      if (!helped || !found.length) {
        const whole = w !== word && listed(w, "noun");
        found.unshift(...[...nouns(w, listed)].filter(([n]) => !(whole && n === w.length)));
        if (whole) found.push([w.length, w, false]);
      }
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
    const stems = [...(bare ? new Map([...best, ...onlyVerbs]) : best).values()];
    return stems;
  };
  const strip = (word, listed) => {
    const made = word.match(making);
    if (made && listed(`${made[1]}u`, "weak")) return [[`${made[1]}u`, true]];
    for (const find of [most, pointed]) {
      const stems = find(word, listed);
      if (stems.length) return stems;
    }
    return short(word, listed).map((s) => [s, false]);
  };
  return strip;
}

/** What the index says about a word: { label, language, source, stems }, stems being [spelling, is it a verb].
 *  A word split in two has parts, [spelling, label] each; one that only DEDR lists has its transliteration in dedr. */
export function reader(index) {
  const { labels, languages, sources, rules } = index;
  const strip = stripper(rules);
  const grantha = new RegExp(rules.grantha);
  const words = new Map();
  const romans = new Map();
  const wiktionary = new Map(); // what only Wiktionary lists, asked when the Lexicon has nothing
  const parts = new Map(index.parts.map(([roman, code, spelling]) => [roman, [spelling, labels[code] ?? "unclear"]]));
  const dedr = new Set(index.dedr);
  index.words.split("\n").forEach((line, order) => {
    const [spelling, ...rest] = line.split(" ");
    words.set(spelling, { spelling, order, rest });
    const roman = translit(spelling, rules.translit);
    if (rest[0][1]) parts.set(roman, [spelling, labels[rest[0][1]] ?? "unclear"]);
    const list = "xy".includes(rest[1][0]) ? wiktionary : romans;
    if (!list.has(roman)) list.set(roman, []);
    list.get(roman).push(spelling);
  });
  // "n1s,12,3": kind (n noun, w or s or b verb; x noun and y verb for what only Wiktionary lists), its main meaning unclear (1), contested (2) or neither (0), settled labels, language, source
  const groups = (entry) => entry.rest.slice(1).map((code) => {
    const [head, mask, language, source] = code.split(",");
    return { kind: head[0], main: head[1], mask: parseInt(mask, 36), order: entry.order,
      language: languages[parseInt(language, 36)] ?? "", source: sources[parseInt(source, 36)] ?? "" };
  });
  const isVerb = (g) => "wsby".includes(g.kind);
  const listedIn = (list) => (roman, kind) => list.get(roman)?.some((w) => groups(words.get(w)).some((g) =>
    (kind === "noun" ? !isVerb(g) : "by".includes(g.kind) || g.kind === kind[0]))) ?? false;

  /** One label for several meanings, as OriginEngine._overall. */
  const overall = (all, main) => {
    if (main >= "a") return labels[main.charCodeAt(0) - 97]; // its usual meaning, confirmed by the owner (D-31)
    if (main === "2") return "contested";
    let found = labels.filter((_, i) => all.some((g) => g.mask & (1 << i)));
    const loans = found.filter((l) => l !== "foreign_or_hybrid");
    if (found.length > 1 && loans.length === 1 && (loans[0] === "foreign" || loans[0] === "hybrid")) found = ["foreign_or_hybrid"];
    if (found.length > 1) return "by_meaning";
    return found.length && main !== "1" ? found[0] : "unclear";
  };
  const result = (all, main, stems) => {
    const label = overall(all, main);
    const shown = all.find((g) => overall([g], g.main) === label) ?? {};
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

  const native = (label) => label === "tamil" || label === "other_dravidian";
  /** As OriginEngine._combine. */
  const combine = (found) => {
    const loan = found.some((l) => l === "foreign" || l === "foreign_or_hybrid");
    if (found.includes("hybrid") || (loan && found.some(native))) return "hybrid";
    return ["unclear", "foreign_or_hybrid", "foreign", "other_dravidian"].find((l) => found.includes(l)) ?? "tamil";
  };
  const asFirst = (s) => {
    const out = [s, `${s}m`, `${s}u`, `${s}mai`, ...[...(rules.finals[s.at(-1)] ?? "")].map((x) => s.slice(0, -1) + x)];
    if (s.length > 3 && s.at(-1) === "u" && s.at(-2) === s.at(-3) && "ṭṟ".includes(s.at(-2))) out.push(`${s.slice(0, -2)}u`);
    if (s.length > 3 && s.at(-1) === s.at(-2) && "ṭṟ".includes(s.at(-1))) out.push(`${s.slice(0, -1)}u`);
    return out;
  };
  const asLast = (s) => (rules.initials[s[0]] ? [s, rules.initials[s[0]] + s.slice(1)] : [s]);
  /** Two listed words, as OriginEngine._splits. */
  const split = (w) => {
    const vowel = (c) => rules.vowel.includes(c);
    let best = [];
    let size = 0;
    for (let k = 3; k < w.length - 2; k += 1) {
      for (const cut of [k, k + 1]) {
        const [a, b] = [w.slice(0, k), w.slice(cut)];
        if (cut > k && !(("yv".includes(w[k]) && vowel(a.at(-1))) || ("kctp".includes(w[k]) && b[0] === w[k]))) continue;
        const n = Math.min(a.length, b.length);
        if (n < (cut === k ? 5 : 4) || n < size) continue;
        const pair = [asFirst(a), asLast(b)].map((forms) => parts.get(forms.find((s) => parts.has(s))));
        if (!pair[0] || !pair[1]) continue;
        if (n > size) [best, size] = [[], n];
        best.push({ label: combine(pair.map(([, l]) => l)), language: "", source: "", stems: [], parts: pair });
      }
    }
    const agree = best.length && best.every((x) => x.label === best[0].label);
    return agree && ["tamil", "other_dravidian", "foreign", "hybrid"].includes(best[0].label) ? best[0] : null;
  };

  const decide = (word) => {
    const own = words.get(word);
    if (own) return result(groups(own), own.rest[0][0], [[word, null]]);
    const roman = translit(word, rules.translit);
    for (const list of [romans, wiktionary]) {
      const stems = strip(roman, listedIn(list))
        .flatMap(([stem, verb]) => (list.get(stem) ?? []).map((w) => [w, verb]))
        .sort((a, b) => words.get(a[0]).order - words.get(b[0]).order);
      const all = stems.flatMap(([w, verb]) => groups(words.get(w)).filter((g) => isVerb(g) === verb));
      const usual = stems.map(([w, verb]) => !verb && words.get(w).rest[0][0]).find((flag) => flag >= "a");
      if (all.length) return result(all, usual || all[0].main, stems);
      if (list === romans && dedr.has(roman.toLowerCase())) return { label: "tamil", language: "", source: "DEDR", stems: [], dedr: roman.toLowerCase() };
    }
    const compound = split(roman);
    if (compound) return compound;
    if (grantha.test(word) || startsForeign(word)) return { label: "foreign", language: "", source: "Spelling", stems: [] };
    return { label: "unclear", language: "", source: "", stems: [] };
  };
  return decide;
}
