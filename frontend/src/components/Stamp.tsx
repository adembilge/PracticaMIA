import { forwardRef, useId } from "react";

type Tone = "timbro" | "ok" | "muted" | "alert";

type RectProps = {
  text: string;
  tone?: Tone;
  small?: boolean;
  rotate?: number;
  className?: string;
};

function classes(tone: Tone, extra?: string) {
  return ["stamp", tone === "timbro" ? "" : `stamp--${tone}`, extra].filter(Boolean).join(" ");
}

export const RectStamp = forwardRef<SVGSVGElement, RectProps>(function RectStamp(
  { text, tone = "timbro", small = false, rotate = -5, className },
  ref,
) {
  const width = Math.max(64, text.length * 9.4 + 22);
  const height = 32;
  const scale = small ? 0.82 : 1;
  return (
    <svg
      ref={ref}
      className={classes(tone, className)}
      width={width * scale}
      height={height * scale}
      viewBox={`0 0 ${width} ${height}`}
      style={{ transform: `rotate(${rotate}deg)` }}
      role="img"
      aria-label={text}
    >
      {/* the ink texture makes small lettering unreadable */}
      <g filter={small ? undefined : "url(#stamp-ink)"}>
        <rect x="1" y="1" width={width - 2} height={height - 2} fill="none" stroke="currentColor" strokeWidth="2" />
        <rect x="4.5" y="4.5" width={width - 9} height={height - 9} fill="none" stroke="currentColor" />
        <text x={width / 2} y="21" textAnchor="middle" fontSize="14">
          {text}
        </text>
      </g>
    </svg>
  );
});

type RoundProps = {
  count: number;
  label: string;
  ring: string;
  className?: string;
};

export const RoundStamp = forwardRef<SVGSVGElement, RoundProps>(function RoundStamp(
  { count, label, ring, className },
  ref,
) {
  const arc = useId();
  return (
    <svg
      ref={ref}
      className={classes("timbro", className)}
      width="108"
      height="108"
      viewBox="0 0 100 100"
      style={{ transform: "rotate(-7deg)" }}
      role="img"
      aria-label={`${count} ${label}`}
    >
      <g filter="url(#stamp-ink)">
        <circle cx="50" cy="50" r="47" fill="none" stroke="currentColor" strokeWidth="2.5" />
        <circle cx="50" cy="50" r="31" fill="none" stroke="currentColor" />
        <path id={arc} d="M50 50m-37 0a37 37 0 1 1 74 0a37 37 0 1 1 -74 0" fill="none" />
        <text fontSize="9.5">
          <textPath href={`#${arc}`} textLength="228" lengthAdjust="spacing">
            {`${ring} • ${label} •`}
          </textPath>
        </text>
        <text x="50" y="61" textAnchor="middle" fontSize="32">
          {count}
        </text>
      </g>
    </svg>
  );
});
