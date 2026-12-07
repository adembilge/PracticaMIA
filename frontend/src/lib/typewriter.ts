import { useEffect, useState } from "react";

const TICK = 30;

/**
 * Reveals `content` a few characters at a time. The server sends an answer in one burst,
 * so the pace is set here. Only answers that are `live` when they mount are typed out.
 * Runs with reduced motion too: text arriving in steps moves nothing on screen.
 */
export function useTypewriter(content: string, live: boolean) {
  const [shown, setShown] = useState(() => (live ? 0 : Infinity));
  const typing = shown < content.length;

  useEffect(() => {
    if (!typing) return;
    const timer = window.setTimeout(() => {
      // faster while much is left, so a long answer does not drag
      setShown((n) => n + Math.max(2, Math.ceil((content.length - n) / 90)));
    }, TICK);
    return () => window.clearTimeout(timer);
  }, [content, shown, typing]);

  let text = typing ? content.slice(0, shown) : content;
  // hide a bold mark whose closing pair has not been typed yet
  if (typing && text.split("**").length % 2 === 0) {
    const open = text.lastIndexOf("**");
    text = text.slice(0, open) + text.slice(open + 2);
  }
  return { text, typing, skip: () => setShown(Infinity) };
}
