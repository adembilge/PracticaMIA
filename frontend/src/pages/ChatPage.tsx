import { useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { Alert } from "../components/Alert";
import { Composer } from "../components/Composer";
import { MessageList, type UiMessage } from "../components/MessageList";
import { createConversation, listMessages, streamMessage } from "../lib/api";
import { formatDate, protocolOf } from "../lib/format";
import { useI18n } from "../lib/i18n";
import { pendingQuestion } from "../lib/pending";
import { pageTurn, reducedMotion } from "../lib/motion";

const EXAMPLES: Record<"en" | "it", string[]> = {
  en: [
    "How do I renew a residence permit?",
    "How do I change my registered address?",
    "How do I apply for Italian citizenship by residence?",
  ],
  it: [
    "Come rinnovo il permesso di soggiorno?",
    "Come cambio residenza?",
    "Come chiedo la cittadinanza per residenza?",
  ],
};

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
  const sendingRef = useRef(false);
  const flight = useRef(0);
  const conversationRef = useRef(conversationId);
  conversationRef.current = conversationId;
  const followRef = useRef(true);

  // keep the newest text in view unless the reader has scrolled away from it
  useEffect(() => {
    function onScroll() {
      const root = document.documentElement;
      followRef.current = root.scrollHeight - root.scrollTop - root.clientHeight < 120;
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
    followRef.current = true;
    if (!conversationId) {
      setMessages([]);
      setLoadError(null);
      return;
    }
    setMessages([]);
    setLoadError(null);
    let cancelled = false;
    setLoading(true);
    (async () => {
      try {
        const rows = await listMessages(conversationId);
        if (!cancelled) {
          setMessages(rows);
          setLoadError(null);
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
        const message = err instanceof Error ? err.message : "Request failed";
        setLoadError(message);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [conversationId, navigate]);

  async function startNewChat() {
    if (creating) return;
    setCreating(true);
    setCreateError(null);
    try {
      const conv = await createConversation("New chat");
      pageTurn(() => navigate(`/app/c/${conv.id}`));
    } catch (err) {
      if (err instanceof Error && err.message === "Sign in again.") {
        navigate("/");
        return;
      }
      setCreateError(err instanceof Error ? err.message : "Request failed");
    } finally {
      setCreating(false);
    }
  }

  async function submit(content: string) {
    const trimmed = content.trim();
    if (!trimmed || !conversationId || sendingRef.current || loading || loadError) return;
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
      { id: `pending-user-${stamp}`, role: "user", content: trimmed, citations: [] },
      { id: assistantId, role: "assistant", content: "", citations: [] },
    ]);

    function stillHere() {
      return conversationRef.current === requestConversation && flight.current === ticket;
    }

    function replaceAssistant(text: string, notice?: UiMessage["notice"]) {
      if (!stillHere()) return;
      setMessages((prev) =>
        prev.map((row) => (row.id === assistantId ? { ...row, content: text, notice } : row)),
      );
    }

    try {
      await streamMessage(
        requestConversation,
        trimmed,
        {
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
            if (code === "quota_user" || code === "quota_global") {
              replaceAssistant(t("quota"), "quota");
            } else replaceAssistant(message, "error");
          },
        },
        lang,
      );
    } catch (err) {
      if (err instanceof Error && err.message === "Sign in again.") {
        navigate("/");
        return;
      }
      replaceAssistant(err instanceof Error ? err.message : "API unreachable", "error");
    } finally {
      if (flight.current === ticket) {
        sendingRef.current = false;
        setSending(false);
        setStreamingId(null);
      }
    }
  }

  if (!conversationId) {
    return (
      <section className="counter">
        <span className="label">{t("counterLabel")}</span>
        <h1>{t("emptyChat")}</h1>
        <div className="note">
          <span className="label">{t("noticeLabel")}</span>
          {t("disclaimer")}
        </div>
        {pendingQuestion.read() ? <p className="typed">{t("pendingReady")}</p> : null}
        {createError ? <Alert>{createError}</Alert> : null}
        <div className="dispenser">
          <div className="slot" aria-hidden="true" />
          <div className="slot-mouth" aria-hidden="true">
            {creating ? (
              <div className="ticket">
                <span className="label">{t("ticketLabel")}</span>
                <b>{formatDate(new Date().toISOString(), lang)}</b>
              </div>
            ) : null}
          </div>
          <button type="button" className="seal" disabled={creating} onClick={() => void startNewChat()}>
            {t("newChat")}
          </button>
        </div>
      </section>
    );
  }

  const composerBlocked = loading || loadError !== null;
  const examples = EXAMPLES[lang];

  return (
    <section className="chat">
      <h1 className="visually-hidden">{t("chatHeading")}</h1>
      <div className="chat-sheet sheet sheet--pile">
        <header className="chat-head">
          <span className="protocol">Prot. n. {protocolOf(conversationId)}</span>
        </header>
        {loadError ? <Alert>{loadError}</Alert> : null}
        {loading ? (
          <div className="skeleton" aria-busy="true" aria-label={t("loading")}>
            <span />
            <span />
            <span />
          </div>
        ) : null}
        <MessageList messages={messages} streamingId={streamingId} />
        {messages.length === 0 && loadError === null && !loading ? (
          <div className="examples">
            <span className="label">{t("examplesLabel")}</span>
            {examples.map((question, index) => (
              <button
                key={question}
                type="button"
                className="example"
                disabled={sending}
                onClick={() => void submit(question)}
              >
                <span className="example-mod" aria-hidden="true">
                  MOD. {index + 1}
                </span>
                <span>{question}</span>
              </button>
            ))}
          </div>
        ) : null}
      </div>
      <p className="disclaimer">{t("disclaimer")}</p>
      <div className="composer-dock">
        <Composer disabled={composerBlocked || sending} onSubmit={(content) => void submit(content)} />
      </div>
    </section>
  );
}
