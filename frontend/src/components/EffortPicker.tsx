import { useState } from "react";
import { useI18n } from "../lib/i18n";
import { Icon } from "./Icons";
import { Menu } from "./Menu";

const LEVELS = ["low", "medium", "high"] as const;
type Level = (typeof LEVELS)[number];

const KEY = "practica.effort";
const NAMES: Record<Level, string> = { low: "effortLow", medium: "effortMedium", high: "effortHigh" };

function stored(): Level {
  const value = localStorage.getItem(KEY);
  return LEVELS.find((level) => level === value) ?? "medium";
}

/** Looks only, for now: the choice is remembered but not sent with the question. */
export function EffortPicker() {
  const { t } = useI18n();
  const [level, setLevel] = useState(stored);

  return (
    <Menu
      label={`${t("effort")}: ${t(NAMES[level])}`}
      buttonClass={`effort-btn effort--${level}`}
      align="right"
      button={
        <>
          {t(NAMES[level])}
          <Icon name="chevron" />
        </>
      }
    >
      {(close) =>
        LEVELS.map((option) => (
          <button
            key={option}
            type="button"
            className={`menu-item effort--${option}`}
            aria-pressed={option === level}
            onClick={() => {
              localStorage.setItem(KEY, option);
              setLevel(option);
              close();
            }}
          >
            <span className="effort-dot" aria-hidden="true" />
            {t(NAMES[option])}
          </button>
        ))
      }
    </Menu>
  );
}
