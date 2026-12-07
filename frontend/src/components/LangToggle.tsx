import { useI18n } from "../lib/i18n";

export function LangToggle() {
  const { t, lang, setLang } = useI18n();
  return (
    <div className="lang" role="group" aria-label={t("language")} data-lang={lang}>
      {(["en", "it"] as const).map((code) => (
        <button
          key={code}
          type="button"
          lang={code}
          aria-pressed={lang === code}
          onClick={() => setLang(code)}
        >
          {code.toUpperCase()}
        </button>
      ))}
    </div>
  );
}
