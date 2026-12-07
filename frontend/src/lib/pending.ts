/** A question picked before signing in, kept for this tab until the composer takes it. */
const KEY = "practica.pending";

export const pendingQuestion = {
  read: (): string => sessionStorage.getItem(KEY) ?? "",
  keep: (question: string) => sessionStorage.setItem(KEY, question),
  clear: () => sessionStorage.removeItem(KEY),
};
