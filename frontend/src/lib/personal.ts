/** Best-effort check for identifiers that should not be typed into the chat. */
const PATTERNS = [
  // codice fiscale, including the letter substitutions used for duplicates
  {
    key: "piiFiscal",
    pattern:
      /\b[A-Z]{6}[0-9LMNPQRSTUV]{2}[ABCDEHLMPRST][0-9LMNPQRSTUV]{2}[A-Z][0-9LMNPQRSTUV]{3}[A-Z]\b/i,
  },
  // passport or residence permit: one or two letters followed by digits
  { key: "piiDocument", pattern: /\b[A-Z]{1,2}\d{6,9}\b/i },
];

/** Returns the translation keys of what was found. */
export function findPersonalData(text: string): string[] {
  return PATTERNS.filter(({ pattern }) => pattern.test(text)).map(({ key }) => key);
}
