import { useLayoutEffect, useRef, useState } from "react";
import type { Citation } from "../lib/api";
import { hostOf } from "../lib/format";
import { useI18n } from "../lib/i18n";
import { slideIn } from "../lib/motion";
import { Icon } from "./Icons";
import { PassageDialog } from "./PassageDialog";

// two official pages are still stored at an http:// address; any other scheme is never a link
// two passages of one page (or of one article) are one source, with both texts behind it
export function visibleCitations(citations: Citation[]): Citation[] {
  const pages = new Map<string, Citation>();
  for (const citation of citations) {
    if (typeof citation?.url !== "string" || !/^https?:\/\//.test(citation.url)) continue;
    const page = `${citation.url}\n${citation.heading ?? ""}`;
    const first = pages.get(page);
    if (!first) pages.set(page, citation);
    else if (first.passage && citation.passage)
      pages.set(page, { ...first, passage: `${first.passage}\n\n${citation.passage}` });
  }
  return [...pages.values()];
}

const STALE_AFTER_DAYS = 90;

function isStale(fetchedAt: string): boolean {
  return Date.now() - Date.parse(fetchedAt) > STALE_AFTER_DAYS * 86_400_000;
}

type CitationListProps = {
  citations: Citation[];
  animateIn?: boolean;
};

export function CitationList({ citations, animateIn = false }: CitationListProps) {
  const { t } = useI18n();
  const list = useRef<HTMLUListElement>(null);
  const visible = visibleCitations(citations);
  const [open, setOpen] = useState<Citation | null>(null);

  useLayoutEffect(() => {
    if (animateIn && list.current) slideIn([...list.current.children], 70, 200, -14);
  }, [animateIn, visible.length]);

  if (visible.length === 0) return null;
  return (
    <>
    <ul className="citations" ref={list}>
      {visible.map((citation, index) => (
        <li key={`${citation.url}-${index}`}>
          <div className="citation-wrap" style={{ height: "100%" }}>
            <a className="citation perf-top" href={citation.url} target="_blank" rel="noreferrer">
              <span className="citation-no">
                <span>
                  N. {index + 1} · {hostOf(citation.url)}
                </span>
                <Icon name="external" />
              </span>
              <span className="citation-title">{citation.title}</span>
              {citation.heading && citation.heading !== citation.title ? (
                <span className="citation-heading">{citation.heading}</span>
              ) : null}
              {citation.chunk_id && isStale(citation.fetched_at) ? (
                <span className="citation-stale">
                  <Icon name="alert" />
                  {t("staleSource")}
                </span>
              ) : null}
              {citation.chunk_id === "" ? (
                <span className="citation-foot">{t("officialPortal")}</span>
              ) : null}
              <span className="citation-url">{citation.url}</span>
              <span className="visually-hidden">{t("opensNewTab")}</span>
            </a>
            {citation.chunk_id ? (
              <button
                type="button"
                className="citation-peek"
                aria-label={`${t("showPassage")}: N. ${index + 1}`}
                onClick={() => setOpen(citation)}
              >
                <Icon name="eye" />
                {t("showPassage")}
              </button>
            ) : null}
          </div>
        </li>
      ))}
    </ul>
    {open ? <PassageDialog citation={open} onClose={() => setOpen(null)} /> : null}
    </>
  );
}
