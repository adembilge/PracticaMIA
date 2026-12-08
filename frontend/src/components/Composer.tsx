import { useEffect, useRef, useState } from "react";
import { readDocument, type Attachment } from "../lib/api";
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
  attachment: Attachment | null;
  onAttach: (attachment: Attachment | null) => void;
};

export function Composer({ disabled = false, onSubmit, attachment, onAttach }: ComposerProps) {
  const { t } = useI18n();
  const [draft, setDraft] = useState(() => pendingQuestion.read());
  const [found, setFound] = useState<string[]>([]);
  const [reading, setReading] = useState(false);
  const [fileError, setFileError] = useState<string | null>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const picker = useRef<HTMLInputElement>(null);

  useEffect(() => pendingQuestion.clear(), []);

  async function send(checked = false) {
    const content = draft.trim();
    if (!content || disabled || reading) return;
    const risky = checked ? [] : findPersonalData(content);
    setFound(risky);
    if (risky.length) return;
    setFileError(null);
    setDraft("");
    if ((await onSubmit(content)) === false) setDraft(content);
  }

  async function pick(file: File | undefined) {
    if (!file) return;
    setReading(true);
    setFileError(null);
    try {
      onAttach(await readDocument(file));
      input.current?.focus();
    } catch (err) {
      const code = err instanceof Error ? err.message : "failed";
      const key = `docError.${code}`;
      // anything else, such as a dropped connection, gets the general message
      setFileError(t(key) === key ? "docError.failed" : key);
    } finally {
      setReading(false);
    }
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
      {fileError ? <Alert>{t(fileError)}</Alert> : null}
      {reading ? (
        <p className="attachment" role="status">
          <span className="attachment-name dots">{t("docReading")}</span>
        </p>
      ) : attachment ? (
        <div className="attachment">
          <Icon name="clip" />
          <span className="attachment-name">{attachment.name}</span>
          <button
            type="button"
            className="text-btn"
            aria-label={t("docRemove")}
            title={t("docRemove")}
            onClick={() => onAttach(null)}
          >
            <Icon name="close" />
          </button>
          <span className="attachment-note">
            {attachment.truncated ? `${t("docTruncated")} ` : ""}
            {t("docNote")}
          </span>
        </div>
      ) : null}
      <div className="composer-row">
        <input
          ref={picker}
          type="file"
          accept="application/pdf,.pdf"
          hidden
          onChange={(event) => {
            void pick(event.target.files?.[0]);
            // so that picking the same file again is noticed
            event.target.value = "";
          }}
        />
        <button
          type="button"
          className="attach-btn text-btn"
          aria-label={t("docAttach")}
          title={t("docAttach")}
          disabled={disabled || reading}
          onClick={() => picker.current?.click()}
        >
          <Icon name="clip" />
        </button>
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
          disabled={disabled || reading || !draft.trim()}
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
