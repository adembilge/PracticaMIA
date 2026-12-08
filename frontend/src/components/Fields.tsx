import { useEffect, useRef, useState } from "react";
import { useI18n } from "../lib/i18n";
import { stampThud } from "../lib/motion";
import { Icon } from "./Icons";
import { RectStamp } from "./Stamp";

type FieldProps = {
  value: string;
  onChange: (value: string) => void;
  number: number;
};

export function EmailField({ value, onChange, number }: FieldProps) {
  const { t } = useI18n();
  return (
    <div className="field">
      <label className="label" htmlFor="email">
        {number} · {t("email")}
      </label>
      <div className="field-line">
        <input
          id="email"
          type="email"
          name="email"
          autoComplete="email"
          value={value}
          onChange={(event) => onChange(event.target.value)}
          required
        />
      </div>
    </div>
  );
}

export function PasswordField({
  value,
  onChange,
  number,
  label,
  autoComplete,
}: Omit<FieldProps, "number"> & {
  /** Left out where the field stands alone, not on a numbered form. */
  number?: number;
  label?: string;
  autoComplete: "current-password" | "new-password";
}) {
  const { t } = useI18n();
  const [shown, setShown] = useState(false);
  return (
    <div className="field">
      <label className="label" htmlFor="password">
        {number ? `${number} · ` : ""}
        {label ?? t("password")}
      </label>
      <div className="field-line">
        <input
          id="password"
          type={shown ? "text" : "password"}
          name="password"
          autoComplete={autoComplete}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          required
        />
        <button
          type="button"
          className="icon-btn"
          aria-label={t(shown ? "hidePassword" : "showPassword")}
          onClick={() => setShown((current) => !current)}
        >
          <Icon name={shown ? "eyeOff" : "eye"} />
        </button>
      </div>
    </div>
  );
}

/** The receipt shown once a request has been sent, stamped on arrival. */
export function SentReceipt() {
  const { t } = useI18n();
  const stamp = useRef<SVGSVGElement>(null);

  useEffect(() => {
    if (stamp.current) void stampThud(stamp.current, -8);
  }, []);

  return (
    <div className="receipt perf-top" role="status">
      <strong>{t("checkEmail")}</strong>
      <p>{t("checkEmailHint")}</p>
      <RectStamp ref={stamp} text={t("stampSent")} rotate={-8} />
    </div>
  );
}
