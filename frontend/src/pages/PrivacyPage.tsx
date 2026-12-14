import type { CSSProperties } from "react";
import { Icon } from "../components/Icons";
import { PlainFrame } from "../components/PublicFrame";
import { RectStamp } from "../components/Stamp";
import { TransitionLink } from "../components/TransitionLink";
import { useI18n } from "../lib/i18n";
import { useReveal } from "../lib/motion";
import { useTitle } from "../lib/title";
import { CONTACT_EMAIL } from "../lib/contact";

// Made-up values: they only show what gets blacked out.
const REDACTED = [
  { key: "redactPermit", sample: "I00000000" },
  { key: "redactFiscal", sample: "XXXXXX00X00X000X" },
  { key: "redactPassport", sample: "YA0000000" },
  { key: "redactPhoto", sample: "IMG_0000.jpg" },
];
const ROUTE = ["You", "Server", "Search", "Model", "Store"];
const ARTICLES = ["Controller", "Keep", "Why", "File", "Browser", "Bot", "Abroad", "Delete", "Rights"];

function order(index: number): CSSProperties {
  return { "--i": index } as CSSProperties;
}

export function PrivacyPage({ signedIn }: { signedIn: boolean }) {
  const { t } = useI18n();
  const ref = useReveal<HTMLElement>();
  useTitle(t("privacy"));
  const notice = (
      <article className="privacy" ref={ref}>
        <header className="privacy-head sheet sheet--pile">
          <span className="label">{t("privacyLabel")}</span>
          <h1>{t("privacy")}</h1>
          <p>{t("privacyLead")}</p>
          <RectStamp className="privacy-stamp" text={t("appName")} rotate={-8} />
        </header>

        <section className="redact sheet" data-reveal>
          <h2>{t("redactTitle")}</h2>
          <p>{t("redactLead")}</p>
          <ul>
            {REDACTED.map((item, index) => (
              <li key={item.key} style={order(index)}>
                <span>{t(item.key)}</span>
                <span className="redact-value typed" aria-hidden="true">
                  {item.sample}
                </span>
              </li>
            ))}
          </ul>
        </section>

        <section>
          <h2>{t("routeTitle")}</h2>
          <ol className="route">
            {ROUTE.map((stop, index) => (
              <li key={stop} data-reveal style={order(index)}>
                <span className="route-no typed" aria-hidden="true">
                  {index + 1}
                </span>
                <div className="route-card sheet">
                  <h3>{t(`route${stop}`)}</h3>
                  <p>{t(`route${stop}Text`)}</p>
                </div>
              </li>
            ))}
          </ol>
        </section>

        <div className="articles sheet sheet--pile">
          {ARTICLES.map((name, index) => (
            <section key={name} className="ruled" data-reveal>
              <span className="label">
                {t("artLabel")} {index + 1}
              </span>
              <h2>{t(`art${name}Title`)}</h2>
              <p>{t(`art${name}Body`).replaceAll("{email}", CONTACT_EMAIL)}</p>
            </section>
          ))}
        </div>
      </article>
  );
  if (signedIn) return notice;
  return (
    <PlainFrame
      action={
        <TransitionLink to="/login" className="btn-ghost btn-small">
          <Icon name="back" />
          {t("signIn")}
        </TransitionLink>
      }
    >
      {notice}
    </PlainFrame>
  );
}
