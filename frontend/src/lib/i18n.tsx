import { createContext, useContext, useEffect, useMemo, useState } from "react";

type Lang = "en" | "it";
const KEY = "practica.lang";

const copy: Record<string, { en: string; it: string }> = {
  appName: { en: "PracticaMIA", it: "PracticaMIA" },
  signIn: { en: "Sign in", it: "Entra" },
  guestHint: {
    en: "Sign in to get an answer. Your question is kept.",
    it: "Entra per avere una risposta. La domanda resta salvata.",
  },
  createAccount: { en: "Sign up", it: "Registrati" },
  google: { en: "Continue with Google", it: "Continua con Google" },
  guestHistory: {
    en: "Sign in to keep your questions here.",
    it: "Entra per ritrovare qui le tue domande.",
  },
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
    en: "A guide to official procedures, not legal advice. Confirm the details on the linked page.",
    it: "Una guida alle procedure ufficiali, non una consulenza legale. Verifica i dettagli sulla pagina collegata.",
  },
  apiDown: { en: "API unreachable", it: "API non raggiungibile" },
  "apiError.not_found": {
    en: "It was not found. Reload the page.",
    it: "Non è stato trovato. Ricarica la pagina.",
  },
  "apiError.rate_limited": {
    en: "Too many requests. Wait a minute.",
    it: "Troppe richieste. Aspetta un minuto.",
  },
  "apiError.unconfirmed": {
    en: "Confirm your email address first: open the link we sent you.",
    it: "Conferma prima il tuo indirizzo email: apri il link che ti abbiamo inviato.",
  },
  "docError.unconfirmed": {
    en: "Confirm your email address first: open the link we sent you.",
    it: "Conferma prima il tuo indirizzo email: apri il link che ti abbiamo inviato.",
  },
  "apiError.too_large": { en: "The request is too large.", it: "La richiesta è troppo grande." },
  "apiError.upstream": {
    en: "The service is unavailable. Try again.",
    it: "Il servizio non è disponibile. Riprova.",
  },
  "apiError.error": {
    en: "Something went wrong. Try again.",
    it: "Qualcosa è andato storto. Riprova.",
  },
  upstream: {
    en: "The answer could not be written. Try again.",
    it: "Non è stato possibile scrivere la risposta. Riprova.",
  },
  forgotFailed: {
    en: "The email was not sent. Try again in a few minutes.",
    it: "L'email non è stata inviata. Riprova tra qualche minuto.",
  },
  tooManyTries: {
    en: "Too many attempts. Try again in a few minutes.",
    it: "Troppi tentativi. Riprova tra qualche minuto.",
  },
  captchaFailed: {
    en: "The verification check did not pass. Try again.",
    it: "La verifica di sicurezza non è riuscita. Riprova.",
  },
  piiIban: { en: "This looks like an IBAN.", it: "Sembra un IBAN." },
  piiEmail: { en: "This looks like an email address.", it: "Sembra un indirizzo email." },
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
    en: "Ask in your language; answers are in English or Italian. Each source behind an answer comes with its link.",
    it: "Chiedi nella tua lingua; le risposte sono in italiano o in inglese. Ogni fonte di una risposta ha il suo link.",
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
  terms: {
    en: "Terms of use",
    it: "Condizioni d'uso",
  },
  termsLabel: {
    en: "Terms of use",
    it: "Condizioni d'uso",
  },
  termsLead: {
    en: "The rules for using PracticaMIA, in plain words.",
    it: "Le regole per usare PracticaMIA, in parole semplici.",
  },
  termsWhatTitle: {
    en: "What PracticaMIA is",
    it: "Che cos'è PracticaMIA",
  },
  termsWhatBody: {
    en: "A free guide to Italian official procedures. A model writes each answer from official pages, and the answer links to the pages it used. PracticaMIA is not a public office, a lawyer or an adviser, and it is not connected to the offices whose pages it reads.",
    it: "Una guida gratuita alle procedure ufficiali italiane. Un modello scrive ogni risposta a partire da pagine ufficiali e la risposta rimanda alle pagine usate. PracticaMIA non è un ufficio pubblico, un avvocato o un consulente, e non è collegata agli uffici di cui legge le pagine.",
  },
  termsCheckTitle: {
    en: "Check before you act",
    it: "Verifica prima di agire",
  },
  termsCheckBody: {
    en: "An answer can be wrong, out of date or incomplete, and rules and amounts change. It is information, not legal advice. Open the page it links to and confirm with the office before you submit an application, pay a fee or rely on a deadline.",
    it: "Una risposta può essere sbagliata, superata o incompleta, e regole e importi cambiano. È un'informazione, non una consulenza legale. Apri la pagina collegata e conferma con l'ufficio prima di presentare una domanda, pagare un importo o fare affidamento su una scadenza.",
  },
  termsAccountTitle: {
    en: "Your account",
    it: "Il tuo account",
  },
  termsAccountBody: {
    en: "You need to be at least 14 years old. Give a real email address, keep your sign-in to yourself and tell us if someone else has used it. You can delete the account at any time.",
    it: "Devi avere almeno 14 anni. Indica un indirizzo email reale, non dare a nessuno i tuoi dati di accesso e dicci se qualcun altro li ha usati. Puoi eliminare l'account in qualsiasi momento.",
  },
  termsUseTitle: {
    en: "How to use it",
    it: "Come usarlo",
  },
  termsUseBody: {
    en: "Ask about your own situation. Do not write the documents' numbers or anyone else's personal data in the chat, do not try to break or overload the service, and do not use it to collect its answers in bulk. Each account has a daily limit on questions, and the service has one for everyone together.",
    it: "Fai domande sulla tua situazione. Non scrivere nella chat i numeri dei documenti né dati personali di altri, non cercare di danneggiare o sovraccaricare il servizio e non usarlo per raccoglierne le risposte in blocco. Ogni account ha un limite giornaliero di domande, e il servizio ne ha uno per tutti insieme.",
  },
  termsLiabilityTitle: {
    en: "What we promise",
    it: "Cosa promettiamo",
  },
  termsLiabilityBody: {
    en: "The service is offered as it is, free, with no promise that it is always available or always right. To the extent the law allows, PracticaMIA is not liable for a loss that comes from acting on an answer. Nothing here limits a right that the law gives you and that cannot be waived.",
    it: "Il servizio è offerto così com'è, gratuitamente, senza promessa che sia sempre disponibile o sempre corretto. Nei limiti consentiti dalla legge, PracticaMIA non risponde di un danno derivato dall'aver agito sulla base di una risposta. Nulla qui limita un diritto che la legge ti riconosce e a cui non si può rinunciare.",
  },
  termsChangeTitle: {
    en: "Changes and law",
    it: "Modifiche e legge applicabile",
  },
  termsChangeBody: {
    en: "We may change the service or these terms; the date below is the last change. Italian law applies, and a consumer keeps the court the law gives them. Questions: {email}. Your data is explained in the information notice.",
    it: "Possiamo modificare il servizio o queste condizioni; la data qui sotto indica l'ultima modifica. Si applica la legge italiana, e il consumatore mantiene il foro che la legge gli riconosce. Domande: {email}. Dei tuoi dati si parla nell'informativa.",
  },
  termsUpdated: {
    en: "Last changed: 14 December 2026",
    it: "Ultima modifica: 14 dicembre 2026",
  },
  privacyLabel: { en: "Information notice", it: "Informativa" },
  privacyLead: {
    en: "What happens to what you type, in plain words.",
    it: "Che fine fa quello che scrivi, in parole semplici.",
  },
  redactTitle: {
    en: "Never write these in the chat",
    it: "Non scrivere mai questi dati nella chat",
  },
  redactLead: {
    en: "The answers do not need them.",
    it: "Per le risposte non servono.",
  },
  redactPermit: {
    en: "Residence permit number",
    it: "Numero del permesso di soggiorno",
  },
  redactFiscal: {
    en: "Codice fiscale",
    it: "Codice fiscale",
  },
  redactPassport: {
    en: "Passport number",
    it: "Numero di passaporto",
  },
  redactPhoto: {
    en: "A photo of a document",
    it: "La foto di un documento",
  },
  routeTitle: {
    en: "Where your question goes",
    it: "Dove va la tua domanda",
  },
  routeYou: {
    en: "Your browser",
    it: "Il tuo browser",
  },
  routeYouText: {
    en: "You write the question.",
    it: "Scrivi la domanda.",
  },
  routeServer: {
    en: "Our server, on Render",
    it: "Il nostro server, su Render",
  },
  routeServerText: {
    en: "Checks your sign-in and your daily limit, and reads the text of a PDF you attach.",
    it: "Controlla l'accesso e il limite giornaliero, e legge il testo di un PDF allegato.",
  },
  routeSearch: {
    en: "Cloudflare Workers AI",
    it: "Cloudflare Workers AI",
  },
  routeSearchText: {
    en: "Receives the question, and the start of an attached PDF, to search the official pages.",
    it: "Riceve la domanda, e l'inizio di un PDF allegato, per cercare nelle pagine ufficiali.",
  },
  routeModel: {
    en: "Vercel AI Gateway and Groq",
    it: "Vercel AI Gateway e Groq",
  },
  routeModelText: {
    en: "Receives the question, recent messages of that chat, official passages and the text of an attached PDF. Vercel passes them to Groq, which writes the answer.",
    it: "Riceve la domanda, i messaggi recenti di quella chat, i brani ufficiali e il testo di un PDF allegato. Vercel li passa a Groq, che scrive la risposta.",
  },
  routeStore: {
    en: "Supabase, in the EU",
    it: "Supabase, nell'UE",
  },
  routeStoreText: {
    en: "Keeps the chat until you delete it.",
    it: "Conserva la chat finché non la elimini.",
  },
  artKeepTitle: {
    en: "What is kept",
    it: "Cosa conserviamo",
  },
  artKeepBody: {
    en: "Your email, your chats (questions, answers, source links, titles and the official passages cited) and how many questions you asked each day. Sign-in is handled by Supabase Auth. If you sign in with Google, Google gives it your email, name and profile picture, kept with your account.",
    it: "La tua email, le tue chat (domande, risposte, link alle fonti, titoli e i brani ufficiali citati) e quante domande hai fatto ogni giorno. L'accesso è gestito da Supabase Auth. Se entri con Google, Google gli comunica email, nome e foto del profilo, conservati con il tuo account.",
  },
  artFileTitle: {
    en: "Attached documents",
    it: "Documenti allegati",
  },
  artFileBody: {
    en: "A PDF and its text are not stored. Codice fiscale, passport and permit numbers, IBAN and email addresses are hidden by an automatic check that can miss some; names, addresses and the rest are sent as written. The answer is saved with the chat and can repeat what the document says.",
    it: "Il PDF e il suo testo non vengono conservati. Codice fiscale, numeri di passaporto e di permesso, IBAN ed email sono oscurati da un controllo automatico che può non riconoscerli tutti; nomi, indirizzi e il resto vengono inviati così come sono. La risposta resta nella chat e può ripetere quello che dice il documento.",
  },
  artBrowserTitle: {
    en: "What stays in your browser",
    it: "Cosa resta nel tuo browser",
  },
  artBrowserBody: {
    en: "Your sign-in session and your language choice. PracticaMIA adds no advertising or analytics trackers.",
    it: "La sessione di accesso e la lingua scelta. PracticaMIA non aggiunge tracciatori pubblicitari o statistici.",
  },
  artBotTitle: {
    en: "The bot check",
    it: "Il controllo anti-bot",
  },
  artBotBody: {
    en: "Sign-in and sign-up by email, and password reset, use Cloudflare Turnstile to block bots. Cloudflare receives your IP address and browser details for that check.",
    it: "Accesso e registrazione via email, e ripristino della password, usano Cloudflare Turnstile per bloccare i bot. Per questo controllo Cloudflare riceve il tuo indirizzo IP e i dati del browser.",
  },
  artDeleteTitle: {
    en: "How to delete",
    it: "Come cancellare",
  },
  artDeleteBody: {
    en: "Cut a single chat from the list, or delete the account to remove it with every chat. Logs and backups held by the providers above follow their own policies.",
    it: "Elimina una singola chat dall'elenco, oppure l'account per rimuoverlo con tutte le chat. Log e copie di sicurezza dei fornitori qui sopra seguono le loro regole.",
  },
  artControllerTitle: {
    en: "Who is responsible",
    it: "Chi è il titolare",
  },
  artControllerBody: {
    en: "PracticaMIA decides why and how your data is used. Write to {email} about your data, or to ask for any of what is listed under your rights.",
    it: "PracticaMIA decide perché e come vengono usati i tuoi dati. Scrivi a {email} per i tuoi dati, o per chiedere quanto elencato tra i tuoi diritti.",
  },
  artWhyTitle: {
    en: "Why we may use it",
    it: "Perché possiamo usarli",
  },
  artWhyBody: {
    en: "To give you the service you asked for: the account, the chat and the answers. And for our legitimate interest in keeping the service safe, which is the daily limit, the bot check and the one line kept for each question, without its text or your name. We do not sell data and we do not use your chats to train a model.",
    it: "Per darti il servizio che hai chiesto: l'account, la chat e le risposte. E per il nostro legittimo interesse a tenere il servizio sicuro: il limite giornaliero, il controllo anti-bot e la riga conservata per ogni domanda, senza il suo testo né il tuo nome. Non vendiamo i dati e non usiamo le tue chat per addestrare un modello.",
  },
  artAbroadTitle: {
    en: "Outside the EU",
    it: "Fuori dall'UE",
  },
  artAbroadBody: {
    en: "The stored chats are in the EU. The providers that read a question to answer it, Cloudflare, Vercel and Groq, may handle it outside the EU, and Google does when you sign in with it. Each describes its own safeguards for that in its terms.",
    it: "Le chat conservate sono nell'UE. I fornitori che leggono una domanda per rispondere, Cloudflare, Vercel e Groq, possono trattarla fuori dall'UE, e lo fa anche Google se entri con Google. Ciascuno descrive nelle proprie condizioni le tutele che applica.",
  },
  artRightsTitle: {
    en: "Your rights",
    it: "I tuoi diritti",
  },
  artRightsBody: {
    en: "You can ask to see your data, correct it, delete it, limit its use, receive a copy you can carry elsewhere, or object to its use. Delete chats and the account yourself at any time, or write to {email}. If you think we have got it wrong, you can complain to the Italian data protection authority, the Garante per la protezione dei dati personali, at garanteprivacy.it.",
    it: "Puoi chiedere di vedere i tuoi dati, correggerli, cancellarli, limitarne l'uso, riceverne una copia da portare altrove o opporti al loro uso. Elimini chat e account da solo in qualsiasi momento, oppure scrivi a {email}. Se ritieni che abbiamo sbagliato, puoi fare reclamo al Garante per la protezione dei dati personali, su garanteprivacy.it.",
  },
  artLabel: {
    en: "Art.",
    it: "Art.",
  },
  backToChat: {
    en: "Back to the chat",
    it: "Torna alla chat",
  },
  copy: {
    en: "Copy",
    it: "Copia",
  },
  copied: {
    en: "Copied",
    it: "Copiato",
  },
  copyFailed: {
    en: "Not copied",
    it: "Non copiato",
  },
  searchChats: {
    en: "Search chats",
    it: "Cerca nelle chat",
  },
  searching: { en: "Searching", it: "Ricerca in corso" },
  searchFailed: {
    en: "Only titles were searched.",
    it: "La ricerca è stata fatta solo nei titoli.",
  },
  searchNone: {
    en: "No matching chat.",
    it: "Nessuna chat trovata.",
  },
  topicHint: {
    en: "Pick a subject to see sample questions.",
    it: "Scegli una materia per vedere domande di esempio.",
  },
  topicKept: {
    en: "Sign in and it will be waiting in the question box.",
    it: "Accedi e la troverai nel campo della domanda.",
  },
  piiTitle: {
    en: "Check before sending",
    it: "Controlla prima di inviare",
  },
  piiFiscal: {
    en: "This looks like a codice fiscale.",
    it: "Sembra un codice fiscale.",
  },
  piiDocument: {
    en: "This looks like an identity card, passport or permit number.",
    it: "Sembra un numero di carta d'identità, di passaporto o di permesso.",
  },
  piiAdvice: {
    en: "The answer does not need it.",
    it: "Per la risposta non serve.",
  },
  piiEdit: {
    en: "Edit",
    it: "Modifica",
  },
  piiSend: {
    en: "Send anyway",
    it: "Invia comunque",
  },
  retry: { en: "Try again", it: "Riprova" },
  addMenu: { en: "Add", it: "Aggiungi" },
  addFiles: { en: "Upload or add files", it: "Carica o aggiungi file" },
  effort: { en: "Effort", it: "Impegno" },
  effortLow: { en: "Low", it: "Basso" },
  effortMedium: { en: "Medium", it: "Medio" },
  effortHigh: { en: "High", it: "Alto" },
  docRemove: { en: "Remove the document", it: "Rimuovi il documento" },
  docReading: { en: "Reading the document", it: "Leggo il documento" },
  docTruncated: {
    en: "Only the beginning of this document is read.",
    it: "Di questo documento viene letto solo l'inizio.",
  },
  docNote: {
    en: "Its text is sent with your questions in this chat and the file is not saved. Names and addresses are not hidden.",
    it: "Il testo accompagna le domande di questa chat e il file non viene salvato. Nomi e indirizzi non vengono oscurati.",
  },
  "docError.too_large": { en: "The PDF is larger than 4 MB.", it: "Il PDF supera i 4 MB." },
  "docError.not_pdf": {
    en: "Only PDF files can be attached.",
    it: "Si possono allegare solo file PDF.",
  },
  "docError.unreadable": {
    en: "The PDF could not be read. It may be damaged or protected by a password.",
    it: "Non è stato possibile leggere il PDF. Può essere danneggiato o protetto da password.",
  },
  "docError.no_text": {
    en: "No text found in this PDF. Scanned pages and photos are not supported yet.",
    it: "Nessun testo in questo PDF. Scansioni e foto non sono ancora supportate.",
  },
  "docError.failed": {
    en: "The document was not read. Try again.",
    it: "Il documento non è stato letto. Riprova.",
  },
  showAll: { en: "Show all", it: "Mostra tutto" },
  stop: { en: "Stop", it: "Interrompi" },
  stopped: { en: "Answer stopped before it was finished.", it: "Risposta interrotta." },
  editQuestion: { en: "Edit and ask again", it: "Modifica e richiedi" },
  topicCommon: { en: "Common", it: "Frequenti" },
  docDrop: { en: "Drop the PDF to attach it", it: "Rilascia il PDF per allegarlo" },
  searchSources: { en: "Search sources", it: "Cerca tra le fonti" },
  searchSourcesNone: { en: "No matching source.", it: "Nessuna fonte trovata." },
  staleSource: {
    en: "Read over 90 days ago: check the page",
    it: "Letta oltre 90 giorni fa: controlla la pagina",
  },
  historyLabel: { en: "Your files", it: "Le tue pratiche" },
  historyEmpty: { en: "No chats yet.", it: "Nessuna chat." },
  editDrops: {
    en: "The questions and answers after this one will be removed.",
    it: "Le domande e le risposte successive verranno rimosse.",
  },
  pinned: { en: "Pinned", it: "Fissate" },
  pinChat: { en: "Pin", it: "Fissa" },
  unpinChat: { en: "Unpin", it: "Rimuovi dai fissati" },
  pinFailed: { en: "The pin was not saved.", it: "La modifica non è stata salvata." },
  renameChat: { en: "Rename", it: "Rinomina" },
  renameFailed: { en: "The name was not saved.", it: "Il nome non è stato salvato." },
  stampSaved: { en: "Saved", it: "Salvato" },
  confirmLabel: { en: "Please confirm", it: "Conferma richiesta" },
  chatHeading: { en: "Chat", it: "Chat" },
  questionN: { en: "Question no. {n}", it: "Istanza n. {n}" },
  answerReady: { en: "The answer is ready.", it: "La risposta è pronta." },
  stampSource: { en: "source cited", it: "fonte citata" },
  stampSources: { en: "sources cited", it: "fonti citate" },
  queueLabel: { en: "Looking up official pages", it: "Consulto le pagine ufficiali" },
  closedSign: { en: "Closed", it: "Chiuso" },
  examplesLabel: { en: "Pre-printed questions", it: "Domande prestampate" },
  askPlaceholder: { en: "Ask PracticaMIA", it: "Chiedi a PracticaMIA" },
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
  showPassage: { en: "Show passage", it: "Mostra il brano" },
  passageLabel: { en: "From the official page", it: "Dalla pagina ufficiale" },
  passageGone: {
    en: "The page has been updated since this answer, so the passage is no longer stored.",
    it: "La pagina è stata aggiornata dopo questa risposta: il brano non è più conservato.",
  },
  passageFailed: { en: "The passage was not loaded.", it: "Il brano non è stato caricato." },
  openPage: { en: "Open the page", it: "Apri la pagina" },
  jumpLatest:{ en: "Jump to the latest message", it: "Vai all'ultimo messaggio" },
  followUps: { en: "Suggested questions", it: "Domande suggerite" },
  ageToday: { en: "Today", it: "Oggi" },
  ageWeek: { en: "This week", it: "Questa settimana" },
  ageOlder: { en: "Older", it: "Meno recenti" },
  exportData: { en: "Download my data", it: "Scarica i miei dati" },
  exportLead: {
    en: "A JSON file with your email, your chats and how many questions you asked each day.",
    it: "Un file JSON con la tua email, le tue chat e quante domande hai fatto ogni giorno.",
  },
  newPassword: { en: "New password", it: "Nuova password" },
  savePassword: { en: "Change password", it: "Cambia password" },
  passwordSaved: { en: "Password changed.", it: "Password cambiata." },
  passwordSame: {
    en: "Choose a password different from the old one.",
    it: "Scegli una password diversa dalla precedente.",
  },
  passwordWeak: {
    en: "Choose a longer or less common password.",
    it: "Scegli una password più lunga o meno comune.",
  },
  passwordFailed: {
    en: "The password was not changed. Sign out, sign in again and retry.",
    it: "La password non è stata cambiata. Esci, accedi di nuovo e riprova.",
  },
  resetLead: {
    en: "You opened a reset link. Choose the password to use from now on.",
    it: "Hai aperto un link di ripristino. Scegli la password da usare d'ora in poi.",
  },
  resetSkip: { en: "Keep the old password", it: "Mantieni la vecchia password" },
  linkExpired: {
    en: "That link has expired or was already used. Request a new one.",
    it: "Quel link è scaduto o è già stato usato. Richiedine uno nuovo.",
  },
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