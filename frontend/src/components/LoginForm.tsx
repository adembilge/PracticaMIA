import { FormEvent, useRef, useState } from "react";
import { Alert } from "./Alert";
import { useCaptcha } from "./Captcha";
import { EmailField, PasswordField } from "./Fields";
import { TransitionLink } from "./TransitionLink";
import { useI18n } from "../lib/i18n";
import { shake } from "../lib/motion";
import { openedFromDeadLink, supabase } from "../lib/supabase";

// the other failures are not about what was typed
const ERRORS: Record<string, string> = {
  email_not_confirmed: "checkEmailHint",
  over_request_rate_limit: "tooManyTries",
  captcha_failed: "captchaFailed",
};

export function LoginForm({ onSignUp }: { onSignUp: () => void }) {
  const { t } = useI18n();
  const captcha = useCaptcha();
  const formRef = useRef<HTMLFormElement>(null);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [failure, setFailure] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setFailure(null);
    setSubmitting(true);
    const { error } = await supabase.auth.signInWithPassword({
      email,
      password,
      options: { captchaToken: captcha.token },
    });
    setSubmitting(false);
    captcha.reset();
    if (error) {
      setFailure(ERRORS[error.code ?? ""] ?? "badCredentials");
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
        {failure ? <Alert>{t(failure)}</Alert> : null}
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
