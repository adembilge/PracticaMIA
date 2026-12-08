export function protocolOf(id: string): string {
  return id.replace(/-/g, "").slice(0, 6).toUpperCase();
}

export function formatDate(iso: string, lang: "en" | "it"): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  return new Intl.DateTimeFormat(lang === "it" ? "it-IT" : "en-GB", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  }).format(date);
}

/** Which heading a chat is listed under. The week is the last seven calendar days. */
export function ageOf(iso: string, now = new Date()): "ageToday" | "ageWeek" | "ageOlder" {
  const date = new Date(iso);
  const start = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  if (date >= start) return "ageToday";
  start.setDate(start.getDate() - 6);
  return date >= start ? "ageWeek" : "ageOlder";
}

/** Case and accent insensitive, so "identita" finds "identità". */
export function fold(text: string): string {
  return text.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();
}

export function hostOf(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}
