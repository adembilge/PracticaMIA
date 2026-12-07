import { useLayoutEffect, useRef } from "react";
import type { ChatMessage } from "../lib/api";
import { formatDate } from "../lib/format";
import { useI18n } from "../lib/i18n";
import { nudge, stampThud } from "../lib/motion";
import { Alert } from "./Alert";
import { AnswerActions } from "./AnswerActions";
import { AnswerText } from "./AnswerText";
import { CitationList, visibleCitations } from "./CitationList";
import { RoundStamp } from "./Stamp";

export type UiMessage = ChatMessage & { notice?: "quota" | "error" };

type MessageListProps = {
  messages: UiMessage[];
  streamingId: string | null;
};

export function MessageList({ messages, streamingId }: MessageListProps) {
  let question = 0;
  let asked = "";
  return (
    <div>
      {messages.map((message) => {
        if (message.role === "user") {
          question += 1;
          asked = message.content;
          return <Question key={message.id} number={question} content={message.content} />;
        }
        return (
          <Answer
            key={message.id}
            message={message}
            number={question}
            question={asked}
            streaming={message.id === streamingId}
          />
        );
      })}
    </div>
  );
}

function Question({ number, content }: { number: number; content: string }) {
  const { t } = useI18n();
  return (
    <article className="turn turn--user">
      <div className="perf-stub" aria-hidden="true" />
      <div className="turn-body">
        <span className="label">{t("questionN").replace("{n}", String(number))}</span>
        <p>{content}</p>
      </div>
    </article>
  );
}

function Answer({
  message,
  number,
  question,
  streaming,
}: {
  message: UiMessage;
  number: number;
  question: string;
  streaming: boolean;
}) {
  const { t, lang } = useI18n();
  const live = message.id.startsWith("pending-assistant-");
  const count = visibleCitations(message.citations).length;

  if (message.notice === "quota") {
    return (
      <article className="turn">
        <ClosedSign text={message.content} />
      </article>
    );
  }
  if (message.notice === "error") {
    return (
      <article className="turn">
        <Alert>{message.content}</Alert>
      </article>
    );
  }

  const waiting = streaming && message.content === "";
  return (
    <article className="turn turn--answer" aria-busy={streaming}>
      <header className="print-only">
        <strong>{t("appName")}</strong>
        <span>
          {t("printDate")} {formatDate(new Date().toISOString(), lang)}
        </span>
        <p>{question}</p>
      </header>
      <div className="answer ruled">
        <span className="label">{t("answerLabel")}</span>
        {waiting ? (
          <QueueTicket number={number} />
        ) : (
          <AnswerText content={message.content} streaming={streaming} />
        )}
        {count > 0 ? <AnswerStamp count={count} animate={live} /> : null}
      </div>
      <CitationList citations={message.citations} animateIn={live} />
      {!streaming && message.content ? (
        <AnswerActions content={message.content} citations={visibleCitations(message.citations)} />
      ) : null}
      <p className="print-only">{t("disclaimer")}</p>
      {live && !streaming && message.content ? (
        <span className="visually-hidden" role="status">
          {t("answerReady")}
        </span>
      ) : null}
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
