import { useEffect, useState } from "react";
import { useI18n } from "../lib/i18n";
import { googleEnabled, supabase } from "../lib/supabase";

/** One button both signs in and signs up: Google creates the account on first use. */
export function GoogleButton() {
  const { t } = useI18n();
  const [shown, setShown] = useState(false);

  useEffect(() => {
    void googleEnabled().then(setShown);
  }, []);

  if (!shown) return null;
  return (
    <button
      type="button"
      className="btn-ghost block google-btn"
      onClick={() =>
        void supabase.auth.signInWithOAuth({
          provider: "google",
          options: { redirectTo: window.location.origin },
        })
      }
    >
      {t("google")}
    </button>
  );
}
