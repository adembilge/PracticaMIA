import { useEffect, useId, useRef, useState } from "react";
import { readPassage, type Citation } from "../lib/api";
import { formatDate } from "../lib/format";
import { useI18n } from "../lib/i18n";
import { Alert } from "./Alert";
import { Icon } from "./Icons";

/** `undefined` while loading, `null` when the passage is no longer stored. */
type State = { text?: string | null; failed?: boolean };

export function PassageDialog({ citation, onClose }: { citation: Citation; onClose: () => void }) {
  const { t, lang } = useI18n();
  const dialog = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const [{ text, failed }, setState] = useState<State>({ text: citation.passage });

  useEffect(() => {
    if (!dialog.current?.open) dialog.current?.showModal();
    // answers saved before the text was kept with them ask for it
    if (citation.passage) return;
    let cancelled = false;
    readPassage(citation.chunk_id).then(
      (next) => !cancelled && setState({ text: next }),
      () => !cancelled && setState({ failed: true }),
    );
    return () => {
      cancelled = true;
    };
  }, [citation.chunk_id, citation.passage]);

  return (
    <dialog ref={dialog} className="slip passage" onClose={onClose} aria-labelledby={titleId}>
      <span className="label">{t("passageLabel")}</span>
      <p className="passage-title" id={titleId}>
        {citation.title}
      </p>
      <p className="label">
        {t("retrievedOn")} {formatDate(citation.fetched_at, lang)}
      </p>
      {failed ? <Alert>{t("passageFailed")}</Alert> : null}
      {text === null ? <p role="status">{t("passageGone")}</p> : null}
      {text === undefined && !failed ? (
        <div className="skeleton" aria-busy="true" aria-label={t("loading")}>
          <span />
          <span />
          <span />
        </div>
      ) : null}
      {text ? (
        // focusable so it can be scrolled from the keyboard
        <blockquote className="passage-text" lang="it" tabIndex={0}>
          {text}
        </blockquote>
      ) : null}
      <div className="dialog-actions">
        <button type="button" className="btn-ghost" onClick={() => dialog.current?.close()}>
          {t("close")}
        </button>
        <a className="btn-ink" href={citation.url} target="_blank" rel="noreferrer">
          <Icon name="external" />
          {t("openPage")}
          <span className="visually-hidden">{t("opensNewTab")}</span>
        </a>
      </div>
    </dialog>
  );
}
