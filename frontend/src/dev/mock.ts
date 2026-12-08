/** Development only: stands in for Supabase auth and the API so screens can be reviewed. */
import type { Session } from "@supabase/supabase-js";
import type { ChatMessage, Citation, Conversation, Source } from "../lib/api";
import { supabase } from "../lib/supabase";

const KEY = "practica.mock.session";

const citations: Citation[] = [
  {
    chunk_id: "mock-1",
    title: "Permesso di soggiorno",
    url: "https://www.poliziadistato.it/articolo/225",
    heading: "Rinnovo del permesso di soggiorno",
    fetched_at: "2026-12-01T08:00:00Z",
    topic: "immigrazione",
  },
  {
    chunk_id: "mock-2",
    title: "Ricevuta del permesso",
    url: "https://www.interno.gov.it/",
    heading: "An old page, to review the warning",
    fetched_at: "2026-03-01T08:00:00Z",
  },
  {
    chunk_id: "",
    title: "Portale Immigrazione",
    url: "https://www.portaleimmigrazione.it/",
    heading: "",
    fetched_at: "",
  },
];

const answer = `## Renewing a residence permit

This is **sample text** for reviewing the layout, not real guidance.

1. Collect the application kit.
2. Fill in the forms and attach the copies.
3. Hand the envelope in at an enabled post office.
4. Wait for the questura to call you, with a marca da bollo and your codice fiscale.

- Keep the *receipt* 【1】
- Check the [official page]() before acting

> **Note:** local offices may apply the rules differently.`;

const conversations: Conversation[] = [
  {
    id: "3f9a2c11-0000-4000-8000-000000000001",
    title: "How do I renew a residence permit?",
    created_at: "2026-12-05T10:00:00Z",
    updated_at: "2026-12-06T10:00:00Z",
  },
  {
    id: "b71e04aa-0000-4000-8000-000000000002",
    title: "Come cambio residenza?",
    created_at: "2026-12-02T10:00:00Z",
    updated_at: "2026-12-02T10:05:00Z",
  },
];

const messages = new Map<string, ChatMessage[]>([
  [
    conversations[0].id,
    [
      { id: "m1", role: "user", content: conversations[0].title, citations: [] },
      { id: "m2", role: "assistant", content: answer, citations },
    ],
  ],
]);

function source(id: string, name: string, topic: string, status: string, url: string): Source {
  return {
    id,
    name,
    topic,
    batch: "A",
    portal_url: url,
    status,
    last_crawled_at: status === "pending" ? null : "2026-12-01T08:00:00Z",
  };
}

const sources: Source[] = [
  source("1", "Polizia di Stato", "immigrazione", "ok", "https://www.poliziadistato.it/"),
  source("2", "Portale Immigrazione", "immigrazione", "ok", "https://www.portaleimmigrazione.it/"),
  source("3", "Ministero dell'Interno", "cittadinanza", "ok", "https://www.interno.gov.it/"),
  source("4", "ANPR", "anagrafe", "pending", "https://www.anagrafenazionale.interno.it/"),
  source("5", "SPID", "identita_digitale", "ok", "https://www.spid.gov.it/"),
  source("6", "INPS", "lavoro_previdenza", "error", "https://www.inps.it/"),
];

const wait = (ms: number) => new Promise((resolve) => window.setTimeout(resolve, ms));

function stream(question: string): Response {
  let cancelled = false;
  const encoder = new TextEncoder();
  const body = new ReadableStream<Uint8Array>({
    async start(controller) {
      const send = (event: string, data: unknown) =>
        !cancelled &&
        controller.enqueue(encoder.encode(`event: ${event}\ndata: ${JSON.stringify(data)}\n\n`));
      send("question", { id: crypto.randomUUID() });
      await wait(1800);
      if (question.includes("quota")) {
        send("error", { code: "quota_user", message: "quota" });
      } else if (question.includes("fail")) {
        send("error", { code: "upstream", message: "API unreachable" });
      } else {
        for (let i = 0; i < answer.length; i += 4) {
          send("token", { text: answer.slice(i, i + 4) });
          await wait(30);
        }
        send("citations", { citations });
        send("done", { answer });
      }
      if (!cancelled) controller.close();
    },
    cancel() {
      cancelled = true;
    },
  });
  return new Response(body, { headers: { "Content-Type": "text/event-stream" } });
}

function json(data: unknown, status = 200): Response {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

async function api(path: string, init?: RequestInit): Promise<Response> {
  const method = init?.method ?? "GET";
  const body = typeof init?.body === "string" ? JSON.parse(init.body) : {};
  if (path === "/api/sources") return json(sources);
  if (path.startsWith("/api/sources/passages/")) {
    await wait(600);
    // the second card reviews a passage that is gone
    if (path.endsWith("mock-2")) return json({ code: "not_found" }, 404);
    return json({ content: "Testo di esempio per la revisione del layout.\n".repeat(20) });
  }
  if (path === "/api/account") return new Response(null, { status: 204 });
  if (path === "/api/account/export") {
    const chats = conversations.map((row) => ({ ...row, messages: messages.get(row.id) ?? [] }));
    return json({ chats, questions_per_day: [{ day: "2026-12-06", request_count: 1 }] });
  }
  if (path === "/api/documents") {
    await wait(900);
    const name = init?.body instanceof File ? init.body.name : "";
    if (name.includes("scan")) return json({ code: "no_text", message: "No text." }, 400);
    return json({ text: "Sample text.", pages: 1, truncated: name.includes("long") });
  }
  if (path === "/api/conversations/search") {
    await wait(400);
    const needle = String(body.query).toLowerCase();
    return json(
      conversations.flatMap((chat) => {
        for (const row of messages.get(chat.id) ?? []) {
          const at = row.content.toLowerCase().indexOf(needle);
          if (at < 0) continue;
          const end = at + needle.length;
          return {
            conversation_id: chat.id,
            before: `…${row.content.slice(Math.max(0, at - 40), at)}`,
            match: row.content.slice(at, end),
            after: `${row.content.slice(end, end + 40)}…`,
          };
        }
        return [];
      }),
    );
  }
  const [, , , id, child] = path.split("/");
  if (!id) {
    if (method === "GET") return json(conversations);
    const now = new Date().toISOString();
    const created = { id: crypto.randomUUID(), title: body.title, created_at: now, updated_at: now };
    conversations.unshift(created);
    return json(created, 201);
  }
  if (child === "messages") {
    if (method === "POST") {
      const chat = conversations.find((row) => row.id === id);
      if (chat?.title === "New chat") chat.title = String(body.content).slice(0, 60);
      return stream(String(body.content));
    }
    return json(messages.get(id) ?? []);
  }
  const index = conversations.findIndex((row) => row.id === id);
  if (method === "DELETE") {
    conversations.splice(index, 1);
    return new Response(null, { status: 204 });
  }
  conversations[index] = { ...conversations[index], ...body };
  return json(conversations[index]);
}

export function installMock(): void {
  const listeners = new Set<(event: string, session: Session | null) => void>();
  const demo = { access_token: "mock", user: { email: "demo@example.com" } } as Session;
  let session: Session | null = sessionStorage.getItem(KEY) ? demo : null;

  function set(next: Session | null) {
    session = next;
    if (next) sessionStorage.setItem(KEY, "1");
    else sessionStorage.removeItem(KEY);
    listeners.forEach((listener) => listener("MOCK", next));
  }

  Object.assign(supabase.auth, {
    getSession: async () => ({ data: { session }, error: null }),
    onAuthStateChange: (listener: (event: string, session: Session | null) => void) => {
      listeners.add(listener);
      return { data: { subscription: { unsubscribe: () => listeners.delete(listener) } } };
    },
    signInWithPassword: async ({ password }: { password: string }) => {
      await wait(500);
      if (password === "wrong") return { error: new Error("mock") };
      set(demo);
      return { error: null };
    },
    signUp: async () => ({ error: null }),
    resetPasswordForEmail: async () => ({ error: null }),
    updateUser: async ({ password }: { password: string }) => {
      await wait(500);
      return { error: password.length < 6 ? { code: "weak_password" } : null };
    },
    signInWithOAuth: async () => {
      await wait(500);
      set(demo);
      return { error: null };
    },
    signOut: async () => {
      set(null);
      return { error: null };
    },
  });

  const real = window.fetch.bind(window);
  window.fetch = async (input, init) => {
    if (typeof input !== "string") return real(input, init);
    if (input.endsWith("/auth/v1/settings")) return json({ external: { google: true } });
    return input.startsWith("/api/") ? api(input, init) : real(input, init);
  };
}
