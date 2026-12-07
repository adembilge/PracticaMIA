import type { CSSProperties } from "react";

export function MarcaDaBollo({ size = 40 }: { size?: number }) {
  return (
    <span className="marca-wrap" aria-hidden="true">
      <span className="marca" style={{ "--size": `${size}px` } as CSSProperties}>
        <b>PM</b>
        {size >= 56 ? <small>PRACTICA MIA</small> : null}
      </span>
    </span>
  );
}
