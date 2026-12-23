export type Label = "tamil" | "other_dravidian" | "foreign" | "hybrid" | "foreign_or_hybrid" | "unclear";

export const LABELS: Record<Label, string> = {
  tamil: "Tamil",
  other_dravidian: "Other Dravidian",
  foreign: "Foreign",
  hybrid: "Hybrid",
  foreign_or_hybrid: "Foreign or hybrid",
  unclear: "Unclear",
};

/** Labels a reviewer can give, in keyboard order 1-4. */
export const ANSWERS = ["tamil", "other_dravidian", "foreign", "hybrid"] as const satisfies readonly Label[];

export type Evidence = { source: string; entry: string; says: string; url: string };
export type Part = { form: string; label: Label; language: string };
export type Decision = {
  label: Label;
  evidence: Evidence[];
  language: string;
  parts: Part[];
  waits_for: string[];
  check: string;
};
export type Sense = { id: string; headword: string; gloss: string; decision: Decision };
export type WordResult = { word: string; label: Label; senses: Sense[]; note: string };
export type Question = {
  id: string;
  form: string;
  words: number;
  waiting: Sense[];
  lexicon: Sense[];
  dedr: Evidence[];
};
export type ListItem = { id: string; form: string; gloss: string; words?: number };
export type List = { total: number; unsettled?: number; items: ListItem[] };
export type Review = { id: string; label: Label; reason: string; reviewer: string; language?: string };

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, init);
  } catch {
    throw new Error("The engine isn't answering. Start it, then try again.");
  }
  if (!response.ok) {
    const detail = await response.json().then((x) => x.detail, () => null);
    throw new Error(
      typeof detail === "string" ? detail : "The engine isn't answering. Start it, then try again.",
    );
  }
  return response.json();
}

export const getQueue = (limit: number) => call<List>(`/origin/queue?limit=${limit}`);

export async function getChecks(limit: number): Promise<List> {
  const list = await call<{ total: number; items: Sense[] }>(`/origin/checks?limit=${limit}`);
  return { total: list.total, items: list.items.map((s) => ({ id: s.id, form: s.headword, gloss: s.gloss })) };
}

export const getQuestion = (id: string) => call<Question>(`/origin/question?id=${encodeURIComponent(id)}`);

export const getWord = (word: string) => call<WordResult>(`/origin/words/${encodeURIComponent(word)}`);

export const postReview = (review: Review) =>
  call<{ unsettled: number }>("/origin/reviews", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(review),
  });

/** Without homonym numbers and the hyphen of a verb stem, for display at large sizes. */
export const bare = (headword: string) => headword.replace(/[¹²³⁴⁵⁶⁷⁸⁹⁰]|-$|-(?=மை$)/g, "");
