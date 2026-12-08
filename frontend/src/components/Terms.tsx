import { useEffect, useId, useRef, type PointerEvent, type ReactNode } from "react";
import { GLOSSARY } from "../lib/glossary";
import { useI18n } from "../lib/i18n";

// no lookbehind (old Safari): the character before a word is captured and put back
const PATTERN = new RegExp(
  `(^|[^\\p{L}\\p{N}])(${GLOSSARY.map((entry) => entry.term).join("|")})(?![\\p{L}\\p{N}])`,
  "giu",
);

/** A word that opens a short explanation. The browser's popover handles closing. */
function Term({ word, term }: { word: string; term: string }) {
  const { lang } = useI18n();
  const id = useId();
  const entry = GLOSSARY.find((item) => item.term === term)!;
  const button = useRef<HTMLButtonElement>(null);
  const card = useRef<HTMLSpanElement>(null);
  const leaving = useRef<number | undefined>(undefined);

  useEffect(() => () => window.clearTimeout(leaving.current), []);

  function show() {
    window.clearTimeout(leaving.current);
    const el = card.current;
    const word = button.current?.getBoundingClientRect();
    if (!el || !word || el.matches(":popover-open")) return;
    el.showPopover();
    // under the word, or above it near the bottom of the window
    const below = word.bottom + 6;
    const fits = below + el.offsetHeight <= window.innerHeight;
    const left = Math.min(word.left, document.documentElement.clientWidth - el.offsetWidth - 8);
    el.style.top = `${fits ? below : word.top - 6 - el.offsetHeight}px`;
    el.style.left = `${Math.max(8, left)}px`;
    window.addEventListener("scroll", () => el.isConnected && el.hidePopover(), { once: true });
  }

  function hover(event: PointerEvent) {
    // a touch fires these too, and is left to the click
    if (event.pointerType === "mouse") show();
  }

  function leave(event: PointerEvent) {
    if (event.pointerType !== "mouse") return;
    // long enough to move the pointer from the word onto the card
    leaving.current = window.setTimeout(() => card.current?.hidePopover(), 150);
  }

  return (
    <>
      <button
        ref={button}
        type="button"
        className="term"
        aria-describedby={id}
        onPointerEnter={hover}
        onPointerLeave={leave}
        onClick={show}
      >
        {word}
      </button>
      <span
        ref={card}
        id={id}
        popover="auto"
        className="term-card"
        onPointerEnter={hover}
        onPointerLeave={leave}
      >
        <strong>{entry.term}</strong>
        {entry[lang]}
      </span>
    </>
  );
}

/** Marks the first appearance of each glossary word; `seen` is shared across one answer. */
export function withTerms(text: string, seen: Set<string>): ReactNode[] {
  // split() with two capture groups puts the words at every third index
  return text.split(PATTERN).map((part, index) => {
    if (index % 3 !== 2) return part;
    const entry = GLOSSARY.find((item) => item.term.toLowerCase() === part.toLowerCase());
    if (!entry || seen.has(entry.term) || (entry.exact && part !== entry.term)) return part;
    seen.add(entry.term);
    return <Term key={index} word={part} term={entry.term} />;
  });
}
