import { useEffect, useRef, useState } from "react";
import { readDocument, type Attachment } from "../lib/api";
import { useI18n } from "../lib/i18n";
import { pendingQuestion } from "../lib/pending";
import { findPersonalData } from "../lib/personal";
import { Alert } from "./Alert";
import { EffortPicker } from "./EffortPicker";
import { Icon } from "./Icons";
import { Menu } from "./Menu";
import { PiiWarning } from "./PiiWarning";

/** Matches _MAX_QUESTION_LEN in backend/app/api/messages.py. */
export const MAX_LENGTH = 8000;

type ComposerProps = {
  disabled?: boolean;
  /** Resolving to false puts the question back in the box. */
  onSubmit: (content: string) => void | Promise<boolean>;
  attachment: Attachment | null;
  onAttach: (attachment: Attachment | null) => void;
  /** Present while an answer is on its way: the send button becomes a stop button. */
  onStop?: () => void;
  /** Present for a visitor: files need an account, and the draft is kept for after signing in. */
  onNeedSignIn?: () => void;
};

export function Composer({
  disabled = false,
  onSubmit,
  attachment,
  onAttach,
  onStop,
  onNeedSignIn,
}: ComposerProps) {
  const { t } = useI18n();
  const [draft, setDraft] = useState(() => pendingQuestion.read());
  const [found, setFound] = useState<string[]>([]);
  const [reading, setReading] = useState(false);
  const [fileError, setFileError] = useState<string | null>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const picker = useRef<HTMLInputElement>(null);

  const [dragging, setDragging] = useState(false);

  useEffect(() => {
    if (!onNeedSignIn) pendingQuestion.clear();
  }, []);

  // The box is disabled while an answer is written, which drops the focus. Give it back to a
  // keyboard user; on a touch screen that would open the keyboard over the answer.
  const wasDisabled = useRef(disabled);
  useEffect(() => {
    const reopened = wasDisabled.current && !disabled;
    wasDisabled.current = disabled;
    const lost = document.activeElement === document.body || document.activeElement === null;
    if (reopened && lost && window.matchMedia("(pointer: fine)").matches) {
      input.current?.focus({ preventScroll: true });
    }
  }, [disabled]);

  // a file can be dropped anywhere on the page; without this the browser would open it
  const drop = useRef<(file: File | undefined) => void>(() => {});
  drop.current = (file) => {
    if (!disabled && !reading) void pick(file);
  };

  useEffect(() => {
    const hasFiles = (event: DragEvent) => event.dataTransfer?.types.includes("Files") ?? false;
    function over(event: DragEvent) {
      if (!hasFiles(event)) return;
      event.preventDefault();
      setDragging(true);
    }
    function leave(event: DragEvent) {
      if (!event.relatedTarget) setDragging(false);
    }
    function dropped(event: DragEvent) {
      if (!hasFiles(event)) return;
      event.preventDefault();
      setDragging(false);
      drop.current(event.dataTransfer?.files[0]);
    }
    window.addEventListener("dragover", over);
    window.addEventListener("dragleave", leave);
    window.addEventListener("drop", dropped);
    return () => {
      window.removeEventListener("dragover", over);
      window.removeEventListener("dragleave", leave);
      window.removeEventListener("drop", dropped);
    };
  }, []);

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
    if (onNeedSignIn) return onNeedSignIn();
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
    <div className={dragging ? "composer is-dragging" : "composer"}>
      {dragging ? <p className="drop-hint">{t("docDrop")}</p> : null}
      {found.length ? (
        <PiiWarning
          found={found}
          onEdit={() => {
            setFound([]);
            input.current?.focus();
          }}
          onSend={() => void send(true)}
        />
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
        <Menu
          label={t("addMenu")}
          buttonClass="attach-btn text-btn"
          disabled={disabled || reading}
          button={<Icon name="plus" />}
        >
          {(close) => (
            <button
              type="button"
              className="menu-item"
              onClick={() => {
                close();
                if (onNeedSignIn) onNeedSignIn();
                else picker.current?.click();
              }}
            >
              <Icon name="clip" />
              {t("addFiles")}
            </button>
          )}
        </Menu>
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
            if (onNeedSignIn) pendingQuestion.keep(event.target.value);
            setFound([]);
          }}
          onKeyDown={(event) => {
            // the Enter that picks a word in an input method is not a send
            if (event.nativeEvent.isComposing || event.keyCode === 229) return;
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              void send();
            }
          }}
        />
        <EffortPicker />
        {onStop ? (
          <button
            key="stop"
            type="button"
            className="send-btn stop-btn"
            aria-label={t("stop")}
            title={t("stop")}
            onClick={onStop}
          >
            <Icon name="stop" />
          </button>
        ) : (
          <button
            key="send"
            type="button"
            className="send-btn"
            aria-label={t("send")}
            title={t("send")}
            disabled={disabled || reading || !draft.trim()}
            onClick={() => void send()}
          >
            <Icon name="send" />
          </button>
        )}
      </div>
      {draft.length > 7000 ? (
        <div className="composer-count">
          {draft.length}/{MAX_LENGTH}
        </div>
      ) : null}
    </div>
  );
}
