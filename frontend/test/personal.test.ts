import assert from "node:assert/strict";
import { test } from "node:test";
import { findPersonalData } from "../src/lib/personal.ts";

test("identifiers are found before they are sent", () => {
  assert.deepEqual(findPersonalData("Il mio codice è RSSMRA85T10A562S"), ["piiFiscal"]);
  assert.deepEqual(findPersonalData("passport YA1234567"), ["piiDocument"]);
  assert.deepEqual(findPersonalData("passport AA 1234567"), ["piiDocument"]);
  assert.deepEqual(findPersonalData("carta d'identità CA00000AA"), ["piiDocument"]);
  assert.deepEqual(findPersonalData("my card is ca12345xy"), ["piiDocument"]);
  assert.deepEqual(findPersonalData("IT60X0542811101000000123456"), ["piiIban"]);
  assert.deepEqual(findPersonalData("it60 x054 2811 1010 0000 0123 456"), ["piiIban"]);
  assert.deepEqual(findPersonalData("write to mario.rossi@example.com"), ["piiEmail"]);
});

test("ordinary questions are not flagged", () => {
  for (const question of [
    "How do I renew a residence permit?",
    "Quanto costa il permesso per 2 anni? 70,46 euro?",
    "Ho un reddito di a 1234567 euro",
    "Legge 91/1992 art. 5 e D.P.R. 445/2000",
    "Art. 34 del D.lgs. 286/1998",
  ]) {
    assert.deepEqual(findPersonalData(question), [], question);
  }
});
