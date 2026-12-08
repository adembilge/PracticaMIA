import { useEffect } from "react";

const APP = "PracticaMIA";

/** Names the browser tab after the page, so several tabs can be told apart. */
export function useTitle(page?: string) {
  useEffect(() => {
    document.title = page ? `${page} · ${APP}` : APP;
  }, [page]);
}
