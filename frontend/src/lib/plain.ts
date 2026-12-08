import type { Citation } from "./api";
import { parseBlocks, parseInline, type Block } from "./markdown";

const inline = (text: string) =>
  parseInline(text)
    .map((token) => token.text)
    .join("");

function line(block: Block): string {
  switch (block.kind) {
    case "hr":
      return "---";
    case "ul":
      return block.items.map((item) => `- ${inline(item)}`).join("\n");
    case "ol":
      return block.items.map((item, i) => `${block.start + i}. ${inline(item)}`).join("\n");
    case "quote":
      return block.blocks.map(line).join("\n\n");
    case "table":
      return [block.head, ...block.rows].map((row) => row.map(inline).join(" | ")).join("\n");
    default:
      return inline(block.text);
  }
}

/** The answer without markdown marks, followed by its source links. */
export function plainAnswer(content: string, citations: Citation[]): string {
  const body = parseBlocks(content).map(line).join("\n\n");
  const links = citations.map((item, i) => `[${i + 1}] ${item.title}: ${item.url}`).join("\n");
  return links ? `${body}\n\n${links}` : body;
}
