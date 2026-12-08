type Pair = { en: string[]; it: string[] };

/** Shown before a subject is picked. */
export const GENERAL_EXAMPLES: Pair = {
  en: [
    "How do I renew a residence permit?",
    "How do I change my registered address?",
    "How do I apply for Italian citizenship by residence?",
  ],
  it: [
    "Come rinnovo il permesso di soggiorno?",
    "Come cambio residenza?",
    "Come chiedo la cittadinanza per residenza?",
  ],
};

/** Starter questions per subject. The keys follow TOPIC_ORDER. */
export const TOPIC_EXAMPLES: Record<string, Pair> = {
  immigrazione: {
    en: ["How do I renew a residence permit?", "How does family reunification work?"],
    it: ["Come rinnovo il permesso di soggiorno?", "Come funziona il ricongiungimento familiare?"],
  },
  cittadinanza: {
    en: ["How do I apply for citizenship by residence?", "How do I apply for citizenship by marriage?"],
    it: ["Come chiedo la cittadinanza per residenza?", "Come chiedo la cittadinanza per matrimonio?"],
  },
  anagrafe: {
    en: ["How do I change my registered address?", "How do I get a residence certificate?"],
    it: ["Come cambio residenza?", "Come ottengo il certificato di residenza?"],
  },
  identita_digitale: {
    en: ["How do I get SPID?", "How do I request the electronic identity card?"],
    it: ["Come attivo lo SPID?", "Come richiedo la carta d'identità elettronica?"],
  },
  lavoro_previdenza: {
    en: ["How do I apply for unemployment benefit?", "How do I check my pension contributions?"],
    it: ["Come chiedo la NASpI?", "Come controllo i miei contributi?"],
  },
  fisco: {
    en: ["How do I get a codice fiscale?", "How does the pre-filled tax return work?"],
    it: ["Come ottengo il codice fiscale?", "Come funziona la dichiarazione precompilata?"],
  },
  sanita: {
    en: ["How do I register with the national health service?", "How do I choose a family doctor?"],
    it: ["Come mi iscrivo al Servizio sanitario nazionale?", "Come scelgo il medico di base?"],
  },
  giustizia: {
    en: ["How do I request a criminal record certificate?", "How do I apply for legal aid?"],
    it: ["Come richiedo il certificato penale?", "Come chiedo il patrocinio a spese dello Stato?"],
  },
  famiglia: {
    en: ["How do I apply for the child benefit?", "How do I register a birth?"],
    it: ["Come chiedo l'assegno unico?", "Come registro una nascita?"],
  },
  impresa: {
    en: ["How do I open a VAT number?", "How do I register a business?"],
    it: ["Come apro la partita IVA?", "Come registro un'impresa?"],
  },
  istruzione: {
    en: ["How do I get a foreign degree recognised?", "How do I enrol a child at school?"],
    it: ["Come faccio riconoscere un titolo estero?", "Come iscrivo mio figlio a scuola?"],
  },
  mobilita: {
    en: ["How do I convert a foreign driving licence?", "How do I renew a driving licence?"],
    it: ["Come converto la patente estera?", "Come rinnovo la patente?"],
  },
  casa: {
    en: ["How do I register a rental contract?", "What are the first home tax benefits?"],
    it: ["Come registro un contratto di affitto?", "Quali sono le agevolazioni prima casa?"],
  },
};
