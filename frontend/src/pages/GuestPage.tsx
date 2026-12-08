import { useEffect, useRef, useState } from "react";
import { Composer } from "../components/Composer";
import { Icon } from "../components/Icons";
import { LoginForm } from "../components/LoginForm";
import { PlainFrame } from "../components/PublicFrame";
import { QuestionPicker } from "../components/QuestionPicker";
import { TransitionLink } from "../components/TransitionLink";
import { useI18n } from "../lib/i18n";
import { pendingQuestion } from "../lib/pending";
import { useTitle } from "../lib/title";

/** The counter as a visitor sees it: asking anything opens the sign-in dialog. */
export function GuestPage() {
  const { t } = useI18n();
  const [asked, setAsked] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  useTitle(t("newChat"));

  function signIn(question?: string) {
    if (question) pendingQuestion.keep(question);
    setAsked(true);
  }

  useEffect(() => {
    if (asked) dialog.current?.showModal();
  }, [asked]);

  return (
    <PlainFrame
      action={
        <button type="button" className="btn-ghost btn-small" onClick={() => signIn()}>
          {t("signIn")}
        </button>
      }
    >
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
        <TransitionLink to="/privacy">{t("privacy")}</TransitionLink>
      </section>
      <dialog ref={dialog} className="slip" onClose={() => setAsked(false)}>
        <div className="slip-head">
          <h2>{t("signIn")}</h2>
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
        {asked ? <LoginForm /> : null}
      </dialog>
    </PlainFrame>
  );
}
