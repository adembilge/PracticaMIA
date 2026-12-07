import { PlainFrame } from "../components/PublicFrame";
import { TransitionLink } from "../components/TransitionLink";
import { useI18n } from "../lib/i18n";

export function PrivacyPage() {
  const { t } = useI18n();
  return (
    <PlainFrame>
      <article className="privacy-sheet form-sheet sheet sheet--pile">
        <header>
          <span className="label">{t("privacyLabel")}</span>
          <h1>{t("privacy")}</h1>
        </header>
        <div className="ruled">
          <p>{t("privacyBody")}</p>
        </div>
      </article>
      <TransitionLink to="/" className="back-link">
        {t("signIn")}
      </TransitionLink>
    </PlainFrame>
  );
}
