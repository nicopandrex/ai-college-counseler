"use client";

import { useEffect, useState } from "react";
import { Doodle } from "./palette";

/** What the server is doing while a session opens. It's one request, so the steps move on a
 * timer matched to how long each part usually takes; the last one waits for the real answer. */
const STEPS = {
  pdf: [
    { at: 0, text: "Opening your PDF" },
    { at: 3, text: "Reading your requirements" },
    { at: 10, text: "Matching the courses you've taken" },
    { at: 22, text: "Checking this term's classes" },
    { at: 32, text: "Getting your planner ready" },
  ],
  sample: [
    { at: 0, text: "Opening the sample student's audit" },
    { at: 0.5, text: "Checking this term's classes" },
    { at: 1.2, text: "Getting the planner ready" },
  ],
} as const;

const TIPS = [
  "Tip: talk to it like a person. “No classes before 10, and keep Fridays free.”",
  "Tip: ask “what do I still need to graduate?” any time.",
  "Tip: tap a course in the catalog to add it to your plan.",
  "Tip: say “make it lighter” or “I want 15 credits”.",
  "Tip: you can avoid (or ask for) a specific professor.",
];

export function Loading({ kind, name }: { kind: "pdf" | "sample"; name?: string }) {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const start = Date.now();
    const timer = setInterval(() => setSeconds((Date.now() - start) / 1000), 200);
    return () => clearInterval(timer);
  }, []);

  const steps = STEPS[kind];
  const current = steps.reduce((n, step, i) => (seconds >= step.at ? i : n), 0);
  // eases toward 95% over the expected time, never claiming to be done before the answer
  const expected = kind === "pdf" ? 40 : 2;
  const percent = Math.round(95 * (1 - Math.exp((-2.2 * seconds) / expected)));
  const tip = TIPS[Math.floor(seconds / 6) % TIPS.length];

  return (
    <div className="animate-rise" role="status" aria-live="polite">
      <div className="flex items-center gap-3">
        <Doodle kind="spiral" className="h-9 w-9 shrink-0 animate-spin text-pen-blue [animation-duration:2s]" />
        <div className="min-w-0">
          <p className="font-marker text-3xl font-bold leading-none">
            {kind === "pdf" ? "Reading your audit" : "Opening the sample student"}
          </p>
          {name && <p className="truncate text-sm text-pencil">{name}</p>}
        </div>
      </div>

      <div className="mt-5 h-5 overflow-hidden rounded-full border-2 border-ink/70 bg-paper p-[2px]">
        <div
          className="hatch h-full animate-shimmer rounded-full bg-hl-blue transition-[width] duration-500 ease-out"
          style={{ width: `${Math.max(percent, 4)}%` }}
        />
      </div>

      <ol className="mt-5 space-y-1.5">
        {steps.map((step, i) => (
          <li
            key={step.text}
            className={`flex items-center gap-3 transition-opacity duration-300 ${i > current ? "opacity-35" : ""}`}
          >
            <span className="sketch sketch-thin relative h-5 w-5 shrink-0 bg-paper" aria-hidden>
              {i < current && (
                <Doodle kind="check" className="absolute -left-0.5 -top-2 h-7 w-7 text-pen-blue" strokeWidth={3} />
              )}
              {i === current && <span className="absolute inset-1 animate-pulse rounded-full bg-hl-yellow" />}
            </span>
            <span className={i === current ? "font-bold" : ""}>
              {step.text}
              {i === current && "…"}
            </span>
          </li>
        ))}
      </ol>

      <div className="mt-6 flex items-baseline justify-between gap-4 text-sm text-pencil">
        <p key={tip} className="animate-rise">
          {tip}
        </p>
        <span className="shrink-0 tabular-nums">{Math.floor(seconds)}s</span>
      </div>
      {kind === "pdf" && seconds > 60 && (
        <p className="mt-2 text-sm text-pencil">Still working: long audits can take up to two minutes.</p>
      )}
    </div>
  );
}
