/** Prints one answer with its question; the print styles hide the rest of the chat. */
export function printTurn(answer: Element) {
  const marked: Element[] = [answer];
  let before = answer.previousElementSibling;
  while (before && !before.classList.contains("turn--user")) before = before.previousElementSibling;
  if (before) marked.push(before);

  function clear() {
    document.body.classList.remove("print-one");
    document.querySelectorAll(".is-printed").forEach((el) => el.classList.remove("is-printed"));
  }

  clear();
  marked.forEach((el) => el.classList.add("is-printed"));
  document.body.classList.add("print-one");
  window.addEventListener("afterprint", clear, { once: true });
  window.print();
}
