/** Best-effort check for identifiers that should not be typed into the chat. */
const PATTERNS = [
  // codice fiscale, including the letter substitutions used for duplicates
  {
    key: "piiFiscal",
    pattern:
      /\b[A-Z]{6}[0-9LMNPQRSTUV]{2}[ABCDEHLMPRST][0-9LMNPQRSTUV]{2}[A-Z][0-9LMNPQRSTUV]{3}[A-Z]\b/i,
  },
  // the electronic identity card, such as CA00000AA
  { key: "piiDocument", pattern: /\b[A-Z]{2}\d{5}[A-Z]{2}\b/i },
  // passport or residence permit: one or two letters followed by digits
  { key: "piiDocument", pattern: /\b[A-Z]{1,2}\d{6,9}\b/i },
  // written with a space, as printed on a passport; upper case only, so that "a 1234567" euro stays
  { key: "piiDocument", pattern: /\b[A-Z]{1,2} \d{7,9}\b/ },
  // an Italian IBAN has a fixed shape, so it can be recognised in any case
  { key: "piiIban", pattern: /\bIT\s?\d{2}\s?[A-Z](?:\s?\d){10}(?:\s?[A-Z0-9]){12}\b/i },
  // upper case only, so that ordinary words are not taken for one
  { key: "piiIban", pattern: /\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]){11,30}\b/ },
  { key: "piiEmail", pattern: /[\w.+-]+@[\w-]+(?:\.[\w-]+)+/ },
];

/** Returns the translation keys of what was found. */
export function findPersonalData(text: string): string[] {
  const found = PATTERNS.filter(({ pattern }) => pattern.test(text)).map(({ key }) => key);
  return [...new Set(found)];
}
