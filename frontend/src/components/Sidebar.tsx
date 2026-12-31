import { Fragment, useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import {
  CHATS_CHANGED,
  deleteConversation,
  errorMessage,
  listConversations,
  pinConversation,
  renameConversation,
  searchChats,
  type ChatHit,
  type Conversation,
} from "../lib/api";
import { ageOf, fold, formatDate, protocolOf } from "../lib/format";
import { useI18n } from "../lib/i18n";
import { slideIn, stampThud, tearAway } from "../lib/motion";
import { supabase } from "../lib/supabase";
import { useTitle } from "../lib/title";
import { Alert } from "./Alert";
import { Icon } from "./Icons";
import { LangToggle } from "./LangToggle";
import { MarcaDaBollo } from "./MarcaDaBollo";
import { RectStamp } from "./Stamp";
import { TransitionLink } from "./TransitionLink";

type SidebarProps = {
  hidden: boolean;
  showClose?: boolean;
  onClose?: () => void;
};

function mergeTitleDrafts(
  rows: Conversation[],
  prevConv: Conversation[],
  prevTitles: Record<string, string>,
  focusedId: string | null,
): Record<string, string> {
  const next = { ...prevTitles };
  for (const row of rows) {
    const lastServer = prevConv.find((c) => c.id === row.id)?.title ?? row.title;
    const draft = prevTitles[row.id] ?? lastServer;
    if (focusedId === row.id && draft !== lastServer) {
      next[row.id] = draft;
    } else {
      next[row.id] = row.title;
    }
  }
  return next;
}

function SavedStamp({ text }: { text: string }) {
  const ref = useRef<SVGSVGElement>(null);
  useLayoutEffect(() => {
    if (ref.current) void stampThud(ref.current, -8);
  }, []);
  return <RectStamp ref={ref} className="file-saved" text={text} rotate={-8} />;
}

export function Sidebar({ hidden, showClose, onClose }: SidebarProps) {
  const { t, lang } = useI18n();
  const location = useLocation();
  const navigate = useNavigate();
  const dialogRef = useRef<HTMLDialogElement>(null);
  const dialogTextId = useId();
  const listRef = useRef<HTMLUListElement>(null);
  const focusedTitleIdRef = useRef<string | null>(null);
  const enteredRef = useRef(false);
  // only the newest request for the list may fill it
  const latestRef = useRef(0);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [titles, setTitles] = useState<Record<string, string>>({});
  const [historyError, setHistoryError] = useState<string | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [renameError, setRenameError] = useState(false);
  const [savedId, setSavedId] = useState<string | null>(null);
  const [deleteId, setDeleteId] = useState<string | null>(null);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [searching, setSearching] = useState(false);
  const [folded, setFolded] = useState<ReadonlySet<string>>(() => new Set());
  const needle = fold(search.trim());
  // "New chat" is how the server marks a chat it has not named yet
  const nameOf = (title: string) => (title === "New chat" ? t("newChat") : title);
  // titles are matched here at once; the words inside the chats are looked up on the server
  const query = search.trim().length > 1 ? search.trim() : "";
  const [found, setFound] = useState<{ query: string; hits: ChatHit[]; failed?: boolean }>({
    query: "",
    hits: [],
  });
  const looking = query !== "" && found.query !== query;
  const hits = new Map(
    (query && !looking ? found.hits : []).map((hit) => [hit.conversation_id, hit]),
  );
  const matching = needle
    ? conversations.filter((row) => fold(nameOf(row.title)).includes(needle) || hits.has(row.id))
    : conversations;
  // pinned chats come first; the sort keeps the order inside both parts
  const shown = [...matching].sort((a, b) => Number(b.pinned ?? false) - Number(a.pinned ?? false));
  const groupOf = (row: Conversation) => (row.pinned ? "pinned" : ageOf(row.updated_at));

  const page = ["/privacy", "/terms"].includes(location.pathname)
    ? location.pathname.slice(1)
    : location.pathname.split("/")[2];
  const open = conversations.find((row) => location.pathname === `/app/c/${row.id}`);
  useTitle(
    page === "c"
      ? open && nameOf(open.title)
      : page
        ? t(page)
        : t("newChat"),
  );

  async function refresh() {
    const ticket = ++latestRef.current;
    try {
      const rows = await listConversations();
      if (ticket !== latestRef.current) return;
      setHistoryError(null);
      setConversations((prevConv) => {
        setTitles((prevTitles) =>
          mergeTitleDrafts(rows, prevConv, prevTitles, focusedTitleIdRef.current),
        );
        return rows;
      });
      setLoaded(true);
    } catch (err) {
      if (err instanceof Error && err.message === "Sign in again.") {
        navigate("/");
        return;
      }
      if (ticket !== latestRef.current) return;
      setHistoryError(errorMessage(err, t));
    }
  }

  useEffect(() => {
    void refresh();
  }, [location.pathname]);

  useEffect(() => {
    const onChange = () => void refresh();
    window.addEventListener(CHATS_CHANGED, onChange);
    return () => window.removeEventListener(CHATS_CHANGED, onChange);
  }, []);

  useLayoutEffect(() => {
    if (enteredRef.current || !listRef.current || conversations.length === 0) return;
    enteredRef.current = true;
    slideIn([...listRef.current.children].slice(0, 12), 35);
  }, [conversations]);

  useEffect(() => {
    if (!savedId) return;
    const timer = window.setTimeout(() => setSavedId(null), 1600);
    return () => window.clearTimeout(timer);
  }, [savedId]);

  // a click anywhere else leaves the name as it was
  useEffect(() => {
    if (!editingId) return;
    function onPointerDown(event: PointerEvent) {
      if ((event.target as Element).closest(".file-edit")) return;
      focusedTitleIdRef.current = null;
      setEditingId(null);
    }
    document.addEventListener("pointerdown", onPointerDown);
    return () => document.removeEventListener("pointerdown", onPointerDown);
  }, [editingId]);

  useEffect(() => {
    if (!query) return;
    const abort = new AbortController();
    // wait for a pause in the typing
    const timer = window.setTimeout(() => {
      searchChats(query, abort.signal).then(
        (hits) => !abort.signal.aborted && setFound({ query, hits }),
        () => !abort.signal.aborted && setFound({ query, hits: [], failed: true }),
      );
    }, 300);
    return () => {
      window.clearTimeout(timer);
      abort.abort();
    };
  }, [query]);

  function closeSearch() {
    setFound({ query: "", hits: [] });
    setSearch("");
    setSearching(false);
  }

  function toggleGroup(group: string) {
    setFolded((prev) => {
      const next = new Set(prev);
      if (!next.delete(group)) next.add(group);
      return next;
    });
  }

  async function saveTitle(id: string) {
    const title = titles[id]?.trim();
    if (!title) return;
    setRenameError(false);
    try {
      const updated = await renameConversation(id, title);
      setConversations((prev) => prev.map((row) => (row.id === id ? updated : row)));
      setTitles((prev) => ({ ...prev, [id]: updated.title }));
      focusedTitleIdRef.current = null;
      setEditingId(null);
      setSavedId(id);
    } catch {
      /* keep draft */
      setRenameError(true);
    }
  }

  function startRename(row: Conversation) {
    setTitles((prev) => ({ ...prev, [row.id]: row.title }));
    setRenameError(false);
    setEditingId(row.id);
  }

  function cancelRename(row: Conversation) {
    setTitles((prev) => ({ ...prev, [row.id]: row.title }));
    focusedTitleIdRef.current = null;
    setEditingId(null);
  }

  async function togglePin(row: Conversation) {
    try {
      const updated = await pinConversation(row.id, !row.pinned);
      setHistoryError(null);
      setConversations((prev) => prev.map((item) => (item.id === row.id ? updated : item)));
    } catch {
      setHistoryError(t("pinFailed"));
    }
  }

  function openDelete(id: string) {
    setDeleteId(id);
    setDeleteError(null);
    dialogRef.current?.showModal();
  }

  async function confirmDelete() {
    if (!deleteId) return;
    setDeleteError(null);
    try {
      await deleteConversation(deleteId);
    } catch (err) {
      setDeleteError(errorMessage(err, t));
      return;
    }
    dialogRef.current?.close();
    const removed = deleteId;
    setDeleteId(null);
    const row = listRef.current?.querySelector<HTMLElement>(`[data-id="${CSS.escape(removed)}"]`);
    if (row) await tearAway(row);
    setConversations((prev) => prev.filter((item) => item.id !== removed));
    if (window.location.pathname === `/app/c/${removed}`) {
      navigate("/app");
    }
  }

  return (
    <aside className={hidden ? "sidebar is-closed" : "sidebar"} inert={hidden}>
      <div className="sidebar-head">
        <span className="brand">
          <MarcaDaBollo size={30} />
          {t("appName")}
        </span>
        <LangToggle />
        {showClose ? (
          <button type="button" className="icon-btn sidebar-close" aria-label={t("close")} onClick={onClose}>
            <Icon name="close" />
          </button>
        ) : null}
      </div>
      <TransitionLink to="/app" className="btn-ink block">
        <Icon name="plus" />
        {t("newChat")}
      </TransitionLink>
      <div className="history">
        <div className="history-head">
          <span className="label">{t("historyLabel")}</span>
          {conversations.length > 1 ? (
            <button
              type="button"
              className="text-btn"
              aria-label={t("searchChats")}
              title={t("searchChats")}
              aria-expanded={searching}
              onClick={() => (searching ? closeSearch() : setSearching(true))}
            >
              <Icon name="search" />
            </button>
          ) : null}
        </div>
        {historyError ? <Alert>{historyError}</Alert> : null}
        {loaded && conversations.length === 0 ? (
          <p className="history-empty">{t("historyEmpty")}</p>
        ) : null}
        {searching ? (
          <label className="history-search">
            <Icon name="search" />
            <input
              autoFocus
              type="search"
              value={search}
              placeholder={t("searchChats")}
              aria-label={t("searchChats")}
              onChange={(event) => setSearch(event.target.value)}
              onKeyDown={(event) => {
                if (event.key !== "Escape") return;
                event.stopPropagation();
                closeSearch();
              }}
            />
          </label>
        ) : null}
        {query && !looking && found.failed ? <Alert>{t("searchFailed")}</Alert> : null}
        {needle && shown.length === 0 && !(query && found.failed) ? (
          <p className={looking ? "history-empty dots" : "history-empty"} role="status">
            {t(looking ? "searching" : "searchNone")}
          </p>
        ) : null}
        <ul ref={listRef}>
          {shown.map((row, index) => {
            const path = `/app/c/${row.id}`;
            const active = location.pathname === path;
            const group = groupOf(row);
            const starts = index === 0 || groupOf(shown[index - 1]) !== group;
            const hit = hits.get(row.id);
            return (
              <Fragment key={row.id}>
              {starts ? (
                <li className="history-group">
                  <button
                    type="button"
                    className="label"
                    aria-expanded={Boolean(needle) || !folded.has(group)}
                    onClick={() => toggleGroup(group)}
                  >
                    {t(group)}
                    <Icon name="chevron" />
                  </button>
                </li>
              ) : null}
              {/* a search looks inside folded groups too */}
              {needle || !folded.has(group) ? (
              <li data-id={row.id} className={active ? "file is-active" : "file"}>
                <div className="file-inner">
                  <span className="file-stub" aria-hidden="true" />
                  <span className="perf-stub" aria-hidden="true" />
                  {editingId === row.id ? (
                    <div className="file-edit">
                      <div className="file-edit-row">
                        <input
                          autoFocus
                          aria-label={t("renameChat")}
                          maxLength={60}
                          value={titles[row.id] ?? row.title}
                          onFocus={(event) => {
                            focusedTitleIdRef.current = row.id;
                            event.target.select();
                          }}
                          onBlur={() => {
                            if (focusedTitleIdRef.current === row.id) {
                              focusedTitleIdRef.current = null;
                            }
                          }}
                          onChange={(event) =>
                            setTitles((prev) => ({ ...prev, [row.id]: event.target.value }))
                          }
                          onKeyDown={(event) => {
                            if (event.key === "Enter") void saveTitle(row.id);
                            if (event.key === "Escape") {
                              event.stopPropagation();
                              cancelRename(row);
                            }
                          }}
                        />
                        <button type="button" className="icon-btn" aria-label={t("save")} onClick={() => void saveTitle(row.id)}>
                          <Icon name="check" />
                        </button>
                        <button type="button" className="icon-btn" aria-label={t("cancel")} onClick={() => cancelRename(row)}>
                          <Icon name="close" />
                        </button>
                      </div>
                      {renameError ? <Alert>{t("renameFailed")}</Alert> : null}
                    </div>
                  ) : (
                    <>
                      <TransitionLink
                        to={path}
                        className="file-link"
                        aria-current={active ? "page" : undefined}
                      >
                        <span className="file-title">{nameOf(row.title)}</span>
                        {hit ? (
                          <span className="file-hit">
                            {hit.before}
                            <mark>{hit.match}</mark>
                            {hit.after}
                          </span>
                        ) : null}
                        <span className="file-meta">
                          {protocolOf(row.id)} · {formatDate(row.updated_at, lang)}
                        </span>
                      </TransitionLink>
                      <span className="file-actions">
                        <button type="button" className="icon-btn" aria-label={`${t(row.pinned ? "unpinChat" : "pinChat")}: ${nameOf(row.title)}`} title={t(row.pinned ? "unpinChat" : "pinChat")} onClick={() => void togglePin(row)}>
                          <Icon name={row.pinned ? "unpin" : "pin"} />
                        </button>
                        <button type="button" className="icon-btn" aria-label={`${t("renameChat")}: ${nameOf(row.title)}`} onClick={() => startRename(row)}>
                          <Icon name="pencil" />
                        </button>
                        <button type="button" className="icon-btn" aria-label={`${t("delete")}: ${nameOf(row.title)}`} onClick={() => openDelete(row.id)}>
                          <Icon name="scissors" />
                        </button>
                      </span>
                    </>
                  )}
                  {savedId === row.id ? <SavedStamp text={t("stampSaved")} /> : null}
                </div>
              </li>
              ) : null}
              </Fragment>
            );
          })}
        </ul>
      </div>
      <nav className="side-nav">
        <TransitionLink to="/app/sources" aria-current={location.pathname === "/app/sources" ? "page" : undefined}>
          <Icon name="folder" />
          {t("sources")}
        </TransitionLink>
        <TransitionLink to="/app/account" aria-current={location.pathname === "/app/account" ? "page" : undefined}>
          <Icon name="user" />
          {t("account")}
        </TransitionLink>
        <TransitionLink to="/privacy" aria-current={location.pathname === "/privacy" ? "page" : undefined}>
          <Icon name="shield" />
          {t("privacy")}
        </TransitionLink>
        <TransitionLink to="/terms" aria-current={location.pathname === "/terms" ? "page" : undefined}>
          <Icon name="shield" />
          {t("terms")}
        </TransitionLink>
        <button type="button" onClick={() => supabase.auth.signOut()}>
          <Icon name="door" />
          {t("signOut")}
        </button>
      </nav>
      <dialog
        ref={dialogRef}
        className="slip"
        onClose={() => setDeleteError(null)}
        aria-labelledby={dialogTextId}
      >
        <span className="label">{t("confirmLabel")}</span>
        <p id={dialogTextId}>{t("deleteChat")}</p>
        {deleteError ? <Alert>{deleteError}</Alert> : null}
        <div className="dialog-actions">
          <button type="button" className="btn-ghost" onClick={() => dialogRef.current?.close()}>
            {t("cancel")}
          </button>
          <button type="button" className="btn-danger" onClick={() => void confirmDelete()}>
            <Icon name="scissors" />
            {t("delete")}
          </button>
        </div>
      </dialog>
    </aside>
  );
}
