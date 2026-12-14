import { Icon } from "../components/Icons";
import { PlainFrame } from "../components/PublicFrame";
import { RectStamp } from "../components/Stamp";
import { TransitionLink } from "../components/TransitionLink";
import { CONTACT_EMAIL } from "../lib/contact";
import { useI18n } from "../lib/i18n";
import { useReveal } from "../lib/motion";
import { useTitle } from "../lib/title";

const ARTICLES = ["What", "Check", "Account", "Use", "Liability", "Change"];

export function TermsPage({ signedIn }: { signedIn: boolean }) {
  const { t } = useI18n();
  const ref = useReveal<HTMLElement>();
  useTitle(t("terms"));
  const terms = (
    <article className="privacy" ref={ref}>
      <header className="privacy-head sheet sheet--pile">
        <span className="label">{t("termsLabel")}</span>
        <h1>{t("terms")}</h1>
        <p>{t("termsLead")}</p>
        <RectStamp className="privacy-stamp" text={t("appName")} rotate={-8} />
      </header>

      <div className="articles sheet sheet--pile">
        {ARTICLES.map((name, index) => (
          <section key={name} className="ruled" data-reveal>
            <span className="label">
              {t("artLabel")} {index + 1}
            </span>
            <h2>{t(`terms${name}Title`)}</h2>
            <p>{t(`terms${name}Body`).replaceAll("{email}", CONTACT_EMAIL)}</p>
          </section>
        ))}
        <p className="label">{t("termsUpdated")}</p>
      </div>
      <p>
        <TransitionLink to="/privacy">{t("privacy")}</TransitionLink>
      </p>
    </article>
  );
  if (signedIn) return terms;
  return (
    <PlainFrame
      action={
        <TransitionLink to="/login" className="btn-ghost btn-small">
          <Icon name="back" />
          {t("signIn")}
        </TransitionLink>
      }
    >
      {terms}
    </PlainFrame>
  );
}
