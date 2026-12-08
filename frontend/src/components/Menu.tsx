import { useEffect, useRef, useState, type ReactNode } from "react";

type MenuProps = {
  label: string;
  buttonClass: string;
  button: ReactNode;
  disabled?: boolean;
  align?: "left" | "right";
  children: (close: () => void) => ReactNode;
};

/** A button with a small box above it, closed by Escape or by a click elsewhere. */
export function Menu({ label, buttonClass, button, disabled, align = "left", children }: MenuProps) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);

  function close() {
    setOpen(false);
    trigger.current?.focus();
  }

  useEffect(() => {
    if (!open) return;
    function onPointerDown(event: PointerEvent) {
      if (!root.current?.contains(event.target as Node)) setOpen(false);
    }
    document.addEventListener("pointerdown", onPointerDown);
    return () => document.removeEventListener("pointerdown", onPointerDown);
  }, [open]);

  return (
    <div
      ref={root}
      className="menu"
      onKeyDown={(event) => {
        if (open && event.key === "Escape") {
          event.stopPropagation();
          close();
        }
      }}
      onBlur={(event) => {
        // tabbing away closes it; a click is handled above
        if (event.relatedTarget && !event.currentTarget.contains(event.relatedTarget)) {
          setOpen(false);
        }
      }}
    >
      <button
        ref={trigger}
        type="button"
        className={buttonClass}
        aria-label={label}
        title={label}
        aria-expanded={open && !disabled}
        disabled={disabled}
        onClick={() => setOpen(!open)}
      >
        {button}
      </button>
      {open && !disabled ? (
        <div className={`menu-box menu-box--${align}`}>{children(close)}</div>
      ) : null}
    </div>
  );
}
