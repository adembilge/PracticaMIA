import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Alert } from "../components/Alert";
import { Icon } from "../components/Icons";
import { RectStamp } from "../components/Stamp";
import { listSources, type Source } from "../lib/api";
import { TOPIC_EXAMPLES } from "../lib/examples";
import { fold, formatDate, hostOf } from "../lib/format";
import { useI18n } from "../lib/i18n";
import { pageTurn, reducedMotion } from "../lib/motion";
import { TOPIC_ORDER, topicLabel } from "../lib/topics";

const STATUS = {
  ok: { key: "statusOk", tone: "ok" },
  pending: { key: "statusPending", tone: "muted" },
  error: { key: "statusError", tone: "alert" },
} as const;

function rank(topic: string): number {
  const index = TOPIC_ORDER.indexOf(topic);
  return index === -1 ? TOPIC_ORDER.length : index;
}

function jumpTo(topic: string) {
  const folder = document.getElementById(`topic-${topic}`);
  if (!(folder instanceof HTMLDetailsElement)) return;
  folder.open = true;
  folder.scrollIntoView({ behavior: reducedMotion() ? "auto" : "smooth" });
  folder.querySelector("summary")?.focus({ preventScroll: true });
  folder.classList.remove("is-flash");
  void folder.offsetWidth; // restart the flash if it is still running
  folder.classList.add("is-flash");
}

function SourceRow({ row }: { row: Source }) {
  const { t, lang } = useI18n();
  const status = STATUS[row.status as keyof typeof STATUS];
  return (
    <li className="source-row">
      <span className="source-name">{row.name}</span>
      <RectStamp
        small
        rotate={-3}
        tone={status?.tone ?? "muted"}
        text={status ? t(status.key) : row.status}
      />
      <span className="source-meta">
        <a href={row.portal_url} target="_blank" rel="noreferrer">
          {hostOf(row.portal_url)}
          <Icon name="external" />
          <span className="visually-hidden">{t("opensNewTab")}</span>
        </a>
        {row.last_crawled_at ? (
          <time className="typed" dateTime={row.last_crawled_at}>
            {t("lastCrawled")} {formatDate(row.last_crawled_at, lang)}
          </time>
        ) : (
          <span className="typed">{t("neverCrawled")}</span>
        )}
      </span>
    </li>
  );
}

export function SourcesPage() {
  const { t } = useI18n();
  const navigate = useNavigate();
  const [sources, setSources] = useState<Source[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const needle = fold(search.trim());
  // on small screens only the first folder starts open
  const [narrow] = useState(() => window.matchMedia("(max-width: 800px)").matches);

  useEffect(() => {
    void (async () => {
      try {
        setSources(await listSources());
      } catch (err) {
        if (err instanceof Error && err.message === "Sign in again.") {
          navigate("/");
          return;
        }
        const message = err instanceof Error ? err.message : "Failed to load sources.";
        setError(message);
      }
    })();
  }, [navigate]);

  const byTopic = useMemo(() => {
    const groups = new Map<string, Source[]>();
    for (const row of sources ?? []) {
      const list = groups.get(row.topic) ?? [];
      list.push(row);
      groups.set(row.topic, list);
    }
    return [...groups.entries()].sort(
      ([a], [b]) => rank(a) - rank(b) || a.localeCompare(b),
    );
  }, [sources]);

  // a subject name keeps all its sources; otherwise each source is matched on its own
  const shown = needle
    ? byTopic
        .map(([topic, rows]): [string, Source[]] => [
          topic,
          fold(topicLabel(t, topic)).includes(needle)
            ? rows
            : rows.filter((row) => fold(`${row.name} ${hostOf(row.portal_url)}`).includes(needle)),
        ])
        .filter(([, rows]) => rows.length > 0)
    : byTopic;

  const header = (
    <header className="sources-head">
      <h1>{t("sources")}</h1>
      {sources?.length ? (
        <span className="label">
          {t("sourcesSummary")
            .replace("{n}", String(sources.length))
            .replace("{m}", String(byTopic.length))}
        </span>
      ) : null}
      <p className="lead">{t("sourcesLead")}</p>
    </header>
  );

  if (error) {
    return (
      <>
        {header}
        <Alert>{error}</Alert>
      </>
    );
  }

  if (sources === null) {
    return (
      <>
        {header}
        <div className="skeleton" aria-busy="true" aria-label={t("loading")}>
          <span />
          <span />
          <span />
        </div>
      </>
    );
  }

  if (sources.length === 0) {
    return (
      <>
        {header}
        <p className="empty-folder typed">{t("noSources")}</p>
      </>
    );
  }

  return (
    <>
      {header}
      <label className="history-search sources-search">
        <Icon name="search" />
        <input
          type="search"
          value={search}
          placeholder={t("searchSources")}
          aria-label={t("searchSources")}
          onChange={(event) => setSearch(event.target.value)}
        />
      </label>
      {shown.length === 0 ? (
        <p className="empty-folder typed" role="status">
          {t("searchSourcesNone")}
        </p>
      ) : null}
      <div className="sources-grid">
        <nav className="tab-index" aria-label={t("topicIndexTitle")}>
          {shown.map(([topic, rows]) => (
            <button key={topic} type="button" onClick={() => jumpTo(topic)}>
              <span>{topicLabel(t, topic)}</span>
              <span className="count">{rows.length}</span>
            </button>
          ))}
        </nav>
        <div>
          {shown.map(([topic, rows], index) => (
            <details
              key={topic}
              id={`topic-${topic}`}
              className="folder"
              open={Boolean(needle) || !narrow || index === 0}
              style={{ animationDelay: `${Math.min(index, 8) * 55}ms` }}
            >
              <summary>
                <span className="folder-tab">
                  <h2>{topicLabel(t, topic)}</h2>
                  <span className="count">{rows.length}</span>
                </span>
              </summary>
              <ul className="folder-body">
                {rows.map((row) => (
                  <SourceRow key={row.id} row={row} />
                ))}
                {TOPIC_EXAMPLES[topic] ? (
                  <li className="folder-ask">
                    <button
                      type="button"
                      className="btn-ghost btn-small"
                      onClick={() => pageTurn(() => navigate("/app", { state: { topic } }))}
                    >
                      {t("askTopic")}
                    </button>
                  </li>
                ) : null}
              </ul>
            </details>
          ))}
        </div>
      </div>
    </>
  );
}
