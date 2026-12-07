/** Mirrors _TOPIC_ORDER in backend/app/rag/topics.py. */
export const TOPIC_ORDER = [
  "immigrazione",
  "cittadinanza",
  "anagrafe",
  "identita_digitale",
  "lavoro_previdenza",
  "fisco",
  "sanita",
  "giustizia",
  "famiglia",
  "impresa",
  "istruzione",
  "mobilita",
  "casa",
];

export function topicLabel(t: (key: string) => string, topic: string): string {
  const key = `topic.${topic}`;
  const label = t(key);
  return label === key ? topic : label;
}
