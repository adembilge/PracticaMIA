import { useEffect, useLayoutEffect, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import type { Session } from "@supabase/supabase-js";
import { I18nProvider } from "./lib/i18n";
import { supabase } from "./lib/supabase";
import { LoginPage } from "./pages/LoginPage";
import { RegisterPage } from "./pages/RegisterPage";
import { ForgotPage } from "./pages/ForgotPage";
import { PrivacyPage } from "./pages/PrivacyPage";
import { Shell } from "./components/Shell";
import { MarcaDaBollo } from "./components/MarcaDaBollo";
import { StampFilters } from "./components/StampFilters";
import { ChatPage } from "./pages/ChatPage";
import { SourcesPage } from "./pages/SourcesPage";
import { GlossaryPage } from "./pages/GlossaryPage";
import { AccountPage } from "./pages/AccountPage";

/** A new page starts at its top. A layout effect, so a chat can still scroll to its end after. */
function ScrollToTop() {
  const { pathname } = useLocation();
  useLayoutEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);
  return null;
}

export function App() {
  const [session, setSession] = useState<Session | null | undefined>(undefined);

  useEffect(() => {
    supabase.auth.getSession().then(({ data }) => setSession(data.session));
    const { data } = supabase.auth.onAuthStateChange((_event, next) => setSession(next));
    return () => data.subscription.unsubscribe();
  }, []);

  if (session === undefined) {
    return (
      <div className="boot" aria-busy="true">
        <MarcaDaBollo size={72} />
        <span className="visually-hidden">Loading</span>
      </div>
    );
  }

  return (
    <I18nProvider>
      <StampFilters />
      <BrowserRouter>
        <ScrollToTop />
        <Routes>
          <Route path="/" element={session ? <Navigate to="/app" replace /> : <LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/forgot" element={<ForgotPage />} />
          <Route path="/privacy" element={<PrivacyPage signedIn={Boolean(session)} />} />
          <Route path="/app" element={session ? <Shell /> : <Navigate to="/" replace />}>
            <Route index element={<ChatPage />} />
            <Route path="c/:conversationId" element={<ChatPage />} />
            <Route path="sources" element={<SourcesPage />} />
            <Route path="glossary" element={<GlossaryPage />} />
            <Route path="account" element={<AccountPage />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </I18nProvider>
  );
}