import { bare, LABELS, type Decision, type Evidence, type Sense } from "@/lib/api";

/** The word, each part underlined in the colour of its label. */
export function MarkedWord({ word, decision }: { word: string; decision?: Decision }) {
  const parts = decision?.parts.length ? decision.parts : null;
  if (!parts) return <span className={`mark ${decision?.label ?? "unclear"}`} lang="ta">{bare(word)}</span>;
  return (
    <span className="marked">
      {parts.map((p, i) => (
        <span key={i} className={`mark ${p.label}`} title={LABELS[p.label]} lang="ta">
          {bare(p.form)}
        </span>
      ))}
    </span>
  );
}

export function Verdict({ decision }: { decision: Decision }) {
  return (
    <span className={`verdict ${decision.label}`}>
      {LABELS[decision.label]}
      {decision.language && <span className="verdict-language"> {decision.label === "hybrid" ? "with" : "from"} {decision.language}</span>}
    </span>
  );
}

export function Sources({ evidence }: { evidence: Evidence[] }) {
  return (
    <ul className="sources">
      {evidence.map((e, i) => (
        <li key={i}>
          {e.url ? (
            <a href={e.url} target="_blank" rel="noreferrer">{e.source} {e.entry}</a>
          ) : (
            <strong>{e.source} {e.entry}</strong>
          )}
          <span className="quote">{e.says}</span>
        </li>
      ))}
    </ul>
  );
}

/** `titled`: the word is already shown above with its parts and any disagreement. */
export function SenseCard({ sense, titled = false }: { sense: Sense; titled?: boolean }) {
  const { decision } = sense;
  return (
    <article className="sense">
      <h3 lang="ta">{sense.headword}</h3>
      <p className="quote">{sense.gloss || "No meaning given"}</p>
      <Verdict decision={decision} />
      {!titled && decision.parts.length > 0 && <p className="sense-parts"><MarkedWord word={sense.headword} decision={decision} /></p>}
      <Sources evidence={decision.evidence} />
      {!titled && decision.check && <p className="check">{decision.check}</p>}
    </article>
  );
}
