import { FormEvent, useState } from "react";
import { useI18n } from "../lib/i18n";
import { supabase } from "../lib/supabase";
import { Alert } from "./Alert";
import { PasswordField } from "./Fields";

const ERRORS: Record<string, string> = {
  same_password: "passwordSame",
  weak_password: "passwordWeak",
};

/** Sets a new password for whoever is signed in, which a reset link also does. */
export function NewPasswordForm({ onSaved }: { onSaved?: () => void }) {
  const { t } = useI18n();
  const [password, setPassword] = useState("");
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    setSaved(false);
    setError(null);
    const { error: failed } = await supabase.auth.updateUser({ password });
    setSaving(false);
    if (failed) {
      setError(ERRORS[failed.code ?? ""] ?? "passwordFailed");
      return;
    }
    setPassword("");
    setSaved(true);
    onSaved?.();
  }

  return (
    <form onSubmit={onSubmit}>
      <PasswordField
        label={t("newPassword")}
        value={password}
        onChange={(value) => {
          setPassword(value);
          setSaved(false);
        }}
        autoComplete="new-password"
      />
      {error ? <Alert>{t(error)}</Alert> : null}
      <button type="submit" className="btn-ghost" disabled={saving}>
        {t("savePassword")}
      </button>
      <p className="saved-note" role="status">
        {saved ? t("passwordSaved") : ""}
      </p>
    </form>
  );
}
