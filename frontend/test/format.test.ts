import assert from "node:assert/strict";
import { test } from "node:test";
import { ageOf, fold, formatDate, hostOf, protocolOf } from "../src/lib/format.ts";

test("search ignores case and accents", () => {
  assert.equal(fold("Identità"), "identita");
});

test("chats are grouped by calendar day", () => {
  const now = new Date(2026, 11, 30, 12);
  assert.equal(ageOf(new Date(2026, 11, 30, 0, 1).toISOString(), now), "ageToday");
  assert.equal(ageOf(new Date(2026, 11, 24, 0, 1).toISOString(), now), "ageWeek");
  assert.equal(ageOf(new Date(2026, 11, 23, 23, 59).toISOString(), now), "ageOlder");
});

test("small formats", () => {
  assert.equal(protocolOf("3f9a2c11-0000-4000-8000-000000000001"), "3F9A2C");
  assert.equal(hostOf("https://www.inps.it/a"), "inps.it");
  assert.equal(hostOf("not an address"), "not an address");
  assert.equal(formatDate("", "en"), "");
});
