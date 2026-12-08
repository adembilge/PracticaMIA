import { useId, useState } from "react";

/** Ticked steps stay in this browser, filed under a fingerprint of the answer text. */
function storageKey(content: string): string {
  let hash = 5381;
  for (let i = 0; i < content.length; i += 1) hash = (hash * 33 + content.charCodeAt(i)) | 0;
  return `practica.checks.${(hash >>> 0).toString(36)}`;
}

function read(content: string): string[] | null {
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(storageKey(content)) ?? "null");
    return Array.isArray(saved) ? saved.map(String) : null;
  } catch {
    return null;
  }
}

/** `name` makes element ids unique per answer. */
export type Checks = { name: string; done: Set<string>; toggle: (item: string) => void };

export function useChecklist(content: string) {
  // null means the answer is shown as a plain list
  const [done, setDone] = useState<string[] | null>(() => read(content));

  const name = useId();

  function save(next: string[] | null) {
    if (next) localStorage.setItem(storageKey(content), JSON.stringify(next));
    else localStorage.removeItem(storageKey(content));
    setDone(next);
  }

  const checks: Checks | undefined = done
    ? {
        name,
        done: new Set(done),
        toggle: (item) =>
          save(done.includes(item) ? done.filter((other) => other !== item) : [...done, item]),
      }
    : undefined;

  return { checks, on: done !== null, switchList: () => save(done ? null : []) };
}
