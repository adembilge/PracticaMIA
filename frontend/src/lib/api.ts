import { supabase } from "./supabase";

async function authHeader(): Promise<HeadersInit> {
  const { data } = await supabase.auth.getSession();
  const token = data.session?.access_token;
  if (!token) throw new Error("Sign in again.");
  return { Authorization: `Bearer ${token}` };
}

/** A refused request. The message is the server's, or empty when it sent none. */
export class ApiError extends Error {
  status: number;
  code: string;
  constructor(message: string, status: number, code = "") {
    super(message);
    this.status = status;
    this.code = code;
  }
}

/** What to show for a failed request: in the reader's language when the code is known. */
export function errorMessage(err: unknown, t: (key: string) => string): string {
  if (!(err instanceof ApiError)) return t("apiDown");
  const key = `apiError.${err.code}`;
  if (err.code && t(key) !== key) return t(key);
  return err.message || t("apiDown");
}

// keeping a session the server refuses would send the reader back and forth
async function dropSession(): Promise<never> {
  await supabase.auth.signOut({ scope: "local" }).catch(() => {});
  throw new Error("Sign in again.");
}

async function readError(response: Response): Promise<never> {
  if (response.status === 401) return dropSession();
  // a proxy or a crash can answer with something that is not JSON
  const body = await response.json().catch(() => null);
  const detail = body?.detail;
  const fields = typeof detail === "object" && detail !== null ? detail : body;
  const message = fields?.message;
  const code = fields?.code;
  throw new ApiError(
    typeof message === "string" ? message : "",
    response.status,
    typeof code === "string" ? code : "",
  );
}

export type Conversation = {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  pinned?: boolean;
};
export type Citation = {
  chunk_id: string;
  title: string;
  url: string;
  heading: string;
  fetched_at: string;
  /** Subject of the cited page. Missing on answers saved before it was recorded. */
  topic?: string;
  /** The official text as it was when the answer was written. Missing on older answers. */
  passage?: string;
};
export type Source = {
  id: string;
  name: string;
  topic: string;
  batch: string;
  portal_url: string;
  last_crawled_at: string | null;
  status: string;
};

export type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations: Citation[];
};

/** A PDF attached to the questions of one chat. Held in memory only, never stored. */
export type Attachment = { name: string; text: string; truncated: boolean };

/** Matches MAX_PDF_BYTES in backend/app/documents.py. */
const MAX_PDF_BYTES = 4 * 1024 * 1024;

/** Throws an Error whose message is a code: too_large, not_pdf, unreadable, no_text or failed. */
export async function readDocument(file: File): Promise<Attachment> {
  if (file.size > MAX_PDF_BYTES) throw new Error("too_large");
  const response = await fetch("/api/documents", {
    method: "POST",
    headers: { ...(await authHeader()), "Content-Type": "application/pdf" },
    body: file,
  });
  if (response.status === 401) return dropSession();
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const known = ["too_large", "not_pdf", "unreadable", "no_text", "unconfirmed"];
    throw new Error(known.includes(body.code) ? body.code : "failed");
  }
  return { name: file.name, text: body.text, truncated: body.truncated };
}

export async function deleteAccount(): Promise<void> {
  const response = await fetch("/api/account", { method: "DELETE", headers: await authHeader() });
  if (response.status === 204) return;
  await readError(response);
}

/** Everything the server keeps about the reader, apart from the sign-in record. */
export async function exportAccount(): Promise<object> {
  const response = await fetch("/api/account/export", { headers: await authHeader() });
  if (!response.ok) await readError(response);
  return response.json();
}

export async function listSources(): Promise<Source[]> {
  const response = await fetch("/api/sources", { headers: await authHeader() });
  if (!response.ok) await readError(response);
  return response.json();
}

/** The official text behind a citation, or null once the page has been read anew. */
export async function readPassage(chunkId: string): Promise<string | null> {
  const response = await fetch(`/api/sources/passages/${encodeURIComponent(chunkId)}`, {
    headers: await authHeader(),
  });
  if (response.status === 404) return null;
  if (!response.ok) await readError(response);
  return (await response.json()).content;
}

export async function listConversations(): Promise<Conversation[]> {
  const response = await fetch("/api/conversations", { headers: await authHeader() });
  if (!response.ok) await readError(response);
  return response.json();
}

/** Where a searched word stands in a chat. */
export type ChatHit = { conversation_id: string; before: string; match: string; after: string };

export async function searchChats(query: string, signal?: AbortSignal): Promise<ChatHit[]> {
  const response = await fetch("/api/conversations/search", {
    method: "POST",
    headers: { ...(await authHeader()), "Content-Type": "application/json" },
    body: JSON.stringify({ query }),
    signal,
  });
  if (!response.ok) await readError(response);
  return response.json();
}

export async function createConversation(title: string): Promise<Conversation> {
  const response = await fetch("/api/conversations", {
    method: "POST",
    headers: { ...(await authHeader()), "Content-Type": "application/json" },
    body: JSON.stringify({ title }),
  });
  if (!response.ok) await readError(response);
  return response.json();
}

export async function renameConversation(id: string, title: string): Promise<Conversation> {
  const response = await fetch(`/api/conversations/${encodeURIComponent(id)}`, {
    method: "PATCH",
    headers: { ...(await authHeader()), "Content-Type": "application/json" },
    body: JSON.stringify({ title }),
  });
  if (!response.ok) await readError(response);
  return response.json();
}

export async function pinConversation(id: string, pinned: boolean): Promise<Conversation> {
  const response = await fetch(`/api/conversations/${encodeURIComponent(id)}`, {
    method: "PATCH",
    headers: { ...(await authHeader()), "Content-Type": "application/json" },
    body: JSON.stringify({ pinned }),
  });
  if (!response.ok) await readError(response);
  return response.json();
}

export async function deleteConversation(id: string): Promise<void> {
  const response = await fetch(`/api/conversations/${encodeURIComponent(id)}`, {
    method: "DELETE",
    headers: await authHeader(),
  });
  if (response.status === 204) return;
  if (!response.ok) await readError(response);
}

export async function listMessages(conversationId: string): Promise<ChatMessage[]> {
  const response = await fetch(`/api/conversations/${encodeURIComponent(conversationId)}/messages`, {
    headers: await authHeader(),
  });
  if (!response.ok) await readError(response);
  return response.json();
}

export async function streamMessage(
  id: string,
  content: string,
  handlers: {
    onQuestion: (id: string) => void;
    onToken: (text: string) => void;
    onCitations: (items: Citation[]) => void;
    onDone: (answer: string) => void;
    onError: (code: string, message: string) => void;
  },
  lang: "en" | "it",
  document?: string,
  signal?: AbortSignal,
  replaces?: string,
): Promise<void> {
  const { onQuestion, onToken, onCitations, onDone, onError } = handlers;
  const headers = await authHeader();
  let response: Response;
  try {
    response = await fetch(`/api/conversations/${encodeURIComponent(id)}/messages`, {
      method: "POST",
      headers: {
        ...headers,
        "Content-Type": "application/json",
        "Accept-Language": lang,
      },
      body: JSON.stringify({ content, document, replaces }),
      signal,
    });
  } catch {
    // a stop by the reader is not a failure
    if (!signal?.aborted) onError("network", "");
    return;
  }

  if (!response.ok) {
    await readError(response);
  }
  if (!response.body) {
    onError("network", "");
    return;
  }

  const reader = response.body.getReader();
  const cancel = () => void reader.cancel().catch(() => {});
  signal?.addEventListener("abort", cancel, { once: true });
  if (signal?.aborted) cancel();
  const decoder = new TextDecoder();
  let pending = "";
  let eventName: string | null = null;
  let dataLine: string | null = null;
  let stopped = false;

  function dispatch(name: string, raw: string) {
    let payload: unknown;
    try {
      payload = JSON.parse(raw);
    } catch {
      stopped = true;
      onError("network", "");
      return;
    }
    const record =
      payload && typeof payload === "object" ? (payload as Record<string, unknown>) : {};
    if (name === "question") {
      if (typeof record.id === "string") onQuestion(record.id);
      return;
    }
    if (name === "token") {
      onToken(typeof record.text === "string" ? record.text : "");
      return;
    }
    if (name === "citations") {
      onCitations(Array.isArray(record.citations) ? (record.citations as Citation[]) : []);
      return;
    }
    if (name === "done") {
      stopped = true;
      onDone(typeof record.answer === "string" ? record.answer : "");
      return;
    }
    if (name === "error") {
      stopped = true;
      onError(
        typeof record.code === "string" ? record.code : "upstream",
        typeof record.message === "string" ? record.message : "",
      );
      return;
    }
  }

  function emitIfReady() {
    if (stopped || eventName === null || dataLine === null) return;
    const name = eventName;
    const raw = dataLine;
    eventName = null;
    dataLine = null;
    dispatch(name, raw);
  }

  function handleLine(line: string) {
    if (stopped) return;
    if (line.startsWith("event:")) {
      eventName = line.slice("event:".length).trim();
      emitIfReady();
      return;
    }
    if (line.startsWith("data:")) {
      dataLine = line.slice("data:".length).trim();
      emitIfReady();
    }
  }

  function pushText(text: string) {
    pending += text;
    const lines = pending.split("\n");
    pending = lines.pop() ?? "";
    for (const line of lines) {
      if (stopped) return;
      handleLine(line.endsWith("\r") ? line.slice(0, -1) : line);
    }
  }

  try {
    while (!stopped) {
      const { done, value } = await reader.read();
      if (done) break;
      pushText(decoder.decode(value, { stream: true }));
    }
    const tail = decoder.decode();
    if (!stopped) {
      pushText(tail);
      if (!stopped && pending) {
        handleLine(pending.endsWith("\r") ? pending.slice(0, -1) : pending);
        pending = "";
      }
    }
    if (!stopped && !signal?.aborted) onError("network", "");
  } catch {
    if (!stopped && !signal?.aborted) onError("network", "");
  } finally {
    signal?.removeEventListener("abort", cancel);
    if (stopped) {
      try {
        await reader.cancel();
      } catch {
        /* reader already closed */
      }
    }
  }
}

/** Fired on window when the chat list on the server may have changed. */
export const CHATS_CHANGED = "practica:chats";
