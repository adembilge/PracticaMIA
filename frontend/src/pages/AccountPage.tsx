import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Alert } from "../components/Alert";
import { Icon } from "../components/Icons";
import { LangToggle } from "../components/LangToggle";
import { NewPasswordForm } from "../components/NewPasswordForm";
import { deleteAccount, exportAccount } from "../lib/api";
import { useI18n } from "../lib/i18n";
import { supabase } from "../lib/supabase";

export function AccountPage() {
  const { t } = useI18n();
  const navigate = useNavigate();
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [email, setEmail] = useState("");
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const [changing, setChanging] = useState(false);
  const [changed, setChanged] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);

  useEffect(() => {
    void supabase.auth.getSession().then(({ data }) => setEmail(data.session?.user.email ?? ""));
  }, []);

  async function handleExport() {
    setExporting(true);
    setExportError(null);
    try {
      const data = { email, ...(await exportAccount()) };
      const url = URL.createObjectURL(
        new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
      );
      const link = document.createElement("a");
      link.href = url;
      link.download = "practicamia-data.json";
      link.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setExportError(err instanceof Error ? err.message : "Request failed");
    } finally {
      setExporting(false);
    }
  }

  async function handleDelete() {
    setDeleteError(null);
    try {
      await deleteAccount();
    } catch (err) {
      setDeleteError(err instanceof Error ? err.message : "Request failed");
      return;
    }
    await supabase.auth.signOut();
    dialogRef.current?.close();
    navigate("/");
  }

  return (
    <section className="account-sheet sheet sheet--pile">
      <span className="label">{t("accountLabel")}</span>
      <h1>{t("account")}</h1>
      <dl className="account-list">
        <div>
          <dt className="label">{t("email")}</dt>
          <dd>{email}</dd>
        </div>
        <div>
          <dt className="label">{t("language")}</dt>
          <dd>
            <LangToggle />
          </dd>
        </div>
      </dl>
      <button type="button" className="btn-ink" onClick={() => supabase.auth.signOut()}>
        <Icon name="door" />
        {t("signOut")}
      </button>
      <hr className="perf-rule" />
      {changing ? (
        <NewPasswordForm
          onSaved={() => {
            setChanging(false);
            setChanged(true);
          }}
          onCancel={() => setChanging(false)}
        />
      ) : (
        <button
          type="button"
          className="btn-ghost"
          onClick={() => {
            setChanging(true);
            setChanged(false);
          }}
        >
          {t("savePassword")}
        </button>
      )}
      <p className="saved-note" role="status">
        {changed ? t("passwordSaved") : ""}
      </p>
      <hr className="perf-rule" />
      <p className="lead">{t("exportLead")}</p>
      {exportError ? <Alert>{exportError}</Alert> : null}
      <button type="button" className="btn-ghost" disabled={exporting} onClick={() => void handleExport()}>
        <Icon name="download" />
        {t("exportData")}
      </button>
      <hr className="perf-rule" />
      <p className="lead">{t("deleteLead")}</p>
      <button
        type="button"
        className="btn-danger"
        onClick={() => {
          setDeleteError(null);
          dialogRef.current?.showModal();
        }}
      >
        <Icon name="scissors" />
        {t("deleteAccount")}
      </button>
      <dialog ref={dialogRef} className="slip" onClose={() => setDeleteError(null)}>
        <span className="label">{t("confirmLabel")}</span>
        <p>{t("deleteConfirm")}</p>
        {deleteError ? <Alert>{deleteError}</Alert> : null}
        <div className="dialog-actions">
          <button type="button" className="btn-ghost" onClick={() => dialogRef.current?.close()}>
            {t("cancel")}
          </button>
          <button type="button" className="btn-danger" onClick={() => void handleDelete()}>
            {t("deleteAccount")}
          </button>
        </div>
      </dialog>
    </section>
  );
}
