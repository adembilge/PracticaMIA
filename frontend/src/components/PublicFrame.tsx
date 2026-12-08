import { useState, type CSSProperties, type ReactNode } from "react";
import { TOPIC_EXAMPLES } from "../lib/examples";
import { useI18n } from "../lib/i18n";
import { pendingQuestion } from "../lib/pending";
import { useTitle } from "../lib/title";
import { TOPIC_ORDER, topicLabel } from "../lib/topics";
import { LangToggle } from "./LangToggle";
import { MarcaDaBollo } from "./MarcaDaBollo";
import { TransitionLink } from "./TransitionLink";

function Bar({ action }: { action?: ReactNode }) {
  const { t } = useI18n();
  return (
    <header className={action ? "public-bar public-bar--sticky" : "public-bar"}>
      <TransitionLink to="/" className="brand">
        <MarcaDaBollo size={40} />
        {t("appName")}
      </TransitionLink>
      <div className="public-actions">
        {action}
        <LangToggle />
      </div>
    </header>
  );
}

function TopicIndex() {
  const { t, lang } = useI18n();
  const [open, setOpen] = useState<string | null>(null);
  const [kept, setKept] = useState(() => pendingQuestion.read());
  const examples = open ? TOPIC_EXAMPLES[open]?.[lang] : undefined;

  function pick(question: string) {
    pendingQuestion.keep(question);
    setKept(question);
  }

  return (
    <>
      <ol className="topic-index">
        {TOPIC_ORDER.map((topic, index) => (
          <li key={topic} style={{ "--i": index } as CSSProperties}>
            <button
              type="button"
              aria-expanded={open === topic}
              onClick={() => setOpen(open === topic ? null : topic)}
            >
              <span>{topicLabel(t, topic)}</span>
              <span className="num">{String(index + 1).padStart(2, "0")}</span>
            </button>
          </li>
        ))}
      </ol>
      {examples ? (
        <div className="topic-examples" key={open}>
          <span className="label">{topicLabel(t, open!)}</span>
          {examples.map((question) => (
            <button
              key={question}
              type="button"
              aria-pressed={kept === question}
              onClick={() => pick(question)}
            >
              {question}
            </button>
          ))}
          {examples.includes(kept) ? <p role="status">{t("topicKept")}</p> : null}
        </div>
      ) : (
        <p className="topic-hint">{t("topicHint")}</p>
      )}
    </>
  );
}

/** Cover of the case file on the left, the form to fill in on the right. */
export function PublicFrame({ title, children }: { title: string; children: ReactNode }) {
  const { t } = useI18n();
  useTitle(title);
  const wide = window.matchMedia("(min-width: 901px)").matches;
  return (
    <div className="public">
      <Bar />
      <main className="public-grid">
        <div className="cover-head">
          <span className="label">{t("coverLabel")}</span>
          <h1>{t("heroTitle")}</h1>
          <p>{t("heroLead")}</p>
        </div>
        <section className="form-sheet sheet sheet--pile">
          <h2>{title}</h2>
          {children}
        </section>
        <details className="cover-index" open={wide}>
          <summary className="label">{t("topicIndexTitle")}</summary>
          <span className="label">{t("topicIndexTitle")}</span>
          <TopicIndex />
        </details>
        <aside className="cover-note note">
          <span className="label">{t("noticeLabel")}</span>
          {t("disclaimer")}
        </aside>
      </main>
    </div>
  );
}

export function PlainFrame({ action, children }: { action?: ReactNode; children: ReactNode }) {
  return (
    <div className="public">
      <Bar action={action} />
      <main className="public-narrow">{children}</main>
    </div>
  );
}
