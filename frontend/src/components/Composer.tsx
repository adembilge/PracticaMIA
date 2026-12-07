import { useEffect, useRef, useState } from "react";
import { useI18n } from "../lib/i18n";
import { pendingQuestion } from "../lib/pending";
import { findPersonalData } from "../lib/personal";
import { Alert } from "./Alert";
import { Icon } from "./Icons";

/** Matches _MAX_QUESTION_LEN in backend/app/api/messages.py. */
const MAX_LENGTH = 8000;

type ComposerProps = {
  disabled?: boolean;
  /** Resolving to false puts the question back in the box. */
  onSubmit: (content: string) => void | Promise<boolean>;
};

export function Composer({ disabled = false, onSubmit }: ComposerProps) {
  const { t } = useI18n();
  const [draft, setDraft] = useState(() => pendingQuestion.read());
  const [found, setFound] = useState<string[]>([]);
  const input = useRef<HTMLTextAreaElement>(null);

  useEffect(() => pendingQuestion.clear(), []);

  async function send(checked = false) {
    const content = draft.trim();
    if (!content || disabled) return;
    const risky = checked ? [] : findPersonalData(content);
    setFound(risky);
    if (risky.length) return;
    setDraft("");
    if ((await onSubmit(content)) === false) setDraft(content);
  }

  return (
    <div className="composer">
      {found.length ? (
        <div className="pii">
          <Alert>
            <span className="pii-text">
              <strong>{t("piiTitle")}.</strong> {found.map((key) => t(key)).join(" ")}{" "}
              {t("piiAdvice")}
            </span>
            <span className="pii-actions">
              <button
                type="button"
                className="btn-ghost"
                onClick={() => {
                  setFound([]);
                  input.current?.focus();
                }}
              >
                {t("piiEdit")}
              </button>
              <button type="button" className="btn-danger" onClick={() => void send(true)}>
                {t("piiSend")}
              </button>
            </span>
          </Alert>
        </div>
      ) : null}
      <div className="composer-row">
        <textarea
          ref={input}
          aria-label={t("askPlaceholder")}
          placeholder={t("askPlaceholder")}
          value={draft}
          rows={1}
          maxLength={MAX_LENGTH}
          disabled={disabled}
          onChange={(event) => {
            setDraft(event.target.value);
            setFound([]);
          }}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              void send();
            }
          }}
        />
        <button
          type="button"
          className="send-btn"
          aria-label={t("send")}
          title={t("send")}
          disabled={disabled || !draft.trim()}
          onClick={() => void send()}
        >
          <Icon name="send" />
        </button>
      </div>
      {draft.length > 7000 ? (
        <div className="composer-count">
          {draft.length}/{MAX_LENGTH}
        </div>
      ) : null}
    </div>
  );
}
