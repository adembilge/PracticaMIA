import { useId, type ReactNode } from "react";
import { GLOSSARY } from "../lib/glossary";
import { useI18n } from "../lib/i18n";

const PATTERN = new RegExp(
  `(?<![\\p{L}\\p{N}])(${GLOSSARY.map((entry) => entry.term).join("|")})(?![\\p{L}\\p{N}])`,
  "giu",
);

/** A word that opens a short explanation. The browser's popover handles closing. */
function Term({ word, term }: { word: string; term: string }) {
  const { lang } = useI18n();
  const id = useId();
  const entry = GLOSSARY.find((item) => item.term === term)!;
  return (
    <>
      <button type="button" className="term" popoverTarget={id}>
        {word}
      </button>
      <span id={id} popover="auto" className="term-card">
        <strong>{entry.term}</strong>
        {entry[lang]}
      </span>
    </>
  );
}

/** Marks the first appearance of each glossary word; `seen` is shared across one answer. */
export function withTerms(text: string, seen: Set<string>): ReactNode[] {
  // split() with one capture group puts the matches at odd indexes
  return text.split(PATTERN).map((part, index) => {
    if (index % 2 === 0) return part;
    const entry = GLOSSARY.find((item) => item.term.toLowerCase() === part.toLowerCase());
    if (!entry || seen.has(entry.term) || (entry.exact && part !== entry.term)) return part;
    seen.add(entry.term);
    return <Term key={index} word={part} term={entry.term} />;
  });
}
