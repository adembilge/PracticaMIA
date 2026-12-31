import assert from "node:assert/strict";
import { test } from "node:test";
import { parseBlocks, parseInline } from "../src/lib/markdown.ts";

test("headings, lists and rules become blocks", () => {
  assert.deepEqual(parseBlocks("## Title\n\n- one\n- two\n\n---"), [
    { kind: "h", text: "Title" },
    { kind: "ul", items: ["one", "two"] },
    { kind: "hr" },
  ]);
});

test("an interrupted numbered list carries its numbering on", () => {
  const blocks = parseBlocks("1. first\n\nA note.\n\n1. second");
  assert.deepEqual(blocks.at(-1), { kind: "ol", start: 2, items: ["second"] });
});

test("a list introduced anew starts again at one", () => {
  const blocks = parseBlocks("1. first\n\nThen bring:\n\n1. a photo");
  assert.deepEqual(blocks.at(-1), { kind: "ol", start: 1, items: ["a photo"] });
});

test("a year at the start of a line is not a list", () => {
  assert.equal(parseBlocks("2024. A new rule.")[0].kind, "p");
});

test("a table and a quote are read", () => {
  assert.deepEqual(parseBlocks("| a | b |\n|---|---|\n| 1 | 2 |"), [
    { kind: "table", head: ["a", "b"], rows: [["1", "2"]] },
  ]);
  assert.equal(parseBlocks("> **Note:** local rules")[0].kind, "quote");
});

test("citation brackets and empty links are dropped", () => {
  assert.deepEqual(parseBlocks("Keep it 【1】 and see [the page]()."), [
    { kind: "p", text: "Keep it  and see the page." },
  ]);
});

test("markup in the text stays text", () => {
  assert.deepEqual(parseBlocks("<img src=x onerror=alert(1)>"), [
    { kind: "p", text: "<img src=x onerror=alert(1)>" },
  ]);
});

test("inline marks are read and underscores inside words are left", () => {
  assert.deepEqual(parseInline("a **bold** and *soft* word"), [
    { kind: "text", text: "a " },
    { kind: "strong", text: "bold" },
    { kind: "text", text: " and " },
    { kind: "em", text: "soft" },
    { kind: "text", text: " word" },
  ]);
  assert.deepEqual(parseInline("codice_fiscale_utente"), [
    { kind: "text", text: "codice_fiscale_utente" },
  ]);
});
