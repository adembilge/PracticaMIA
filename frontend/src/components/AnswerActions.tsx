import { useEffect, useState } from "react";
import type { Citation } from "../lib/api";
import { useI18n } from "../lib/i18n";
import { plainAnswer } from "../lib/plain";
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
      <button
        type="button"
        className="text-btn"
        aria-label={t(result ?? "copy")}
        title={t(result ?? "copy")}
        onClick={() => void copy()}
      >
        <Icon name={result === "copied" ? "check" : result === "copyFailed" ? "alert" : "copy"} />
      </button>
      {/* a changed button label is not announced */}
      <span className="visually-hidden" role="status">
        {result ? t(result) : ""}
      </span>
    </div>
  );
}
