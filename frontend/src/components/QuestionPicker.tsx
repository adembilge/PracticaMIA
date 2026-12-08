import { useState } from "react";
import { GENERAL_EXAMPLES, TOPIC_EXAMPLES } from "../lib/examples";
import { useI18n } from "../lib/i18n";
import { TOPIC_ORDER, topicLabel } from "../lib/topics";

type QuestionPickerProps = {
  ask: (question: string) => void;
  disabled: boolean;
  /** The subject to open on, when the reader came from the list of sources. */
  initialTopic?: string;
};

export function QuestionPicker({ ask, disabled, initialTopic }: QuestionPickerProps) {
  const { t, lang } = useI18n();
  const [topic, setTopic] = useState(initialTopic ?? "");
  const questions = (TOPIC_EXAMPLES[topic] ?? GENERAL_EXAMPLES)[lang];

  return (
    <div className="examples">
      <span className="label">{t("examplesLabel")}</span>
      <div className="chips" role="group" aria-label={t("topicIndexTitle")}>
        {["", ...TOPIC_ORDER].map((key) => (
          <button
            key={key}
            type="button"
            className="chip"
            aria-pressed={topic === key}
            onClick={() => setTopic(key)}
          >
            {key ? topicLabel(t, key) : t("topicCommon")}
          </button>
        ))}
      </div>
      {questions.map((question, index) => (
        <button
          key={question}
          type="button"
          className="example"
          disabled={disabled}
          onClick={() => ask(question)}
        >
          <span className="example-mod" aria-hidden="true">
            MOD. {index + 1}
          </span>
          <span>{question}</span>
        </button>
      ))}
    </div>
  );
}
