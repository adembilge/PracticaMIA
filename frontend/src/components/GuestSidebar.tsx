import { useI18n } from "../lib/i18n";
import type { AuthMode } from "./AuthForm";
import { Icon } from "./Icons";
import { LangToggle } from "./LangToggle";
import { MarcaDaBollo } from "./MarcaDaBollo";
import { TransitionLink } from "./TransitionLink";

type GuestSidebarProps = {
  hidden: boolean;
  showClose?: boolean;
  onClose?: () => void;
  onAuth: (mode: AuthMode) => void;
};

/** The sidebar before signing in: no chats yet, and the two ways in at the bottom. */
export function GuestSidebar({ hidden, showClose, onClose, onAuth }: GuestSidebarProps) {
  const { t } = useI18n();

  function auth(mode: AuthMode) {
    // on a small screen the drawer makes way for the dialog
    onClose?.();
    onAuth(mode);
  }

  return (
    <aside className={hidden ? "sidebar is-closed" : "sidebar"} inert={hidden}>
      <div className="sidebar-head">
        <span className="brand">
          <MarcaDaBollo size={30} />
          {t("appName")}
        </span>
        <LangToggle />
        {showClose ? (
          <button type="button" className="icon-btn sidebar-close" aria-label={t("close")} onClick={onClose}>
            <Icon name="close" />
          </button>
        ) : null}
      </div>
      <div className="history">
        <span className="label">{t("historyLabel")}</span>
        <p className="history-empty">{t("guestHistory")}</p>
      </div>
      <nav className="side-nav">
        <TransitionLink to="/privacy">
          <Icon name="shield" />
          {t("privacy")}
        </TransitionLink>
        <TransitionLink to="/terms">
          <Icon name="shield" />
          {t("terms")}
        </TransitionLink>
      </nav>
      <div className="guest-auth">
        <button type="button" className="seal block" onClick={() => auth("signIn")}>
          {t("signIn")}
        </button>
        <button type="button" className="btn-ghost block" onClick={() => auth("createAccount")}>
          {t("createAccount")}
        </button>
      </div>
    </aside>
  );
}
