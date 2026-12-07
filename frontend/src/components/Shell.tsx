import { useEffect, useRef, useState } from "react";
import { Outlet, useLocation } from "react-router-dom";
import { useI18n } from "../lib/i18n";
import { Icon } from "./Icons";
import { LangToggle } from "./LangToggle";
import { MarcaDaBollo } from "./MarcaDaBollo";
import { Sidebar } from "./Sidebar";

function useMobileSidebar() {
  const query = "(max-width: 800px)";
  const [mobile, setMobile] = useState(() => window.matchMedia(query).matches);
  const [sidebarHidden, setSidebarHidden] = useState(() => window.matchMedia(query).matches);

  useEffect(() => {
    const mq = window.matchMedia(query);
    const onChange = () => {
      setMobile(mq.matches);
      setSidebarHidden(mq.matches);
    };
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, []);

  return { mobile, sidebarHidden, setSidebarHidden };
}

export function Shell() {
  const { t } = useI18n();
  const { pathname } = useLocation();
  const { mobile, sidebarHidden, setSidebarHidden } = useMobileSidebar();
  const menuRef = useRef<HTMLButtonElement>(null);
  const open = mobile && !sidebarHidden;
  const wasOpen = useRef(false);

  useEffect(() => {
    if (mobile) setSidebarHidden(true);
  }, [pathname, mobile, setSidebarHidden]);

  useEffect(() => {
    if (open) document.querySelector<HTMLButtonElement>(".sidebar-close")?.focus();
    else if (wasOpen.current) menuRef.current?.focus();
    wasOpen.current = open;
    if (!open) return;
    function onKey(event: KeyboardEvent) {
      // an open dialog takes Escape for itself
      if (event.key === "Escape" && !document.querySelector("dialog[open]")) {
        setSidebarHidden(true);
      }
    }
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open, setSidebarHidden]);

  const wide = pathname === "/app/sources";

  return (
    <div className="shell">
      <a className="skip-link" href="#content">
        {t("skipToContent")}
      </a>
      <Sidebar
        hidden={mobile && sidebarHidden}
        showClose={open}
        onClose={() => setSidebarHidden(true)}
      />
      {mobile ? (
        <div
          className={open ? "backdrop is-open" : "backdrop"}
          aria-hidden="true"
          onClick={() => setSidebarHidden(true)}
        />
      ) : null}
      <div className="main">
        {mobile ? (
          <header className="topbar">
            <button
              ref={menuRef}
              type="button"
              className="icon-btn"
              aria-label={t("menu")}
              aria-expanded={open}
              onClick={() => setSidebarHidden(false)}
            >
              <Icon name="menu" />
            </button>
            <span className="brand">
              <MarcaDaBollo size={26} />
              {t("appName")}
            </span>
            <LangToggle />
          </header>
        ) : null}
        <main id="content" tabIndex={-1} className={wide ? "page page--wide" : "page"}>
          <Outlet />
        </main>
      </div>
    </div>
  );
}
