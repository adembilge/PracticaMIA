import { useI18n } from "../lib/i18n";
import { Alert } from "./Alert";

type PiiWarningProps = {
  found: string[];
  onEdit: () => void;
  onSend: () => void;
};

/** Stops a question that seems to carry a document number, until the writer decides. */
export function PiiWarning({ found, onEdit, onSend }: PiiWarningProps) {
  const { t } = useI18n();
  return (
    <div className="pii">
      <Alert>
        <span className="pii-text">
          <strong>{t("piiTitle")}.</strong> {found.map((key) => t(key)).join(" ")} {t("piiAdvice")}
        </span>
        <span className="pii-actions">
          <button type="button" className="btn-ghost" onClick={onEdit}>
            {t("piiEdit")}
          </button>
          <button type="button" className="btn-danger" onClick={onSend}>
            {t("piiSend")}
          </button>
        </span>
      </Alert>
    </div>
  );
}
