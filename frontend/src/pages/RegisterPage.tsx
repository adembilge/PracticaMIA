import { FormEvent, useState } from "react";
import { Alert } from "../components/Alert";
import { useCaptcha } from "../components/Captcha";
import { EmailField, PasswordField, SentReceipt } from "../components/Fields";
import { PublicFrame } from "../components/PublicFrame";
import { TransitionLink } from "../components/TransitionLink";
import { useI18n } from "../lib/i18n";
import { supabase } from "../lib/supabase";

export function RegisterPage() {
  const { t } = useI18n();
  const captcha = useCaptcha();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showBadCredentials, setShowBadCredentials] = useState(false);
  const [showCheckEmail, setShowCheckEmail] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setShowBadCredentials(false);
    setShowCheckEmail(false);
    setSubmitting(true);
    const { error } = await supabase.auth.signUp({
      email,
      password,
      options: { captchaToken: captcha.token },
    });
    setSubmitting(false);
    captcha.reset();
    if (error) {
      setShowBadCredentials(true);
      return;
    }
    setShowCheckEmail(true);
  }

  return (
    <PublicFrame title={t("createAccount")}>
      {showCheckEmail ? (
        <SentReceipt />
      ) : (
        <form onSubmit={onSubmit}>
          <EmailField number={1} value={email} onChange={setEmail} />
          <PasswordField
            number={2}
            value={password}
            onChange={setPassword}
            autoComplete="new-password"
          />
          {captcha.widget}
          <button type="submit" className="seal block" disabled={submitting || captcha.blocked}>
            {t("createAccount")}
          </button>
          {showBadCredentials ? <Alert>{t("badCredentials")}</Alert> : null}
        </form>
      )}
      <nav className="form-links">
        <TransitionLink to="/login">{t("signIn")}</TransitionLink>
        <TransitionLink to="/privacy">{t("privacy")}</TransitionLink>
      </nav>
    </PublicFrame>
  );
}
