import { NewPasswordForm } from "../components/NewPasswordForm";
import { PlainFrame } from "../components/PublicFrame";
import { useI18n } from "../lib/i18n";
import { useTitle } from "../lib/title";

/** Shown in place of the app to someone who arrived by a password reset link. */
export function ResetPage({ onDone }: { onDone: () => void }) {
  const { t } = useI18n();
  useTitle(t("newPassword"));
  return (
    <PlainFrame>
      <section className="account-sheet reset-sheet sheet sheet--pile">
        <h1>{t("newPassword")}</h1>
        <p className="lead">{t("resetLead")}</p>
        <NewPasswordForm onSaved={onDone} />
        <button type="button" className="btn-ghost btn-small" onClick={onDone}>
          {t("resetSkip")}
        </button>
      </section>
    </PlainFrame>
  );
}
