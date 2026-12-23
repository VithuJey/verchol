"use client";

import { useState, type FormEvent } from "react";
import { MarkedWord, SenseCard, Verdict } from "@/components/Word";
import { getWord, type WordResult } from "@/lib/api";

export default function Page() {
  const [result, setResult] = useState<WordResult>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const word = String(new FormData(e.currentTarget).get("word")).trim();
    if (!word) return;
    setBusy(true);
    setError("");
    try {
      setResult(await getWord(word));
    } catch (x) {
      setResult(undefined);
      setError(x instanceof Error ? x.message : String(x));
    } finally {
      setBusy(false);
    }
  };

  const only = result?.senses.length === 1 ? result.senses[0] : undefined;
  return (
    <main className="lookup">
      <form onSubmit={submit}>
        <label htmlFor="word">Tamil word, with or without endings</label>
        <div>
          <input id="word" name="word" lang="ta" placeholder="எலிப்பாஷாணம்" autoComplete="off" />
          <button disabled={busy}>{busy ? "Looking up" : "Look up"}</button>
        </div>
      </form>
      {error && <p className="error" role="alert">{error}</p>}
      <div role="status">
        {result && (
          <>
            <h1><MarkedWord word={only?.headword ?? result.word} decision={only?.decision ?? { label: result.label, parts: [], evidence: [], language: "", waits_for: [], check: "" }} /></h1>
            <p className="lead">
              <Verdict decision={{ label: result.label, language: only?.decision.language ?? "", parts: [], evidence: [], waits_for: [], check: "" }} />
              {only?.decision.check && <span className="note">{only.decision.check}.</span>}
              {result.note && <span className="note">{result.note[0].toUpperCase() + result.note.slice(1)}.</span>}
            </p>
            <div className="senses">{result.senses.map((s) => <SenseCard key={s.id} sense={s} titled={Boolean(only)} />)}</div>
          </>
        )}
      </div>
    </main>
  );
}
