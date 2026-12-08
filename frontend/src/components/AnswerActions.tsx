import { useEffect, useState } from "react";
import type { Citation } from "../lib/api";
import { useI18n } from "../lib/i18n";
import { plainAnswer } from "../lib/plain";
import { Icon } from "./Icons";

/** Prints only the turn that holds `from`. */
function printTurn(from: HTMLElement) {
  const turn = from.closest(".turn");
  if (!turn) return;
  const done = () => {
    turn.classList.remove("is-printing");
    document.body.classList.remove("print-one");
  };
  turn.classList.add("is-printing");
  document.body.classList.add("print-one");
  window.addEventListener("afterprint", done, { once: true });
  window.print();
}

type AnswerActionsProps = {
  content: string;
  citations: Citation[];
  /** Present when the answer has a list that can be ticked off. */
  checklist?: { on: boolean; onSwitch: () => void };
};

export function AnswerActions({ content, citations, checklist }: AnswerActionsProps) {
  const { t } = useI18n();
  const [result, setResult] = useState<"copied" | "copyFailed" | null>(null);

  useEffect(() => {
    if (!result) return;
    const timer = window.setTimeout(() => setResult(null), 1800);
    return () => window.clearTimeout(timer);
  }, [result]);

  async function copy() {
    try {
      await navigator.clipboard.writeText(plainAnswer(content, citations));
      setResult("copied");
    } catch {
      setResult("copyFailed");
    }
  }

  return (
    <div className="answer-actions">
      {checklist ? (
        <button
          type="button"
          className="text-btn"
          aria-label={t("checklist")}
          title={t("checklist")}
          aria-pressed={checklist.on}
          onClick={checklist.onSwitch}
        >
          <Icon name="checklist" />
        </button>
      ) : null}
      <button
        type="button"
        className="text-btn"
        aria-label={t("copy")}
        title={t("copy")}
        onClick={() => void copy()}
      >
        <Icon name={result === "copied" ? "check" : "copy"} />
      </button>
      <button
        type="button"
        className="text-btn"
        aria-label={t("printPdf")}
        title={t("printPdf")}
        onClick={(event) => printTurn(event.currentTarget)}
      >
        <Icon name="printer" />
      </button>
      {/* the icon alone does not tell a screen reader what happened */}
      <span className={result === "copyFailed" ? "action-note" : "visually-hidden"} role="status">
        {result ? t(result) : ""}
      </span>
    </div>
  );
}
