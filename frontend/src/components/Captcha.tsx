import { useEffect, useRef, useState } from "react";

// Without a site key there is no widget and nothing is sent to Cloudflare.
const SITE_KEY: string | undefined = import.meta.env.VITE_TURNSTILE_SITE_KEY;
const SCRIPT = "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit";

type Turnstile = {
  render(element: HTMLElement, options: Record<string, unknown>): string;
  remove(id: string): void;
};

declare global {
  interface Window {
    turnstile?: Turnstile;
  }
}

let loading: Promise<void> | undefined;

function load(): Promise<void> {
  loading ??= new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = SCRIPT;
    script.onload = () => resolve();
    script.onerror = () => {
      loading = undefined;
      script.remove();
      reject(new Error("captcha unavailable"));
    };
    document.head.append(script);
  });
  return loading;
}

function Widget({ onToken }: { onToken: (token: string | undefined) => void }) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let id: string | undefined;
    let gone = false;
    load().then(
      () => {
        if (gone || !ref.current) return;
        id = window.turnstile?.render(ref.current, {
          sitekey: SITE_KEY,
          callback: onToken,
          "expired-callback": () => onToken(undefined),
          "error-callback": () => onToken(undefined),
        });
      },
      () => onToken(undefined),
    );
    return () => {
      gone = true;
      if (id) window.turnstile?.remove(id);
    };
  }, [onToken]);

  return <div ref={ref} />;
}

export function useCaptcha() {
  const [token, setToken] = useState<string>();
  const [attempt, setAttempt] = useState(0);
  return {
    token,
    blocked: Boolean(SITE_KEY) && !token,
    // A token works once, so every submit needs a new widget.
    reset() {
      setToken(undefined);
      setAttempt((n) => n + 1);
    },
    widget: SITE_KEY ? <Widget key={attempt} onToken={setToken} /> : null,
  };
}
