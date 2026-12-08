import { useEffect, useState } from "react";
import type { Citation } from "../lib/api";
import { useI18n } from "../lib/i18n";
import { plainAnswer } from "../lib/plain";
import { printTurn } from "../lib/print";
import { Icon } from "./Icons";

type AnswerActionsProps = { content: string; citations: Citation[] };

export function AnswerActions({ content, citations }: AnswerActionsProps) {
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
      <button type="button" className="btn-ghost btn-small" onClick={() => void copy()}>
        <Icon name={result === "copied" ? "check" : "copy"} />
        {t(result ?? "copy")}
      </button>
      <button
        type="button"
        className="btn-ghost btn-small"
        onClick={(event) => {
          const answer = event.currentTarget.closest(".turn--answer");
          if (answer) printTurn(answer);
        }}
      >
        <Icon name="print" />
        {t("print")}
      </button>
      {/* a changed button label is not announced */}
      <span className="visually-hidden" role="status">
        {result ? t(result) : ""}
      </span>
    </div>
  );
}
