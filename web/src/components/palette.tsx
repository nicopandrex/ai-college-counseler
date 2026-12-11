/** One highlighter color, one mark and one slight tilt per course, shared by the calendar,
 * cards and catalog, so a course looks the same everywhere. */
const STYLES = [
  "bg-hl-yellow",
  "bg-hl-blue",
  "bg-hl-green",
  "bg-hl-orange",
  "bg-hl-mint",
  "bg-hl-slate",
  "bg-hl-tan",
] as const;
const TILTS = [-0.6, 0.4, -0.3, 0.6, -0.5, 0.3, 0.7] as const;

const PATHS = {
  star: "M12 2.8l2.5 5.9 6.3.7-4.8 4.2 1.5 6.3-5.5-3.3-5.6 3.2 1.6-6.2L3.2 9.4l6.3-.6z",
  bolt: "M13.5 2.5L5 13.5h6.2l-1.7 8L19 10h-6.3z",
  spiral:
    "M12 12c0-1 1.5-1.2 2-.4.8 1.2-.4 2.9-2 2.9-2.2 0-3.4-2.4-2.5-4.3 1.2-2.6 4.8-3 6.7-1.1 2.4 2.4 1.5 6.6-1.7 7.9-3.8 1.6-8-1-8.6-5",
  circle: "M12 3.5c4.8-.3 8.7 3.4 8.5 8.4-.2 4.6-4 8.4-8.7 8.1C7 19.8 3.3 16 3.6 11.4 3.9 7 7.4 3.8 12 3.5c1.5 0 2.6.4 3.4.9",
  arrow: "M3 15c4-7 10.5-9.2 17-5.8M15.5 5.2l4.6 4.2-5.4 2.4",
  check: "M4 13.5l4.6 4.8L20 5.5",
  cross: "M5.5 5c4.5 4.2 8.7 9 13.5 14M18.5 5.5C13.8 9.6 9.5 14 5 19",
  squiggle: "M2 12c2-4 4-4 6 0s4 4 6 0 4-4 6 0",
  triangle: "M12 3.6c2.9 5.2 5.6 10.3 8.4 15.6-5.6.3-11.2.2-16.8.2C6.4 14 9.1 8.8 12 3.6z",
  square: "M5 5.2c4.7-.3 9.4-.2 14 .1.2 4.6.1 9.2-.2 13.8-4.6.2-9.2.2-13.8-.1-.2-4.6-.2-9.2 0-13.8z",
  diamond: "M12 3c3 3 6 6 9 9-3 3-6 6-9 9-3-3-6-6-9-9 3-3 6-6 9-9z",
  book: "M4 5.5c2.8-1 5.5-.8 8 1 2.5-1.8 5.2-2 8-1v13c-2.8-1-5.5-.8-8 1-2.5-1.8-5.2-2-8-1zM12 6.5v13",
  upload: "M12 16V4.5M7.2 9.2 12 4.3l4.8 4.9M4 14.5c0 2.6.1 4.6.2 5.3 5.2.3 10.4.3 15.6 0 .1-.7.2-2.7.2-5.3",
} as const;

export type DoodleKind = keyof typeof PATHS;
const COURSE_DOODLES: DoodleKind[] = ["star", "bolt", "triangle", "square", "circle", "diamond", "spiral"];

const wrap = <T,>(list: readonly T[], i: number): T => list[((i % list.length) + list.length) % list.length]!;

export const courseStyle = (index: number): string => wrap(STYLES, index);
export const courseDoodle = (index: number): DoodleKind => wrap(COURSE_DOODLES, index);
export const courseTilt = (index: number): string => `rotate(${wrap(TILTS, index)}deg)`;

/** A pen doodle in the current text color. */
export function Doodle({
  kind,
  className = "h-4 w-4",
  strokeWidth = 1.8,
}: {
  kind: DoodleKind;
  className?: string;
  strokeWidth?: number;
}) {
  return (
    <svg
      viewBox="0 0 24 24"
      className={`inline-block shrink-0 ${className}`}
      fill="none"
      stroke="currentColor"
      strokeWidth={strokeWidth}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden
    >
      <path d={PATHS[kind]} />
    </svg>
  );
}
