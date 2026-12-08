import { useEffect, useRef, useState } from "react";
import { AuthForm, type AuthMode } from "../components/AuthForm";
import { Composer } from "../components/Composer";
import { GuestSidebar } from "../components/GuestSidebar";
import { Icon } from "../components/Icons";
import { QuestionPicker } from "../components/QuestionPicker";
import { Shell } from "../components/Shell";
import { useI18n } from "../lib/i18n";
import { pendingQuestion } from "../lib/pending";
import { useTitle } from "../lib/title";

/** The counter as a visitor sees it: asking anything opens the sign-in dialog. */
export function GuestPage() {
  const { t } = useI18n();
  const [auth, setAuth] = useState<AuthMode | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  useTitle(t("newChat"));

  function signIn(question?: string) {
    if (question) pendingQuestion.keep(question);
    setAuth("signIn");
  }

  useEffect(() => {
    if (auth && !dialog.current?.open) dialog.current?.showModal();
  }, [auth]);

  return (
    <Shell sidebar={(props) => <GuestSidebar {...props} onAuth={setAuth} />}>
      <section className="counter">
        <h1>{t("emptyChat")}</h1>
        <p className="topic-hint">{t("guestHint")}</p>
        <Composer
          // false keeps the question in the box, behind the dialog
          onSubmit={async (question) => {
            signIn(question);
            return false;
          }}
          onNeedSignIn={() => signIn()}
          attachment={null}
          onAttach={() => {}}
        />
        <QuestionPicker disabled={false} ask={signIn} />
        <p className="disclaimer">{t("disclaimer")}</p>
      </section>
      <dialog ref={dialog} className="slip" onClose={() => setAuth(null)}>
        <div className="slip-head">
          <h2>{t(auth ?? "signIn")}</h2>
          <button
            type="button"
            className="icon-btn"
            aria-label={t("close")}
            onClick={() => dialog.current?.close()}
          >
            <Icon name="close" />
          </button>
        </div>
        {/* mounted only while open, so the captcha loads when it is needed */}
        {auth ? <AuthForm mode={auth} onMode={setAuth} /> : null}
      </dialog>
    </Shell>
  );
}
