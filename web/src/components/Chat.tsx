"use client";

import { Fragment, useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import type { View } from "@/lib/api";
import { Doodle } from "./palette";

export interface Line {
  who: "you" | "planner" | "error";
  text: string;
}

interface Props {
  lines: Line[];
  questions: View["questions"];
  choices: View["choices"];
  suggestions: View["suggestions"];
  busy: boolean;
  onSend: (text: string, shown?: string) => void;
  onChoose: (number: number, text: string) => void;
  onRetry: () => void;
}

/** Ideas for a first message, shown until the student has said something. */
const STARTERS = [
  "Keep my Fridays free",
  "No classes before 10am",
  "What do I still need to graduate?",
  "Make it a lighter semester",
];

/** What the typing indicator says as a turn runs longer. */
const WORKING = [
  { after: 0, text: "thinking" },
  { after: 2.5, text: "checking sections" },
  { after: 6, text: "building schedules" },
  { after: 14, text: "still working on it" },
];

export function Chat({ lines, questions, choices, suggestions, busy, onSend, onChoose, onRetry }: Props) {
  const [draft, setDraft] = useState("");
  const [typing, setTyping] = useState(false); // the newest reply is still typing out
  const scroller = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const stick = useRef(true); // follow new text unless the student scrolled up to read

  const scrollDown = () => {
    const el = scroller.current;
    if (el && stick.current) el.scrollTop = el.scrollHeight;
  };
  useLayoutEffect(scrollDown, [lines, busy, typing, suggestions, choices, questions]);

  // after a reply lands, put the cursor back in the box (not on phones: it pops the keyboard)
  useEffect(() => {
    if (!busy && window.matchMedia("(min-width: 1024px)").matches) input.current?.focus();
  }, [busy]);

  // the box grows with what's written, up to about five lines
  useLayoutEffect(() => {
    const el = input.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 168)}px`;
  }, [draft]);

  function submit(text = draft) {
    const message = text.trim();
    if (!message || busy) return;
    setDraft("");
    stick.current = true;
    onSend(message);
  }

  const last = lines.length - 1;
  const fresh = lines.length <= 1 && !busy;
  const extrasReady = !busy && !typing;

  return (
    <div className="ruled flex h-full flex-col">
      <header className="flex items-end gap-2 border-b-2 border-ink/80 bg-paper py-3 pl-14 pr-5">
        <Doodle kind="star" className="mb-1 h-6 w-6 text-pen-red" />
        <h2 className="font-marker text-3xl font-bold leading-none">CourseBuddy</h2>
        <span className="mb-0.5 ml-auto flex items-center gap-1.5 text-sm text-pencil">
          <span className={`h-2 w-2 rounded-full ${busy ? "animate-pulse bg-hl-orange" : "bg-hl-green"}`} />
          {busy ? "working" : "ready"}
        </span>
      </header>

      <div
        ref={scroller}
        onScroll={(e) => {
          const el = e.currentTarget;
          stick.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
        }}
        className="thin-scroll flex-1 space-y-5 overflow-y-auto py-5 pl-14 pr-5"
      >
        {lines.map((line, i) => {
          if (line.who === "you") {
            return (
              <div key={i} className="flex animate-rise justify-end pt-2">
                <p
                  className="tape relative max-w-[88%] whitespace-pre-wrap bg-hl-yellow px-4 pb-3 pt-4 shadow-[2px_3px_0_rgba(39,48,74,0.14)]"
                  style={{ transform: `rotate(${i % 2 ? 1.2 : -1}deg)` }}
                >
                  {line.text}
                </p>
              </div>
            );
          }
          if (line.who === "error") {
            return (
              <div key={i} className="relative animate-rise">
                <Doodle kind="bolt" className="absolute -left-10 top-0.5 h-6 w-6 text-pen-red" />
                <div className="sketch sketch-thin bg-hl-orange/60 px-3 py-2">
                  <p className="text-pen-red">{line.text}</p>
                  {i === last && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={onRetry}
                      className="sketch sketch-thin mt-2 flex items-center gap-1.5 bg-paper px-3 py-0.5 text-sm hover:bg-hl-yellow disabled:opacity-40"
                    >
                      <Doodle kind="spiral" className="h-3.5 w-3.5" strokeWidth={2.2} />
                      Try again
                    </button>
                  )}
                </div>
              </div>
            );
          }
          return (
            <div key={i} className="relative animate-rise">
              <Doodle kind="arrow" className="absolute -left-10 top-0 h-6 w-6 text-pen-blue" />
              {i === last ? <TypeOut text={line.text} onTyping={setTyping} /> : <Reply text={line.text} />}
            </div>
          );
        })}

        {fresh && (
          <div className="animate-rise">
            <p className="mb-2 text-sm text-pencil">Try one of these, or write your own:</p>
            <div className="flex flex-wrap gap-2">
              {STARTERS.map((s, i) => (
                <Chip key={s} alt={i % 2 === 1} icon="arrow" onClick={() => submit(s)}>
                  {s}
                </Chip>
              ))}
            </div>
          </div>
        )}

        {extrasReady && !fresh && suggestions.length > 0 && (
          <div className="flex animate-rise flex-wrap gap-2" aria-label="Suggested follow-ups">
            {suggestions.map((s, i) => (
              <Chip
                key={s.message}
                alt={i % 2 === 1}
                icon={s.message === "/undo" ? "spiral" : "arrow"}
                onClick={() => onSend(s.message, s.message.startsWith("/") ? s.label : s.message)}
              >
                {s.label}
              </Chip>
            ))}
          </div>
        )}

        {busy && <Working />}
      </div>

      {extrasReady && choices.length > 0 && (
        <div className="animate-rise border-t-2 border-dashed border-ink/40 bg-hl-yellow/40 py-3 pl-14 pr-5">
          <p className="font-marker text-xl font-bold leading-none">Pick one:</p>
          <div className="mt-2 space-y-2">
            {choices.map((c) => (
              <button
                key={c.number}
                type="button"
                onClick={() => onChoose(c.number, c.text)}
                className={`sketch sketch-thin flex w-full items-start gap-2 bg-paper px-3 py-1.5 text-left transition-colors hover:bg-hl-green ${
                  c.number % 2 ? "" : "sketch-alt"
                }`}
              >
                <span className="font-marker text-lg font-bold leading-6 text-pen-red">{c.number}.</span>
                <span className="leading-6">{c.text}</span>
              </button>
            ))}
          </div>
        </div>
      )}

      {extrasReady && questions.length > 0 && (
        <div className="animate-rise space-y-3 border-t-2 border-dashed border-ink/40 bg-paper/80 py-3 pl-14 pr-5">
          {questions.map((q) => (
            <div key={q.question}>
              <p>{q.question}</p>
              <div className="mt-2 flex flex-wrap gap-2">
                {q.options.map((o, i) => (
                  <Chip key={o} alt={i % 2 === 1} onClick={() => onSend(o)}>
                    {o}
                  </Chip>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}

      <form
        className="flex items-end gap-3 border-t-2 border-ink/80 bg-paper py-3 pl-14 pr-4"
        onSubmit={(e) => {
          e.preventDefault();
          submit();
        }}
      >
        <textarea
          ref={input}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              submit();
            }
          }}
          rows={1}
          aria-label="Message CourseBuddy"
          placeholder={busy ? "CourseBuddy is working…" : "Message CourseBuddy…"}
          className="thin-scroll min-h-[2.75rem] flex-1 resize-none bg-transparent px-1 py-2 text-base leading-7 placeholder:text-pencil/70 focus:outline-none sm:text-[15px]"
        />
        <button
          type="submit"
          disabled={busy || !draft.trim()}
          aria-label="Send"
          className="sketch flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-hl-blue transition-all hover:bg-hl-yellow active:scale-95 disabled:bg-paper disabled:opacity-50"
        >
          <Doodle kind="arrow" className="h-5 w-5" strokeWidth={2.4} />
        </button>
      </form>
    </div>
  );
}

function Chip({
  children,
  alt,
  icon,
  onClick,
}: {
  children: ReactNode;
  alt: boolean;
  icon?: "arrow" | "spiral";
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`sketch sketch-thin flex items-center gap-1 bg-paper px-2.5 py-0.5 text-left text-sm text-pen-blue transition-colors hover:bg-hl-blue active:scale-[0.98] ${
        alt ? "sketch-alt" : ""
      }`}
    >
      {icon && <Doodle kind={icon} className="h-3.5 w-3.5 shrink-0" strokeWidth={2.2} />}
      {children}
    </button>
  );
}

/** Three bobbing dots and a word for what's happening, like someone typing back. */
function Working() {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const start = Date.now();
    const timer = setInterval(() => setSeconds((Date.now() - start) / 1000), 500);
    return () => clearInterval(timer);
  }, []);
  const label = WORKING.reduce((t, w) => (seconds >= w.after ? w.text : t), WORKING[0]!.text);
  return (
    <div className="relative flex animate-rise items-center gap-3 text-pencil" aria-live="polite" aria-label={label}>
      <Doodle kind="arrow" className="absolute -left-10 top-0 h-6 w-6 text-pen-blue/50" />
      <span className="flex gap-1" aria-hidden>
        {[0, 1, 2].map((d) => (
          <span
            key={d}
            className="h-2 w-2 animate-bob rounded-full bg-pen-blue"
            style={{ animationDelay: `${d * 0.15}s` }}
          />
        ))}
      </span>
      <span key={label} className="animate-rise font-marker text-lg">
        {label}…
      </span>
    </div>
  );
}

/** The newest reply writes itself out quickly (tap to show it all); earlier ones are whole. */
function TypeOut({ text, onTyping }: { text: string; onTyping: (typing: boolean) => void }) {
  const [shown, setShown] = useState(text.length);
  useLayoutEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    setShown(0);
    onTyping(true);
    const step = Math.max(2, Math.ceil(text.length / 90)); // about 1.5 s for any length
    let n = 0;
    const timer = setInterval(() => {
      n = Math.min(text.length, n + step);
      setShown(n);
      if (n >= text.length) {
        clearInterval(timer);
        onTyping(false);
      }
    }, 16);
    return () => {
      clearInterval(timer);
      onTyping(false);
    };
  }, [text, onTyping]);

  const done = shown >= text.length;
  return (
    <div
      onClick={() => {
        setShown(text.length);
        onTyping(false);
      }}
      className={done ? "" : "cursor-pointer"}
    >
      <Reply text={done ? text : text.slice(0, shown)} caret={!done} />
    </div>
  );
}

const BULLET = /^\s*(?:[-•*]|\d+[.)])\s+/;

/** A reply as paragraphs and lists; the words are the server's, untouched. */
function Reply({ text, caret = false }: { text: string; caret?: boolean }) {
  const blocks: { list: boolean; lines: string[] }[] = [];
  for (const raw of text.split("\n")) {
    const list = BULLET.test(raw);
    const prev = blocks[blocks.length - 1];
    if (!raw.trim()) {
      blocks.push({ list: false, lines: [] });
    } else if (prev && prev.list === list && prev.lines.length > 0) {
      prev.lines.push(raw);
    } else {
      blocks.push({ list, lines: [raw] });
    }
  }
  const kept = blocks.filter((b) => b.lines.length > 0);
  return (
    <div className="space-y-2 text-[15px] leading-7 text-pen-blue">
      {kept.map((b, i) => {
        const tail = caret && i === kept.length - 1 ? <Caret /> : null;
        return b.list ? (
          <ul key={i} className="space-y-1">
            {b.lines.map((l, j) => {
              const marker = (l.match(BULLET)?.[0] ?? "").trim();
              return (
                <li key={j} className="flex gap-2">
                  <span className="w-5 shrink-0 text-right font-bold text-pen-red">
                    {/\d/.test(marker) ? marker : "•"}
                  </span>
                  <span className="min-w-0">
                    {l.replace(BULLET, "")}
                    {j === b.lines.length - 1 && tail}
                  </span>
                </li>
              );
            })}
          </ul>
        ) : (
          <p key={i}>
            {b.lines.map((l, j) => (
              <Fragment key={j}>
                {j > 0 && <br />}
                {l}
              </Fragment>
            ))}
            {tail}
          </p>
        );
      })}
    </div>
  );
}

function Caret() {
  return <span className="ml-0.5 inline-block h-4 w-[2px] translate-y-0.5 animate-pulse bg-pen-blue" />;
}
