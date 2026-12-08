import { LoginForm } from "../components/LoginForm";
import { PublicFrame } from "../components/PublicFrame";
import { useI18n } from "../lib/i18n";

export function LoginPage() {
  const { t } = useI18n();
  return (
    <PublicFrame title={t("signIn")}>
      <LoginForm />
    </PublicFrame>
  );
}
