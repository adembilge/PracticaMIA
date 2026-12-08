import { useState } from "react";
import { Icon } from "../components/Icons";
import { fold } from "../lib/format";
import { GLOSSARY } from "../lib/glossary";
import { useI18n } from "../lib/i18n";

const SORTED = [...GLOSSARY].sort((a, b) => a.term.localeCompare(b.term, "it"));

export function GlossaryPage() {
  const { t, lang } = useI18n();
  const [search, setSearch] = useState("");
  const needle = fold(search.trim());
  const shown = needle
    ? SORTED.filter((entry) => fold(`${entry.term} ${entry[lang]}`).includes(needle))
    : SORTED;

  return (
    <>
      <header className="sources-head">
        <h1>{t("glossary")}</h1>
        <p className="lead">{t("glossaryLead")}</p>
      </header>
      <label className="history-search sources-search">
        <Icon name="search" />
        <input
          type="search"
          value={search}
          placeholder={t("searchGlossary")}
          aria-label={t("searchGlossary")}
          onChange={(event) => setSearch(event.target.value)}
        />
      </label>
      {shown.length === 0 ? (
        <p className="empty-folder typed" role="status">
          {t("searchGlossaryNone")}
        </p>
      ) : (
        <dl className="glossary">
          {shown.map((entry) => (
            <div key={entry.term}>
              <dt lang="it">{entry.term}</dt>
              <dd>{entry[lang]}</dd>
            </div>
          ))}
        </dl>
      )}
    </>
  );
}
