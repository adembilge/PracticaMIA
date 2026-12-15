import { useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { Alert } from "../components/Alert";
import { Composer } from "../components/Composer";
import { Icon } from "../components/Icons";
import { MessageList, storedIdOf, type UiMessage } from "../components/MessageList";
import { QuestionPicker } from "../components/QuestionPicker";
import {
  CHATS_CHANGED,
  ApiError,
  createConversation,
  errorMessage,
  listMessages,
  streamMessage,
  type Attachment,
} from "../lib/api";
import { protocolOf } from "../lib/format";
import { useI18n } from "../lib/i18n";
import { pageTurn, reducedMotion } from "../lib/motion";

/** The question that opened a chat, handed from the counter to the new conversation. */
let opening: { conversationId: string; content: string; attachment: Attachment | null } | null =
  null;

export function ChatPage() {
  const { t, lang } = useI18n();
  const navigate = useNavigate();
  const { conversationId } = useParams();
  const [messages, setMessages] = useState<UiMessage[]>([]);
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [sending, setSending] = useState(false);
  const [streamingId, setStreamingId] = useState<string | null>(null);
  const [attachment, setAttachment] = useState<Attachment | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const sendingRef = useRef(false);
  // submit can run from a closure made before the state settled, so it reads these
  const blockedRef = useRef(false);
  const flight = useRef(0);
  const conversationRef = useRef(conversationId);
  conversationRef.current = conversationId;
  const followRef = useRef(true);
  const [away, setAway] = useState(false);

  // keep the newest text in view unless the reader has scrolled away from it
  useEffect(() => {
    function onScroll() {
      const root = document.documentElement;
      const below = root.scrollHeight - root.scrollTop - root.clientHeight;
      followRef.current = below < 120;
      setAway(below > 400);
    }
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    if (!followRef.current || messages.length === 0) return;
    window.scrollTo({
      top: document.documentElement.scrollHeight,
      behavior: sending || reducedMotion() ? "auto" : "smooth",
    });
  }, [messages, sending]);

  useEffect(() => {
    flight.current += 1;
    sendingRef.current = false;
    setSending(false);
    setStreamingId(null);
    abortRef.current = null;
    followRef.current = true;
    setAway(false);
    // a document belongs to the chat it was attached in
    setAttachment(opening?.conversationId === conversationId ? (opening?.attachment ?? null) : null);
    setMessages([]);
    // a load that was left behind never finishes here, so nothing of it is kept
    setLoadError(null);
    setLoading(false);
    blockedRef.current = false;
    if (!conversationId) return;
    if (opening?.conversationId === conversationId) {
      // a chat just made has no history to load; the timer survives a repeated effect
      const timer = window.setTimeout(() => {
        const first = opening;
        opening = null;
        if (first) void submit(first.content, first.attachment);
      });
      return () => window.clearTimeout(timer);
    }
    let cancelled = false;
    setLoading(true);
    blockedRef.current = true;
    (async () => {
      try {
        const rows = await listMessages(conversationId);
        if (!cancelled) {
          setMessages(rows);
          blockedRef.current = false;
        }
      } catch (err) {
        if (cancelled) return;
        if (err instanceof Error && err.message === "Sign in again.") {
          navigate("/");
          return;
        }
        if (err instanceof Error && err.message === "Chat not found.") {
          navigate("/app");
          return;
        }
        setLoadError(errorMessage(err, t));
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [conversationId, navigate]);

  /** Returns false when no chat could be made, so the composer keeps the question. */
  async function openChat(content: string): Promise<boolean> {
    if (creating) return false;
    setCreating(true);
    setCreateError(null);
    try {
      const conv = await createConversation("New chat");
      opening = { conversationId: conv.id, content, attachment };
      pageTurn(() => navigate(`/app/c/${conv.id}`));
      return true;
    } catch (err) {
      if (err instanceof Error && err.message === "Sign in again.") {
        navigate("/");
        return false;
      }
      setCreateError(errorMessage(err, t));
      return false;
    } finally {
      setCreating(false);
    }
  }

  async function submit(
    content: string,
    attached: Attachment | null = attachment,
    replaces?: string,
  ) {
    const trimmed = content.trim();
    if (!trimmed || !conversationId || sendingRef.current || blockedRef.current) return;
    const requestConversation = conversationId;
    const ticket = flight.current + 1;
    flight.current = ticket;
    sendingRef.current = true;
    setSending(true);
    followRef.current = true;
    const stamp = Date.now();
    const assistantId = `pending-assistant-${stamp}`;
    setStreamingId(assistantId);
    setMessages((prev) => [
      ...prev,
      {
        id: `pending-user-${stamp}`,
        role: "user",
        content: trimmed,
        citations: [],
        attachment: attached?.name,
        replaces,
      },
      { id: assistantId, role: "assistant", content: "", citations: [] },
    ]);

    const abort = new AbortController();
    abortRef.current = abort;

    function stillHere() {
      return conversationRef.current === requestConversation && flight.current === ticket;
    }

    function replaceAssistant(text: string, notice?: UiMessage["notice"]) {
      if (!stillHere()) return;
      setMessages((prev) =>
        prev.map((row) => (row.id === assistantId ? { ...row, content: text, notice } : row)),
      );
    }

    function markQuestion(change: Partial<UiMessage>) {
      if (!stillHere()) return;
      setMessages((prev) =>
        prev.map((row) => (row.id === `pending-user-${stamp}` ? { ...row, ...change } : row)),
      );
    }

    // once the server has the new wording, a stop leaves the replaced messages deleted
    let questionStored = false;

    // a failed edit leaves the chat on the server as it was before
    function keepEdited() {
      if (replaces) markQuestion({ storedId: replaces });
    }

    try {
      await streamMessage(
        requestConversation,
        trimmed,
        {
          onQuestion: (id) => {
            questionStored = true;
            markQuestion({ storedId: id });
          },
          onToken: (text) => {
            if (!stillHere()) return;
            setMessages((prev) =>
              prev.map((row) =>
                row.id === assistantId ? { ...row, content: row.content + text } : row,
              ),
            );
          },
          onCitations: (items) => {
            if (!stillHere()) return;
            setMessages((prev) =>
              prev.map((row) => (row.id === assistantId ? { ...row, citations: items } : row)),
            );
          },
          onDone: (answer) => {
            replaceAssistant(answer);
          },
          onError: (code, message) => {
            keepEdited();
            if (code === "quota_user" || code === "quota_global") {
              replaceAssistant(t("quota"), "quota");
            } else if (code === "network") replaceAssistant(t("apiDown"), "error");
            else if (code === "upstream") replaceAssistant(t("upstream"), "error");
            else replaceAssistant(message || t("upstream"), "error");
          },
        },
        lang,
        attached?.text,
        abort.signal,
        replaces,
      );
      if (abort.signal.aborted && stillHere()) {
        // asking again must not name the question that is gone
        if (questionStored) markQuestion({ replaces: undefined });
        setMessages((prev) =>
          prev.map((row) => (row.id === assistantId ? { ...row, notice: "stopped" } : row)),
        );
      }
    } catch (err) {
      if (err instanceof Error && err.message === "Sign in again.") {
        navigate("/");
        return;
      }
      // the question to replace is gone: asking again must not name it
      if (err instanceof ApiError && err.status === 404) {
        markQuestion({ replaces: undefined, storedId: undefined });
      } else keepEdited();
      replaceAssistant(errorMessage(err, t), "error");
    } finally {
      // the server names a new chat from its first question
      window.dispatchEvent(new Event(CHATS_CHANGED));
      if (flight.current === ticket) {
        sendingRef.current = false;
        setSending(false);
        setStreamingId(null);
      }
    }
  }

  function retry(question: string) {
    const failed = messages[messages.length - 2];
    const last = messages[messages.length - 1];
    // an answer saved empty is replaced together with its question
    const saved = last && !last.notice && !last.content ? failed && storedIdOf(failed) : undefined;
    // drop the failed pair; submit adds it again
    setMessages((prev) => prev.slice(0, -2));
    void submit(question, attachment, failed?.replaces ?? saved);
  }

  function edit(id: string, question: string) {
    const start = messages.findIndex((row) => row.id === id);
    if (start < 0) return;
    // the server drops from the first stored question among those leaving the page
    const replaces = messages
      .slice(start)
      .filter((row) => row.role === "user")
      .map(storedIdOf)
      .find(Boolean);
    setMessages(messages.slice(0, start));
    void submit(question, attachment, replaces);
  }

  function jumpToLatest() {
    followRef.current = true;
    setAway(false);
    window.scrollTo({
      top: document.documentElement.scrollHeight,
      behavior: reducedMotion() ? "auto" : "smooth",
    });
  }

  // a file can finish reading after the reader has moved to another chat
  function attach(next: Attachment | null) {
    if (conversationRef.current === conversationId) setAttachment(next);
  }

  if (!conversationId) {
    return (
      <section className="counter">
        <h1>{t("emptyChat")}</h1>
        {createError ? <Alert>{createError}</Alert> : null}
        <Composer
          disabled={creating}
          onSubmit={openChat}
          attachment={attachment}
          onAttach={attach}
        />
        <QuestionPicker
          disabled={creating}
          ask={(question) => void openChat(question)}
        />
        <p className="disclaimer">{t("disclaimer")}</p>
      </section>
    );
  }

  const composerBlocked = loading || loadError !== null;

  return (
    <section className="chat">
      <h1 className="visually-hidden">{t("chatHeading")}</h1>
      <div className="chat-sheet sheet sheet--pile">
        <header className="chat-head">
          <span className="protocol">Prot. n. {protocolOf(conversationId)}</span>
          <span className="print-name">{t("appName")}</span>
        </header>
        {loadError ? <Alert>{loadError}</Alert> : null}
        {loading ? (
          <div className="skeleton" aria-busy="true" aria-label={t("loading")}>
            <span />
            <span />
            <span />
          </div>
        ) : null}
        <MessageList
          messages={messages}
          streamingId={streamingId}
          onRetry={sending ? undefined : retry}
          onEdit={sending ? undefined : edit}
          onAsk={sending ? undefined : (question) => void submit(question)}
        />
        {messages.length === 0 && loadError === null && !loading ? (
          <QuestionPicker disabled={sending} ask={(question) => void submit(question)} />
        ) : null}
      </div>
      <p className="disclaimer">{t("disclaimer")}</p>
      <div className="composer-dock">
        {away ? (
          <button
            type="button"
            className="jump-btn"
            aria-label={t("jumpLatest")}
            title={t("jumpLatest")}
            onClick={jumpToLatest}
          >
            <Icon name="down" />
          </button>
        ) : null}
        <Composer
          // a draft belongs to the chat it was typed in
          key={conversationId}
          disabled={composerBlocked || sending}
          onSubmit={(content) => void submit(content)}
          onStop={sending ? () => abortRef.current?.abort() : undefined}
          attachment={attachment}
          onAttach={attach}
        />
      </div>
    </section>
  );
}
