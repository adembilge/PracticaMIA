import type { CSSProperties, ReactNode } from "react";
import { useI18n } from "../lib/i18n";
import { TOPIC_ORDER, topicLabel } from "../lib/topics";
import { LangToggle } from "./LangToggle";
import { MarcaDaBollo } from "./MarcaDaBollo";
import { TransitionLink } from "./TransitionLink";

function Bar() {
  const { t } = useI18n();
  return (
    <header className="public-bar">
      <TransitionLink to="/" className="brand">
        <MarcaDaBollo size={40} />
        {t("appName")}
      </TransitionLink>
      <LangToggle />
    </header>
  );
}

function TopicIndex() {
  const { t } = useI18n();
  return (
    <ol className="topic-index">
      {TOPIC_ORDER.map((topic, index) => (
        <li key={topic} style={{ "--i": index } as CSSProperties}>
          <span>{topicLabel(t, topic)}</span>
          <span className="num">{String(index + 1).padStart(2, "0")}</span>
        </li>
      ))}
    </ol>
  );
}

/** Cover of the case file on the left, the form to fill in on the right. */
export function PublicFrame({ title, children }: { title: string; children: ReactNode }) {
  const { t } = useI18n();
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

export function PlainFrame({ children }: { children: ReactNode }) {
  return (
    <div className="public">
      <Bar />
      <main className="public-narrow">{children}</main>
    </div>
  );
}
