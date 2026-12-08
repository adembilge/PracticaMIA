import { FormEvent, useState } from "react";
import { Alert } from "./Alert";
import { useCaptcha } from "./Captcha";
import { EmailField, PasswordField, SentReceipt } from "./Fields";
import { TransitionLink } from "./TransitionLink";
import { useI18n } from "../lib/i18n";
import { supabase } from "../lib/supabase";

export function RegisterForm({ onSignIn }: { onSignIn: () => void }) {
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
    <>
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
        <button type="button" onClick={onSignIn}>
          {t("signIn")}
        </button>
        <TransitionLink to="/privacy">{t("privacy")}</TransitionLink>
      </nav>
    </>
  );
}
