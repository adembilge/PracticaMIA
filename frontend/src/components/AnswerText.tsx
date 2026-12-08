import { useEffect, useRef, type ReactNode } from "react";
import type { Checks } from "../lib/checklist";
import { parseBlocks, parseInline, type Block, type Inline } from "../lib/markdown";
import { withTerms } from "./Terms";

/** `fresh` is how many trailing characters arrived with the latest token. */
function inline(text: string, fresh = 0, stamp = 0, seen?: Set<string>): ReactNode[] {
  const tokens = parseInline(text);
  return tokens.map((token, index) => {
    const tail = index === tokens.length - 1 ? Math.min(fresh, token.text.length) : 0;
    const body: ReactNode = tail ? (
      <>
        {token.text.slice(0, -tail)}
        <span className="ink-fresh" key={stamp}>
          {token.text.slice(-tail)}
        </span>
      </>
    ) : seen && token.kind !== "code" ? (
      withTerms(token.text, seen)
    ) : (
      token.text
    );
    return wrap(token.kind, body, index);
  });
}

function wrap(kind: Inline["kind"], body: ReactNode, key: number) {
  if (kind === "strong") return <strong key={key}>{body}</strong>;
  if (kind === "em") return <em key={key}>{body}</em>;
  if (kind === "code") return <code key={key}>{body}</code>;
  return <span key={key}>{body}</span>;
}

function renderBlock(
  block: Block,
  key: number,
  fresh: number,
  stamp: number,
  caret: ReactNode,
  seen?: Set<string>,
  checks?: Checks,
) {
  if (block.kind === "hr") return <hr key={key} className="perf-rule" />;
  if (block.kind === "h") {
    return (
      <h3 key={key} className="ans-h">
        {inline(block.text, fresh, stamp)}
        {caret}
      </h3>
    );
  }
  if (block.kind === "p") {
    return (
      <p key={key}>
        {inline(block.text, fresh, stamp, seen)}
        {caret}
      </p>
    );
  }
  if (block.kind === "table") {
    return (
      <div key={key} className="table-wrap">
        <table>
          <thead>
            <tr>
              {block.head.map((cell, i) => (
                <th key={i}>{inline(cell)}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {block.rows.map((row, i) => (
              <tr key={i}>
                {row.map((cell, j) => (
                  <td key={j}>{inline(cell, 0, 0, seen)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  }
  const items = block.items.map((item, i) => {
    const last = i === block.items.length - 1;
    const body = inline(item, last ? fresh : 0, stamp, seen);
    const id = `${key}.${i}`;
    if (checks) {
      const done = checks.done.has(id);
      return (
        <li key={i} className={done ? "check is-done" : "check"}>
          <input type="checkbox" checked={done} aria-labelledby={`${checks.name}-${id}`} onChange={() => checks.toggle(id)} />
          <span id={`${checks.name}-${id}`}>{body}</span>
        </li>
      );
    }
    return (
      <li key={i}>
        {body}
        {last ? caret : null}
      </li>
    );
  });
  return block.kind === "ol" ? (
    <ol key={key} start={block.start}>
      {items}
    </ol>
  ) : (
    <ul key={key}>{items}</ul>
  );
}

type AnswerTextProps = { content: string; streaming: boolean; checks?: Checks };

export function AnswerText({ content, streaming, checks }: AnswerTextProps) {
  const committed = useRef(0);
  const fresh = streaming ? Math.max(0, content.length - committed.current) : 0;

  useEffect(() => {
    committed.current = content.length;
  }, [content]);

  const blocks = parseBlocks(content);
  // glossary words are marked once the text is complete
  const seen = streaming ? undefined : new Set<string>();
  const caret = streaming ? <span className="caret" aria-hidden="true" /> : null;

  return (
    <div className="answer-text">
      {blocks.map((block, index) => {
        const last = index === blocks.length - 1;
        return renderBlock(
          block,
          index,
          last ? fresh : 0,
          content.length,
          last ? caret : null,
          seen,
          checks,
        );
      })}
    </div>
  );
}
