"use client";

import { useEffect, useState, useSyncExternalStore } from "react";
import { ANSWERS, LABELS, type Label } from "@/lib/api";

const KEY = "verchol-reviewer";
const subscribe = (f: () => void) => {
  window.addEventListener("storage", f);
  return () => window.removeEventListener("storage", f);
};

export type Answer = { label: Label; reason: string; reviewer: string; language: string };

export function Decide({ busy, onAnswer, onSkip }: { busy: boolean; onAnswer: (a: Answer) => void; onSkip?: () => void }) {
  const saved = useSyncExternalStore(subscribe, () => localStorage.getItem(KEY) ?? "", () => "");
  const [typed, setTyped] = useState<string>();
  const [reason, setReason] = useState("");
  const [language, setLanguage] = useState("");
  const reviewer = (typed ?? saved).trim();

  const rename = (name: string) => {
    setTyped(name);
    localStorage.setItem(KEY, name);
  };

  const answer = (label: Label) => {
    if (busy || !reviewer) return;
    onAnswer({ label, reviewer, language, reason: reason.trim() || "Decided from the evidence shown" });
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.metaKey || e.altKey || e.repeat || (e.target as HTMLElement).closest("input")) return;
      const label = ANSWERS[Number(e.key) - 1];
      if (label) answer(label);
      else if (e.key === "s") onSkip?.();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  return (
    <section className="decide" aria-label="Your decision">
      <div className="answers">
        {ANSWERS.map((label, i) => (
          <button key={label} className={`answer ${label}`} disabled={busy || !reviewer} onClick={() => answer(label)}>
            {LABELS[label]} <kbd>{i + 1}</kbd>
          </button>
        ))}
        {onSkip && <button className="skip" onClick={onSkip}>Skip <kbd>S</kbd></button>}
      </div>
      <div className="notes">
        <label>Reason, if you want to add one<input value={reason} onChange={(e) => setReason(e.target.value)} /></label>
        <label>Source language<input value={language} onChange={(e) => setLanguage(e.target.value)} /></label>
        <label>Your name<input value={typed ?? saved} onChange={(e) => rename(e.target.value)} /></label>
      </div>
      {!reviewer && <p className="check">Add your name to decide. It is kept with each decision.</p>}
    </section>
  );
}
