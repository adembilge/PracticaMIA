import { useEffect, useLayoutEffect, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import type { Session } from "@supabase/supabase-js";
import { I18nProvider } from "./lib/i18n";
import { openedFromDeadLink, openedFromRecovery, supabase } from "./lib/supabase";
import { GuestPage } from "./pages/GuestPage";
import { LoginPage } from "./pages/LoginPage";
import { ForgotPage } from "./pages/ForgotPage";
import { PrivacyPage } from "./pages/PrivacyPage";
import { TermsPage } from "./pages/TermsPage";
import { Shell } from "./components/Shell";
import { MarcaDaBollo } from "./components/MarcaDaBollo";
import { StampFilters } from "./components/StampFilters";
import { ChatPage } from "./pages/ChatPage";
import { SourcesPage } from "./pages/SourcesPage";
import { AccountPage } from "./pages/AccountPage";
import { ResetPage } from "./pages/ResetPage";

/** A new page starts at its top. A layout effect, so a chat can still scroll to its end after. */
function ScrollToTop() {
  const { pathname } = useLocation();
  useLayoutEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);
  return null;
}

/** The chat for a visitor, except on arrival from a dead link: the sign-in page says why. */
function Landing() {
  // only the entry the page was opened on has the "default" key
  const { key } = useLocation();
  return openedFromDeadLink && key === "default" ? <Navigate to="/login" replace /> : <GuestPage />;
}

export function App() {
  const [session, setSession] = useState<Session | null | undefined>(undefined);

  const [recovering, setRecovering] = useState(openedFromRecovery);

  useEffect(() => {
    supabase.auth.getSession().then(({ data }) => setSession(data.session));
    const { data } = supabase.auth.onAuthStateChange((event, next) => {
      if (event === "PASSWORD_RECOVERY") setRecovering(true);
      if (event === "SIGNED_OUT") setRecovering(false);
      setSession(next);
    });
    return () => data.subscription.unsubscribe();
  }, []);

  if (session === undefined) {
    return (
      <div className="boot" aria-busy="true">
        <MarcaDaBollo size={72} />
        {/* the translations are not loaded yet, so this reads the saved choice itself */}
        <span className="visually-hidden">
          {localStorage.getItem("practica.lang") === "it" ? "Caricamento" : "Loading"}
        </span>
      </div>
    );
  }

  if (recovering && session) {
    return (
      <I18nProvider>
        <StampFilters />
        <BrowserRouter>
          <ResetPage onDone={() => setRecovering(false)} />
        </BrowserRouter>
      </I18nProvider>
    );
  }

  return (
    <I18nProvider>
      <StampFilters />
      <BrowserRouter>
        <ScrollToTop />
        <Routes>
          <Route path="/" element={session ? <Navigate to="/app" replace /> : <Landing />} />
          <Route path="/login" element={session ? <Navigate to="/app" replace /> : <LoginPage />} />
          <Route path="/register" element={<Navigate to="/" replace />} />
          <Route path="/forgot" element={<ForgotPage />} />
          {session ? (
            // signed in, the privacy and terms pages keep the sidebar beside it
            <Route element={<Shell />}>
              <Route path="/app">
                <Route index element={<ChatPage />} />
                <Route path="c/:conversationId" element={<ChatPage />} />
                <Route path="sources" element={<SourcesPage />} />
                <Route path="account" element={<AccountPage />} />
              </Route>
              <Route path="/privacy" element={<PrivacyPage signedIn />} />
              <Route path="/terms" element={<TermsPage signedIn />} />
            </Route>
          ) : (
            <>
              <Route path="/privacy" element={<PrivacyPage signedIn={false} />} />
              <Route path="/terms" element={<TermsPage signedIn={false} />} />
              <Route path="/app/*" element={<Navigate to="/" replace />} />
            </>
          )}
          {/* an address the app does not have would otherwise show an empty page */}
          <Route path="*" element={<Navigate to={session ? "/app" : "/"} replace />} />
        </Routes>
      </BrowserRouter>
    </I18nProvider>
  );
}