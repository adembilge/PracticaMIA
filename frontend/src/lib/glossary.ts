type Term = { term: string; exact?: boolean; en: string; it: string };

/** Italian words that answers keep in the original. `exact` marks acronyms. */
export const GLOSSARY: Term[] = [
  {
    term: "permesso di soggiorno",
    en: "The residence permit for citizens of non-EU countries.",
    it: "Il titolo che permette ai cittadini non UE di soggiornare in Italia.",
  },
  {
    term: "questura",
    en: "The provincial police headquarters. It handles residence permits and passports.",
    it: "L'ufficio provinciale della Polizia di Stato. Si occupa di permessi di soggiorno e passaporti.",
  },
  {
    term: "prefettura",
    en: "The national government's office in a province.",
    it: "L'ufficio del Governo nella provincia.",
  },
  {
    term: "patronato",
    en: "A recognised assistance office that helps with social security and welfare applications.",
    it: "Un ente di assistenza riconosciuto che aiuta con le pratiche previdenziali e sociali.",
  },
  {
    term: "CAF",
    exact: true,
    en: "A tax assistance centre. It helps with tax returns and the ISEE.",
    it: "Centro di assistenza fiscale. Aiuta con la dichiarazione dei redditi e l'ISEE.",
  },
  {
    term: "anagrafe",
    en: "The municipal register of residents, and the office that keeps it.",
    it: "Il registro comunale dei residenti e l'ufficio che lo tiene.",
  },
  {
    term: "marca da bollo",
    en: "A revenue stamp bought at a tobacconist, used to pay stamp duty.",
    it: "Un contrassegno, in vendita dai tabaccai, con cui si paga l'imposta di bollo.",
  },
  {
    term: "codice fiscale",
    en: "The Italian tax identification code.",
    it: "Il codice che identifica una persona per il fisco.",
  },
  {
    term: "SPID",
    exact: true,
    en: "A digital identity for signing in to public services online.",
    it: "L'identità digitale per accedere ai servizi pubblici online.",
  },
  {
    term: "CIE",
    exact: true,
    en: "The electronic identity card.",
    it: "La carta d'identità elettronica.",
  },
  {
    term: "ISEE",
    exact: true,
    en: "A measure of a household's economic situation, asked for many benefits.",
    it: "L'indicatore della situazione economica del nucleo familiare, richiesto per molte agevolazioni.",
  },
  {
    term: "INPS",
    exact: true,
    en: "The national social security institute.",
    it: "L'Istituto nazionale della previdenza sociale.",
  },
  {
    term: "Agenzia delle Entrate",
    en: "The Italian revenue agency.",
    it: "L'agenzia che gestisce i tributi.",
  },
  {
    term: "ASL",
    exact: true,
    en: "The local health authority.",
    it: "L'azienda sanitaria locale.",
  },
  {
    term: "PEC",
    exact: true,
    en: "Certified email with the legal value of registered post.",
    it: "Posta elettronica certificata, con valore di raccomandata.",
  },
  {
    term: "F24",
    exact: true,
    en: "The form used to pay taxes and contributions.",
    it: "Il modello per pagare imposte e contributi.",
  },
  {
    term: "nulla osta",
    en: "An official clearance stating that nothing stands in the way.",
    it: "L'autorizzazione che attesta l'assenza di impedimenti.",
  },
];
