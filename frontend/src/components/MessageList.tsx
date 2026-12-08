import { useLayoutEffect, useRef, useState } from "react";
import type { ChatMessage } from "../lib/api";
import { TOPIC_EXAMPLES } from "../lib/examples";
import { useI18n } from "../lib/i18n";
import { nudge, stampThud } from "../lib/motion";
import { findPersonalData } from "../lib/personal";
import { useTypewriter } from "../lib/typewriter";
import { Alert } from "./Alert";
import { AnswerActions } from "./AnswerActions";
import { AnswerText } from "./AnswerText";
import { CitationList, visibleCitations } from "./CitationList";
import { MAX_LENGTH } from "./Composer";
import { Icon } from "./Icons";
import { PiiWarning } from "./PiiWarning";
import { RoundStamp } from "./Stamp";

export type UiMessage = ChatMessage & {
  notice?: "quota" | "error" | "stopped";
  /** File name of the PDF sent with a question. Known only until the page is reloaded. */
  attachment?: string;
  /** Server id of a question sent from this page, whose own id is a stand-in. */
  storedId?: string;
  /** The stored question this one was written to replace, kept for a retry. */
  replaces?: string;
};

/** Undefined for a question the server has not stored. */
export function storedIdOf(message: UiMessage): string | undefined {
  return message.storedId ?? (message.id.startsWith("pending-") ? undefined : message.id);
}

type MessageListProps = {
  messages: UiMessage[];
  streamingId: string | null;
  /** Asks the question of a failed turn again. Left out while another is being sent. */
  onRetry?: (question: string) => void;
  /** Replaces a question, and what followed it, with the rewritten one. */
  onEdit?: (id: string, question: string) => void;
  /** Asks a suggested follow-up. Left out while another is being sent. */
  onAsk?: (question: string) => void;
};

export function MessageList({ messages, streamingId, onRetry, onEdit, onAsk }: MessageListProps) {
  const { lang } = useI18n();
  let question = 0;
  let asked = "";
  return (
    <div>
      {messages.map((message, index) => {
        if (message.role === "user") {
          question += 1;
          asked = message.content;
          return (
            <Question
              key={message.id}
              number={question}
              content={message.content}
              attachment={message.attachment}
              later={messages.slice(index + 1).some((row) => row.role === "user")}
              onEdit={onEdit && ((text) => onEdit(message.id, text))}
            />
          );
        }
        const last = index === messages.length - 1;
        const failed = asked;
        return (
          <Answer
            key={message.id}
            message={message}
            number={question}
            streaming={message.id === streamingId}
            onRetry={last && onRetry ? () => onRetry(failed) : undefined}
            followUps={last && onAsk ? followUps(messages, message, lang) : []}
            onAsk={onAsk}
          />
        );
      })}
    </div>
  );
}

/** Ready-made questions on the subject of an answer, so suggesting them costs no tokens. */
function followUps(messages: UiMessage[], answer: UiMessage, lang: "en" | "it"): string[] {
  const topic = visibleCitations(answer.citations).find((item) => item.topic)?.topic;
  const examples = topic ? TOPIC_EXAMPLES[topic]?.[lang] : undefined;
  const asked = new Set(messages.map((row) => row.content));
  return (examples ?? []).filter((example) => !asked.has(example));
}

function Question({
  number,
  content,
  attachment,
  later,
  onEdit,
}: {
  number: number;
  content: string;
  attachment?: string;
  /** Whether other questions follow this one. */
  later: boolean;
  onEdit?: (question: string) => void;
}) {
  const { t } = useI18n();
  const [editing, setEditing] = useState(false);
  return (
    <article className="turn turn--user">
      <div className="perf-stub" aria-hidden="true" />
      <div className="turn-body">
        <span className="label">{t("questionN").replace("{n}", String(number))}</span>
        {editing && onEdit ? (
          <QuestionEditor
            content={content}
            later={later}
            onCancel={() => setEditing(false)}
            onSend={(text) => {
              setEditing(false);
              onEdit(text);
            }}
          />
        ) : (
          <p>{content}</p>
        )}
        {attachment ? (
          <span className="attachment">
            <Icon name="clip" />
            <span className="attachment-name">{attachment}</span>
          </span>
        ) : null}
      </div>
      {onEdit && !editing ? (
        <button
          type="button"
          className="turn-edit text-btn"
          aria-label={t("editQuestion")}
          title={t("editQuestion")}
          onClick={() => setEditing(true)}
        >
          <Icon name="pencil" />
        </button>
      ) : null}
    </article>
  );
}

/** The question rewritten where it stands; sending it replaces the old one. */
function QuestionEditor({
  content,
  later,
  onCancel,
  onSend,
}: {
  content: string;
  later: boolean;
  onCancel: () => void;
  onSend: (text: string) => void;
}) {
  const { t } = useI18n();
  const [draft, setDraft] = useState(content);
  const [found, setFound] = useState<string[]>([]);
  const input = useRef<HTMLTextAreaElement>(null);

  function send(checked = false) {
    const text = draft.trim();
    if (!text) return;
    const risky = checked ? [] : findPersonalData(text);
    setFound(risky);
    if (!risky.length) onSend(text);
  }

  return (
    <div className="turn-editor">
      <textarea
        ref={input}
        autoFocus
        aria-label={t("editQuestion")}
        value={draft}
        maxLength={MAX_LENGTH}
        onFocus={(event) => {
          const end = event.target.value.length;
          event.target.setSelectionRange(end, end);
        }}
        onChange={(event) => {
          setDraft(event.target.value);
          setFound([]);
        }}
        onKeyDown={(event) => {
          if (event.nativeEvent.isComposing || event.keyCode === 229) return;
          if (event.key === "Escape") {
            event.stopPropagation();
            onCancel();
          }
          if (event.key === "Enter" && !event.shiftKey) {
            event.preventDefault();
            send();
          }
        }}
      />
      {found.length ? (
        <PiiWarning
          found={found}
          onEdit={() => {
            setFound([]);
            input.current?.focus();
          }}
          onSend={() => send(true)}
        />
      ) : null}
      {later ? <p className="turn-editor-note">{t("editDrops")}</p> : null}
      <div className="turn-editor-actions">
        <button type="button" className="btn-ghost btn-small" onClick={onCancel}>
          {t("cancel")}
        </button>
        <button
          type="button"
          className="btn-ink btn-small"
          disabled={!draft.trim()}
          onClick={() => send()}
        >
          {t("send")}
        </button>
      </div>
    </div>
  );
}

function Answer({
  message,
  number,
  streaming,
  onRetry,
  followUps,
  onAsk,
}: {
  message: UiMessage;
  number: number;
  streaming: boolean;
  onRetry?: () => void;
  followUps: string[];
  onAsk?: (question: string) => void;
}) {
  const { t } = useI18n();
  const live = message.id.startsWith("pending-assistant-");
  const count = visibleCitations(message.citations).length;
  const { text, typing, skip } = useTypewriter(message.content, live);
  const writing = streaming || typing;
  const end = useRef<HTMLSpanElement>(null);

  // keep the line being typed in view, unless the reader has scrolled up
  useLayoutEffect(() => {
    if (!live || !end.current) return;
    const root = document.documentElement;
    if (root.scrollHeight - root.scrollTop - root.clientHeight < (typing ? 160 : 600)) {
      window.scrollTo({ top: root.scrollHeight });
    }
  }, [live, text, typing]);

  if (message.notice === "quota") {
    return (
      <article className="turn">
        <ClosedSign text={message.content} />
      </article>
    );
  }
  // an answer saved empty by an earlier fault is a failed turn too
  const empty = !streaming && !message.notice && !message.content;
  if (message.notice === "error" || empty) {
    return (
      <article className="turn">
        <Alert>{message.content || t("upstream")}</Alert>
        {onRetry ? (
          <button type="button" className="btn-ghost retry" onClick={onRetry}>
            {t("retry")}
          </button>
        ) : null}
      </article>
    );
  }

  if (message.notice === "stopped") {
    return (
      <article className="turn">
        {message.content ? <AnswerText content={message.content} streaming={false} /> : null}
        <p className="stopped" role="status">
          {t("stopped")}
        </p>
        {onRetry ? (
          <button type="button" className="btn-ghost retry" onClick={onRetry}>
            {t("retry")}
          </button>
        ) : null}
      </article>
    );
  }

  const waiting = streaming && message.content === "";
  return (
    <article className="turn turn--answer" aria-busy={writing}>
      {/* a click anywhere on the sheet finishes the typing; the button below does it by keyboard */}
      <div className={typing ? "answer ruled is-typing" : "answer ruled"} onClick={typing ? skip : undefined}>
        {waiting ? (
          <QueueTicket number={number} />
        ) : (
          <AnswerText content={text} streaming={writing} />
        )}
        {count > 0 && !typing ? <AnswerStamp count={count} animate={live} /> : null}
      </div>
      {typing ? (
        <button type="button" className="skip-btn" onClick={skip}>
          {t("showAll")}
        </button>
      ) : (
        <CitationList citations={message.citations} animateIn={live} />
      )}
      {!writing && message.content ? (
        <AnswerActions content={message.content} citations={visibleCitations(message.citations)} />
      ) : null}
      {!writing && followUps.length > 0 ? (
        <div className="follow-ups" role="group" aria-label={t("followUps")}>
          {followUps.map((example) => (
            <button key={example} type="button" className="chip" onClick={() => onAsk?.(example)}>
              {example}
            </button>
          ))}
        </div>
      ) : null}
      {live && !writing && message.content ? (
        <span className="visually-hidden" role="status">
          {t("answerReady")}
        </span>
      ) : null}
      <span ref={end} />
    </article>
  );
}

function AnswerStamp({ count, animate }: { count: number; animate: boolean }) {
  const { t } = useI18n();
  const stamp = useRef<SVGSVGElement>(null);

  useLayoutEffect(() => {
    const el = stamp.current;
    if (!animate || !el) return;
    void stampThud(el, -7);
    const sheet = el.closest(".answer");
    if (sheet) void nudge(sheet);
  }, [animate]);

  return (
    <RoundStamp
      ref={stamp}
      className="answer-stamp"
      count={count}
      label={t(count === 1 ? "stampSource" : "stampSources")}
      ring={t("appName")}
    />
  );
}

/** The wait for the first token, shown as the counter's queue display. */
function QueueTicket({ number }: { number: number }) {
  const { t } = useI18n();
  const digits = String(number).padStart(3, "0").split("");
  return (
    <div className="queue" role="status">
      <span className="queue-num" aria-hidden="true">
        {digits.map((digit, index) => (
          <span key={index} style={{ animationDelay: `${index * 60}ms` }}>
            {digit}
          </span>
        ))}
      </span>
      <span className="queue-label dots">{t("queueLabel")}</span>
    </div>
  );
}

function ClosedSign({ text }: { text: string }) {
  const { t } = useI18n();
  return (
    <div className="closed" role="alert">
      <div className="closed-hang" aria-hidden="true">
        <svg className="closed-strings" viewBox="0 0 120 28" fill="none" stroke="currentColor">
          <path d="M60 3L8 28M60 3l52 25" />
          <circle cx="60" cy="3" r="2.5" fill="currentColor" />
        </svg>
        <div className="closed-board">{t("closedSign")}</div>
      </div>
      <p>{text}</p>
    </div>
  );
}
