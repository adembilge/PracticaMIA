import { FormEvent, useRef, useState } from "react";
import { Alert } from "./Alert";
import { useCaptcha } from "./Captcha";
import { EmailField, PasswordField } from "./Fields";
import { TransitionLink } from "./TransitionLink";
import { useI18n } from "../lib/i18n";
import { shake } from "../lib/motion";
import { openedFromDeadLink, supabase } from "../lib/supabase";

export function LoginForm({ onSignUp }: { onSignUp: () => void }) {
  const { t } = useI18n();
  const captcha = useCaptcha();
  const formRef = useRef<HTMLFormElement>(null);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showBadCredentials, setShowBadCredentials] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setShowBadCredentials(false);
    setSubmitting(true);
    const { error } = await supabase.auth.signInWithPassword({
      email,
      password,
      options: { captchaToken: captcha.token },
    });
    setSubmitting(false);
    captcha.reset();
    if (error) {
      setShowBadCredentials(true);
      if (formRef.current) void shake(formRef.current);
    }
  }

  return (
    <>
      {openedFromDeadLink ? <Alert>{t("linkExpired")}</Alert> : null}
      <form ref={formRef} onSubmit={onSubmit}>
        <EmailField number={1} value={email} onChange={setEmail} />
        <PasswordField
          number={2}
          value={password}
          onChange={setPassword}
          autoComplete="current-password"
        />
        {captcha.widget}
        <button type="submit" className="seal block" disabled={submitting || captcha.blocked}>
          {submitting ? <span className="dots">{t("signingIn")}</span> : t("signIn")}
        </button>
        {showBadCredentials ? <Alert>{t("badCredentials")}</Alert> : null}
      </form>
      <nav className="form-links">
        <button type="button" onClick={onSignUp}>
          {t("createAccount")}
        </button>
        <TransitionLink to="/forgot">{t("forgot")}</TransitionLink>
        <TransitionLink to="/privacy">{t("privacy")}</TransitionLink>
        <TransitionLink to="/terms">{t("terms")}</TransitionLink>
      </nav>
    </>
  );
}
