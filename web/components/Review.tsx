"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { bare, getQuestion, LABELS, postReview, type List, type ListItem, type Question } from "@/lib/api";
import { Decide, type Answer } from "./Decide";
import { MarkedWord, SenseCard, Sources } from "./Word";

const PAGE = 50;
type Done = { id: string; name: string; text: string; reviewer: string };

export function Review({ load, empty }: { load: (limit: number) => Promise<List>; empty: string }) {
  const [list, setList] = useState<List>();
  const [limit, setLimit] = useState(PAGE);
  const [id, setId] = useState<string>();
  const [question, setQuestion] = useState<Question>();
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState<Done>();
  const [error, setError] = useState("");
  const skipped = useRef(new Set<string>());
  const heading = useRef<HTMLHeadingElement>(null);

  const fail = (e: unknown) => setError(e instanceof Error ? e.message : String(e));
  const refresh = useCallback(async () => {
    const next = await load(limit);
    setList(next);
    setError("");
    return next;
  }, [load, limit]);

  useEffect(() => {
    refresh().then((l) => setId((now) => now ?? l.items[0]?.id), fail);
  }, [refresh]);

  useEffect(() => {
    if (!id) return;
    let current = true;
    getQuestion(id).then((q) => {
      if (!current) return;
      setQuestion(q);
      heading.current?.focus();
    }, (e) => current && fail(e));
    return () => { current = false; };
  }, [id]);

  const nextAfter = (items: ListItem[], from: number) => {
    const open = (x: ListItem) => x.id !== id && !skipped.current.has(x.id);
    return (items.slice(from).find(open) ?? items.find(open))?.id;
  };

  const answer = async (a: Answer) => {
    if (!question) return;
    setBusy(true);
    try {
      const before = list?.unsettled;
      const at = Math.max(0, list?.items.findIndex((x) => x.id === question.id) ?? 0);
      const { unsettled } = await postReview({ id: question.id, ...a });
      const settled = before === undefined ? 0 : before - unsettled;
      setDone({
        id: question.id, name: bare(question.form), reviewer: a.reviewer,
        text: LABELS[a.label] + (settled > 0 ? `, which settled ${settled.toLocaleString("en")} ${settled === 1 ? "word" : "words"}` : ""),
      });
      const next = await refresh();
      setId(nextAfter(next.items, at));
      if (!nextAfter(next.items, at)) setQuestion(undefined);
    } catch (e) {
      fail(e);
    } finally {
      setBusy(false);
    }
  };

  const undo = async () => {
    if (!done) return;
    setBusy(true);
    try {
      await postReview({ id: done.id, label: "unclear", reason: "Undone", reviewer: done.reviewer });
      setDone(undefined);
      await refresh();
      setId(done.id);
    } catch (e) {
      fail(e);
    } finally {
      setBusy(false);
    }
  };

  const skip = () => {
    if (!id || !list) return;
    skipped.current.add(id);
    setId(nextAfter(list.items, list.items.findIndex((x) => x.id === id) + 1) ?? id);
  };

  return (
    <main className="review">
      <aside className="queue" aria-label="List">
        {list && (
          <p className="queue-total">
            {list.total.toLocaleString("en")} to decide
            {list.unsettled !== undefined && <>. {list.unsettled.toLocaleString("en")} words wait for them.</>}
          </p>
        )}
        <ol>
          {list?.items.map((x) => (
            <li key={x.id}>
              <button aria-current={x.id === id ? "true" : undefined} onClick={() => setId(x.id)}>
                <span className="queue-form" lang="ta">{x.form}</span>
                {x.words !== undefined && <span className="queue-words">{x.words}</span>}
                <span className="queue-gloss">{x.gloss}</span>
              </button>
            </li>
          ))}
        </ol>
        {list && list.items.length < list.total && (
          <button className="more" onClick={() => setLimit((n) => n + PAGE)}>Show {PAGE} more</button>
        )}
      </aside>

      <div className="question" aria-busy={busy}>
        <div role="status">
          {done && (
            <p className="done">
              <span><span lang="ta">{done.name}</span> saved as {done.text}.</span>
              <button onClick={undo} disabled={busy}>Undo</button>
            </p>
          )}
        </div>
        {error && <p className="error" role="alert">{error} <button onClick={() => refresh().catch(fail)}>Try again</button></p>}
        {!list && !error && <p className="loading">Reading both dictionaries. The first time takes up to 20 seconds.</p>}
        {list?.total === 0 && <p className="loading">{empty}</p>}
        {question && <QuestionView key={question.id} question={question} heading={heading} open={setId} />}
        {question && <Decide key={`decide ${question.id}`} busy={busy || question.id !== id} onAnswer={answer} onSkip={skip} />}
      </div>
    </main>
  );
}

function QuestionView({ question: q, heading, open }: {
  question: Question;
  heading: React.RefObject<HTMLHeadingElement | null>;
  open: (id: string) => void;
}) {
  const single = q.id.startsWith("mtl:");
  const check = single && q.lexicon[0]?.decision.check;
  return (
    <>
      <h1 ref={heading} tabIndex={-1}><MarkedWord word={q.form} decision={single ? q.lexicon[0]?.decision : undefined} /></h1>
      <p className="lead">
        {check ? `${check}.` : single ? "Is this word Tamil or foreign?" : "Which word is this, and is it Tamil or foreign?"}
        {q.words > 0 && ` ${q.words.toLocaleString("en")} other ${q.words === 1 ? "word waits" : "words wait"} for the answer.`}
      </p>
      {!single && (
        <p className="warning">
          Your answer applies to every word below. If this part is not the same word in all of them, open those words and
          decide them one by one.
        </p>
      )}
      <div className="evidence">
        <section>
          <h2>DEDR</h2>
          {q.dedr.length ? <Sources evidence={q.dedr} /> : <p className="none">Not listed.</p>}
        </section>
        <section>
          <h2>Madras Tamil Lexicon</h2>
          {q.lexicon.length ? q.lexicon.map((s) => <SenseCard key={s.id} sense={s} titled={single} />) : <p className="none">Not listed as a word of its own.</p>}
        </section>
      </div>
      {q.waiting.length > 0 && (
        <section className="waiting">
          <h2>Words that use it</h2>
          <ul>
            {q.waiting.map((s) => (
              <li key={s.id}>
                <button onClick={() => open(s.id)}>
                  <MarkedWord word={s.headword} decision={s.decision} />
                  <span className="queue-gloss">{s.gloss}</span>
                </button>
              </li>
            ))}
          </ul>
          {q.words > q.waiting.length && <p className="none">And {(q.words - q.waiting.length).toLocaleString("en")} more.</p>}
        </section>
      )}
    </>
  );
}
