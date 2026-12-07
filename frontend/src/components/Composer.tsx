import { useState } from "react";
import { useI18n } from "../lib/i18n";

/** Matches _MAX_QUESTION_LEN in backend/app/api/messages.py. */
const MAX_LENGTH = 8000;

type ComposerProps = {
  disabled?: boolean;
  onSubmit: (content: string) => void;
};

export function Composer({ disabled = false, onSubmit }: ComposerProps) {
  const { t } = useI18n();
  const [draft, setDraft] = useState("");

  function send() {
    const content = draft.trim();
    if (!content || disabled) return;
    setDraft("");
    onSubmit(content);
  }

  return (
    <div className="composer">
      <label className="label" htmlFor="question">
        {t("questionLabel")}
      </label>
      <div className="composer-row">
        <textarea
          id="question"
          value={draft}
          rows={2}
          maxLength={MAX_LENGTH}
          disabled={disabled}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              send();
            }
          }}
        />
        <button type="button" className="seal" disabled={disabled} onClick={send}>
          {t("send")}
        </button>
      </div>
      <div className="composer-hint">
        <span className="keys">{t("composerHint")}</span>
        {draft.length > 7000 ? (
          <span>
            {draft.length}/{MAX_LENGTH}
          </span>
        ) : null}
      </div>
    </div>
  );
}
