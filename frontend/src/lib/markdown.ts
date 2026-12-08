/** A small parser for the light markdown the model writes. It yields data, never HTML. */

export type Inline = { kind: "text" | "strong" | "em" | "code"; text: string };

export type Block =
  | { kind: "p"; text: string }
  | { kind: "h"; text: string }
  | { kind: "ul"; items: string[] }
  | { kind: "ol"; start: number; items: string[] }
  | { kind: "table"; head: string[]; rows: string[][] }
  | { kind: "quote"; blocks: Block[] }
  | { kind: "hr" };

const HEADING = /^#{1,6}\s+(.*)$/;
const BULLET = /^\s*[-*•]\s+(.*)$/;
// three digits at most: a year at the start of a line is not a list
const NUMBERED = /^\s*(\d{1,3})[.)]\s+(.*)$/;
const RULE = /^\s*(-{3,}|\*{3,})\s*$/;
const TABLE_DIVIDER = /^\s*\|?\s*:?-{3,}/;
const FENCE = /^\s*```/;
const INDENTED = /^(\s{2,}|\t)\S/;
const QUOTE = /^\s*>\s?/;

function cells(line: string): string[] {
  return line
    .trim()
    .replace(/^\||\|$/g, "")
    .split("|")
    .map((cell) => cell.replace(/<br\s*\/?>/gi, " ").trim());
}

function clean(source: string): string {
  return source.replace(/【[^】]*】/g, "").replace(/\[([^\]]+)\]\(\s*\)/g, "$1");
}

const LEAD_IN = /:\s*(\*\*)?\s*$|^\*\*[^*]+\*\*\s*$/;

export function parseBlocks(source: string): Block[] {
  const lines = clean(source).split("\n");
  const blocks: Block[] = [];
  let paragraph: string[] = [];

  // whether the last line read was a list item or its continuation
  let inItem = false;

  function flush() {
    if (paragraph.length) blocks.push({ kind: "p", text: paragraph.join("\n") });
    paragraph = [];
  }

  /** Where the numbering of an interrupted list stands, if this item carries it on. */
  function resumed(number: number): number {
    for (let i = blocks.length - 1; i >= 0; i -= 1) {
      const block = blocks[i];
      if (block.kind === "p") {
        // introduced anew, a "1." starts a list of its own
        if (number === 1 && LEAD_IN.test(block.text.split("\n").pop() ?? "")) break;
        continue;
      }
      if (block.kind !== "ol") break;
      return number <= block.start + block.items.length - 1
        ? block.start + block.items.length
        : number;
    }
    return number;
  }

  for (let i = 0; i < lines.length; i += 1) {
    const line = lines[i];
    const continues = inItem;
    inItem = false;
    // the fence is dropped and what it holds is read as text
    if (FENCE.test(line)) continue;
    if (!line.trim()) {
      flush();
      // a blank line inside a list does not restart it
      continue;
    }
    if (QUOTE.test(line)) {
      flush();
      const quoted: string[] = [];
      while (i < lines.length && QUOTE.test(lines[i])) {
        quoted.push(lines[i].replace(QUOTE, ""));
        i += 1;
      }
      i -= 1;
      blocks.push({ kind: "quote", blocks: parseBlocks(quoted.join("\n")) });
      continue;
    }
    if (RULE.test(line)) {
      flush();
      blocks.push({ kind: "hr" });
      continue;
    }
    const heading = HEADING.exec(line);
    if (heading) {
      flush();
      blocks.push({ kind: "h", text: heading[1] });
      continue;
    }
    const next = lines[i + 1] ?? "";
    const piped = line.trim().startsWith("|");
    if (TABLE_DIVIDER.test(next) && (piped || (line.includes("|") && next.includes("|")))) {
      flush();
      const head = cells(line);
      const rows: string[][] = [];
      i += 2;
      while (
        i < lines.length &&
        (piped ? lines[i].trim().startsWith("|") : lines[i].includes("|"))
      ) {
        rows.push(cells(lines[i]));
        i += 1;
      }
      i -= 1;
      blocks.push({ kind: "table", head, rows });
      continue;
    }
    const bullet = BULLET.exec(line);
    if (bullet) {
      flush();
      const last = blocks[blocks.length - 1];
      if (last?.kind === "ul") last.items.push(bullet[1]);
      else blocks.push({ kind: "ul", items: [bullet[1]] });
      inItem = true;
      continue;
    }
    const numbered = NUMBERED.exec(line);
    if (numbered) {
      flush();
      const last = blocks[blocks.length - 1];
      if (last?.kind === "ol") last.items.push(numbered[2]);
      else {
        const start = resumed(Number(numbered[1]));
        blocks.push({ kind: "ol", start, items: [numbered[2]] });
      }
      inItem = true;
      continue;
    }
    const list = blocks[blocks.length - 1];
    if (continues && INDENTED.test(line) && (list?.kind === "ul" || list?.kind === "ol")) {
      list.items[list.items.length - 1] += ` ${line.trim()}`;
      inItem = true;
      continue;
    }
    paragraph.push(line);
  }
  flush();
  return blocks;
}

// no lookbehind: Safari before 16.4 cannot read it and the whole app fails to load.
// The character before an emphasis mark is matched in the first group instead.
const INLINE =
  /(\*\*(?:[^*\n]|\*[^*\n]+\*)+\*\*|__[^_\n]+__|`[^`\n]+`)|(^|[^\w*])(\*[^*\s][^*\n]*\*)(?!\w)|(^|[^\w])(_[^_\s][^_\n]*_)(?!\w)/g;

export function parseInline(text: string): Inline[] {
  const tokens: Inline[] = [];
  let done = 0;
  for (const match of text.matchAll(INLINE)) {
    const mark = match[1] ?? match[3] ?? match[5];
    const at = match.index + (match[2] ?? match[4] ?? "").length;
    tokens.push({ kind: "text", text: text.slice(done, at) });
    if (mark.startsWith("**") || mark.startsWith("__")) {
      // emphasis inside bold is shown as bold, without its marks
      tokens.push({ kind: "strong", text: mark.slice(2, -2).replace(/\*([^*]+)\*/g, "$1") });
    } else if (mark.startsWith("`")) tokens.push({ kind: "code", text: mark.slice(1, -1) });
    else tokens.push({ kind: "em", text: mark.slice(1, -1) });
    done = at + mark.length;
  }
  tokens.push({ kind: "text", text: text.slice(done) });
  return tokens.filter((token) => token.text !== "");
}
