import { useEffect, useRef } from "react";
import { flushSync } from "react-dom";

export function reducedMotion(): boolean {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

/** Runs a navigation inside a view transition when the browser supports it. */
export function pageTurn(update: () => void): void {
  const doc = document as Document & { startViewTransition?: (cb: () => void) => unknown };
  if (!doc.startViewTransition || reducedMotion()) {
    update();
    return;
  }
  doc.startViewTransition(() => flushSync(update));
}

async function play(
  el: Element,
  frames: Keyframe[],
  options: KeyframeAnimationOptions,
): Promise<void> {
  if (reducedMotion()) return;
  try {
    await el.animate(frames, options).finished;
  } catch {
    /* animation cancelled, for example by unmount */
  }
}

export function stampThud(el: Element, rotate = -7): Promise<void> {
  return play(
    el,
    [
      { transform: `scale(1.9) rotate(${rotate - 8}deg)`, opacity: 0 },
      { transform: `scale(0.93) rotate(${rotate}deg)`, opacity: 1, offset: 0.7 },
      { transform: `scale(1) rotate(${rotate}deg)`, opacity: 0.9 },
    ],
    { duration: 340, easing: "cubic-bezier(.4,0,.5,1)", fill: "backwards" },
  );
}

export function nudge(el: Element): Promise<void> {
  return play(
    el,
    [{ transform: "translateY(0)" }, { transform: "translateY(2px)" }, { transform: "translateY(0)" }],
    { duration: 140, delay: 230 },
  );
}

export function shake(el: Element): Promise<void> {
  return play(
    el,
    [0, -7, 7, -4, 4, 0].map((x) => ({ transform: `translateX(${x}px)` })),
    { duration: 360 },
  );
}

export function slideIn(els: Element[], stagger = 40, delay = 0, from = 8): void {
  els.forEach((el, index) => {
    void play(
      el,
      [
        { transform: `translateY(${from}px)`, opacity: 0 },
        { transform: "translateY(0)", opacity: 1 },
      ],
      {
        duration: 280,
        delay: delay + index * stagger,
        easing: "cubic-bezier(.2,.7,.2,1)",
        fill: "backwards",
      },
    );
  });
}

/** Tears a history row off its stub, then closes the gap. The row is removed afterwards. */
export async function tearAway(row: HTMLElement): Promise<void> {
  if (reducedMotion()) return;
  const inner = row.firstElementChild;
  if (inner instanceof HTMLElement) {
    inner.style.transformOrigin = "left top";
    await play(
      inner,
      [
        { transform: "none", opacity: 1 },
        { transform: "translate(6px, -2px) rotate(-1.5deg)", opacity: 1, offset: 0.2 },
        { transform: "translate(40px, 26px) rotate(7deg)", opacity: 0 },
      ],
      { duration: 420, easing: "cubic-bezier(.5,0,.75,0)", fill: "forwards" },
    );
  }
  await play(
    row,
    [
      { gridTemplateRows: "1fr", marginBottom: "4px" },
      { gridTemplateRows: "0fr", marginBottom: "0px" },
    ],
    { duration: 200, fill: "forwards" },
  );
}

/** Marks every [data-reveal] element inside the returned ref once it scrolls into view. */
export function useReveal<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (!entry.isIntersecting) continue;
          entry.target.classList.add("is-in");
          observer.unobserve(entry.target);
        }
      },
      { threshold: 0.2 },
    );
    ref.current?.querySelectorAll("[data-reveal]").forEach((el) => observer.observe(el));
    return () => observer.disconnect();
  }, []);
  return ref;
}
