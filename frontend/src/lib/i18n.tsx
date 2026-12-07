import { createContext, useContext, useEffect, useMemo, useState } from "react";

type Lang = "en" | "it";
const KEY = "practica.lang";

const copy: Record<string, { en: string; it: string }> = {
  appName: { en: "PracticaMIA", it: "PracticaMIA" },
  signIn: { en: "Sign in", it: "Entra" },
  createAccount: { en: "Create account", it: "Crea un account" },
  email: { en: "Email", it: "Email" },
  password: { en: "Password", it: "Password" },
  forgot: { en: "Forgot password", it: "Password dimenticata" },
  signOut: { en: "Sign out", it: "Esci" },
  newChat: { en: "New chat", it: "Nuova chat" },
  sources: { en: "Official sources", it: "Fonti ufficiali" },
  account: { en: "Account", it: "Account" },
  privacy: { en: "Privacy", it: "Privacy" },
  deleteAccount: { en: "Delete account", it: "Elimina account" },
  deleteConfirm: {
    en: "This deletes your chats.",
    it: "Questo elimina le tue chat.",
  },
  deleteChat: {
    en: "This deletes this chat.",
    it: "Questo elimina questa chat.",
  },
  send: { en: "Send", it: "Invia" },
  emptyChat: {
    en: "Ask about an Italian public procedure.",
    it: "Chiedi di una procedura della pubblica amministrazione.",
  },
  noSources: {
    en: "No official pages indexed yet.",
    it: "Nessuna pagina ufficiale indicizzata.",
  },
  quota: {
    en: "The daily answer capacity is used. Try again tomorrow.",
    it: "La capacità giornaliera di risposte è esaurita. Riprova domani.",
  },
  disclaimer: {
    en: "PracticaMIA explains published official procedures. It is not a lawyer, a patronato, or a questura. Check the linked page.",
    it: "PracticaMIA spiega procedure ufficiali pubblicate. Non è un avvocato, un patronato o una questura. Controlla la pagina collegata.",
  },
  privacyBody: {
    en: "Do not paste a permit number, codice fiscale, passport number, or a photo of a document. Chats are stored in the EU Supabase project. Deleting the account deletes the chats. Sign-in and sign-up use Cloudflare Turnstile to block bots; Cloudflare receives your IP address and browser details for that check.",
    it: "Non incollare numero di permesso, codice fiscale, numero di passaporto o foto di un documento. Le chat restano nel progetto Supabase nell'UE. Eliminare l'account elimina le chat. L'accesso e la registrazione usano Cloudflare Turnstile per bloccare i bot; per questo controllo Cloudflare riceve il tuo indirizzo IP e i dati del browser.",
  },
  apiDown: { en: "API unreachable", it: "API non raggiungibile" },
  checkEmail: { en: "Check your email", it: "Controlla l'email" },
  badCredentials: {
    en: "Check the email and password.",
    it: "Controlla email e password.",
  },
  save: { en: "Save", it: "Salva" },
  delete: { en: "Delete", it: "Elimina" },
  cancel: { en: "Cancel", it: "Annulla" },
  menu: { en: "Menu", it: "Menu" },
  close: { en: "Close", it: "Chiudi" },
  skipToContent: { en: "Skip to content", it: "Vai al contenuto" },
  loading: { en: "Loading", it: "Caricamento" },
  language: { en: "Language", it: "Lingua" },
  coverLabel: { en: "Case file · Fascicolo", it: "Fascicolo" },
  heroTitle: {
    en: "Italian paperwork, answered from the official page.",
    it: "Burocrazia italiana, con la pagina ufficiale accanto.",
  },
  heroLead: {
    en: "Ask in English or Italian. Each source behind an answer comes with its link.",
    it: "Chiedi in italiano o in inglese. Ogni fonte di una risposta ha il suo link.",
  },
  topicIndexTitle: { en: "Subject index", it: "Indice delle materie" },
  noticeLabel: { en: "Please note", it: "Avvertenza" },
  "topic.immigrazione": { en: "Immigration", it: "Immigrazione" },
  "topic.cittadinanza": { en: "Citizenship", it: "Cittadinanza" },
  "topic.anagrafe": { en: "Civil registry", it: "Anagrafe" },
  "topic.identita_digitale": { en: "Digital identity", it: "Identità digitale" },
  "topic.lavoro_previdenza": { en: "Work and welfare", it: "Lavoro e previdenza" },
  "topic.fisco": { en: "Tax", it: "Fisco" },
  "topic.sanita": { en: "Health care", it: "Sanità" },
  "topic.giustizia": { en: "Justice", it: "Giustizia" },
  "topic.famiglia": { en: "Family", it: "Famiglia" },
  "topic.impresa": { en: "Business", it: "Impresa" },
  "topic.istruzione": { en: "Education", it: "Istruzione" },
  "topic.mobilita": { en: "Driving and vehicles", it: "Mobilità" },
  "topic.casa": { en: "Housing", it: "Casa" },
  showPassword: { en: "Show password", it: "Mostra la password" },
  hidePassword: { en: "Hide password", it: "Nascondi la password" },
  signingIn: { en: "Signing in", it: "Accesso in corso" },
  checkEmailHint: {
    en: "Open the link we sent to continue.",
    it: "Apri il link che abbiamo inviato per continuare.",
  },
  stampSent: { en: "Sent", it: "Inviato" },
  forgotLead: {
    en: "Enter your email to receive a reset link.",
    it: "Inserisci la tua email per ricevere il link di ripristino.",
  },
  privacyLabel: { en: "Information notice", it: "Informativa" },
  historyLabel: { en: "Your files", it: "Le tue pratiche" },
  historyEmpty: { en: "No chats yet.", it: "Nessuna chat." },
  renameChat: { en: "Rename", it: "Rinomina" },
  renameFailed: { en: "The name was not saved.", it: "Il nome non è stato salvato." },
  stampSaved: { en: "Saved", it: "Salvato" },
  confirmLabel: { en: "Please confirm", it: "Conferma richiesta" },
  counterLabel: { en: "Counter · Sportello", it: "Sportello" },
  ticketLabel: { en: "New file", it: "Nuova pratica" },
  chatHeading: { en: "Chat", it: "Chat" },
  questionN: { en: "Question no. {n}", it: "Istanza n. {n}" },
  answerLabel: { en: "Answer", it: "Risposta" },
  answerReady: { en: "The answer is ready.", it: "La risposta è pronta." },
  stampSource: { en: "source cited", it: "fonte citata" },
  stampSources: { en: "sources cited", it: "fonti citate" },
  queueLabel: { en: "Looking up official pages", it: "Consulto le pagine ufficiali" },
  closedSign: { en: "Closed", it: "Chiuso" },
  examplesLabel: { en: "Pre-printed questions", it: "Domande prestampate" },
  questionLabel: { en: "Your question", it: "La tua domanda" },
  composerHint: {
    en: "Enter to send · Shift+Enter for a new line",
    it: "Invio per spedire · Maiusc+Invio per andare a capo",
  },
  retrievedOn: { en: "Retrieved", it: "Acquisito il" },
  officialPortal: { en: "Official portal", it: "Portale ufficiale" },
  opensNewTab: { en: "(opens in a new tab)", it: "(si apre in una nuova scheda)" },
  sourcesSummary: { en: "Sources: {n} · Subjects: {m}", it: "Fonti: {n} · Materie: {m}" },
  sourcesLead: {
    en: "The official sites that answers are drawn from.",
    it: "I siti ufficiali da cui vengono le risposte.",
  },
  statusOk: { en: "Indexed", it: "Acquisita" },
  statusPending: { en: "Pending", it: "In attesa" },
  statusError: { en: "Failed", it: "Errore" },
  lastCrawled: { en: "Read on", it: "Letta il" },
  neverCrawled: { en: "Not read yet", it: "Non ancora letta" },
  accountLabel: { en: "User record", it: "Scheda utente" },
  deleteLead: {
    en: "Deleting the account also deletes every chat. This cannot be undone.",
    it: "Eliminando l'account si eliminano anche tutte le chat. L'azione è definitiva.",
  },
};

const I18nContext = createContext<{
  lang: Lang;
  t: (key: string) => string;
  setLang: (lang: Lang) => void;
} | null>(null);

export function I18nProvider({ children }: { children: React.ReactNode }) {
  const stored = localStorage.getItem(KEY);
  const initial: Lang = stored === "it" ? "it" : "en";
  const [lang, setLangState] = useState<Lang>(initial);
  const value = useMemo(
    () => ({
      lang,
      t: (key: string) => copy[key]?.[lang] ?? key,
      setLang: (next: Lang) => {
        localStorage.setItem(KEY, next);
        setLangState(next);
      },
    }),
    [lang],
  );
  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);
  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n() {
  const value = useContext(I18nContext);
  if (!value) throw new Error("I18nProvider missing");
  return value;
}