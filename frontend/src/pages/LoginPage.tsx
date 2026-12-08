import { useState } from "react";
import { AuthForm, type AuthMode } from "../components/AuthForm";
import { PublicFrame } from "../components/PublicFrame";
import { useI18n } from "../lib/i18n";

export function LoginPage() {
  const { t } = useI18n();
  const [mode, setMode] = useState<AuthMode>("signIn");
  return (
    <PublicFrame title={t(mode)}>
      <AuthForm mode={mode} onMode={setMode} />
    </PublicFrame>
  );
}
