import { FormEvent, useState } from "react";
import { EmailField, SentReceipt } from "../components/Fields";
import { PublicFrame } from "../components/PublicFrame";
import { TransitionLink } from "../components/TransitionLink";
import { useI18n } from "../lib/i18n";
import { supabase } from "../lib/supabase";

export function ForgotPage() {
  const { t } = useI18n();
  const [email, setEmail] = useState("");
  const [showCheckEmail, setShowCheckEmail] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setShowCheckEmail(false);
    setSubmitting(true);
    const { error } = await supabase.auth.resetPasswordForEmail(email, {
      redirectTo: window.location.origin,
    });
    setSubmitting(false);
    if (!error) setShowCheckEmail(true);
  }

  return (
    <PublicFrame title={t("forgot")}>
      {showCheckEmail ? (
        <SentReceipt />
      ) : (
        <form onSubmit={onSubmit}>
          <p className="lead">{t("forgotLead")}</p>
          <EmailField number={1} value={email} onChange={setEmail} />
          <button type="submit" className="seal block" disabled={submitting}>
            {t("forgot")}
          </button>
        </form>
      )}
      <nav className="form-links">
        <TransitionLink to="/">{t("signIn")}</TransitionLink>
        <TransitionLink to="/privacy">{t("privacy")}</TransitionLink>
      </nav>
    </PublicFrame>
  );
}
