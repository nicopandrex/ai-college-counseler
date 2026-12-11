"use client";

import { useEffect, useRef, useState } from "react";
import { Audit } from "@/components/Audit";
import { Canvas } from "@/components/Canvas";
import { Catalog } from "@/components/Catalog";
import { Chat, type Line } from "@/components/Chat";
import { Loading } from "@/components/Loading";
import { Doodle, type DoodleKind } from "@/components/palette";
import { dropRule, sendMessage, startSample, startSession, type Turn, type View } from "@/lib/api";
import { termName } from "@/lib/format";

/** Wire coil between two planner pages. */
const COIL =
  "url(\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 28 30'><circle cx='6' cy='15' r='3.2' fill='%23C9BC9F'/><circle cx='22' cy='15' r='3.2' fill='%23C9BC9F'/><path d='M6 15 C 6 6.5, 22 6.5, 22 15' fill='none' stroke='%236E6A75' stroke-width='2.4' stroke-linecap='round'/></svg>\")";

function Spiral() {
  return (
    <div
      aria-hidden
      className="w-7 shrink-0 bg-desk"
      style={{
        backgroundImage: COIL,
        backgroundSize: "28px 30px",
        backgroundRepeat: "repeat-y",
      }}
    />
  );
}

/** Phones show one page at a time (tabs at the bottom); from `lg` up, the plan (or the audit)
 * and the chat sit side by side. */
type Pane = "plan" | "audit" | "chat";
type Work = () => Promise<Turn & { id?: string }>;

function useDesktop(): boolean {
  const [desktop, setDesktop] = useState(true);
  useEffect(() => {
    const query = window.matchMedia("(min-width: 1024px)");
    const update = () => setDesktop(query.matches);
    update();
    query.addEventListener("change", update);
    return () => query.removeEventListener("change", update);
  }, []);
  return desktop;
}

export default function Home() {
  const [session, setSession] = useState<string | null>(null);
  const [view, setView] = useState<View | null>(null);
  const [lines, setLines] = useState<Line[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [picked, setPicked] = useState(0);
  const [catalogOpen, setCatalogOpen] = useState(false);
  const [pane, setPane] = useState<Pane>("chat");
  const [unread, setUnread] = useState<Pane | null>(null); // a phone tab with news not yet seen
  const [opening, setOpening] = useState<{
    kind: "pdf" | "sample";
    name?: string;
  } | null>(null);
  const lastWork = useRef<Work | null>(null); // for "Try again" after a failed turn
  const desktop = useDesktop();

  async function run(work: Work, said?: string) {
    setBusy(true);
    setError(null);
    lastWork.current = work;
    setLines((l) => [...l.filter((x) => x.who !== "error"), ...(said ? [{ who: "you" as const, text: said }] : [])]);
    try {
      const turn = await work();
      if (turn.id) setSession(turn.id);
      // stay on the plan being edited; back to the first one only when the plans changed
      const plansChanged = JSON.stringify(turn.view.schedules) !== JSON.stringify(view?.schedules);
      if (plansChanged) setPicked(0);
      setView(turn.view);
      setLines((l) => [...l, { who: "planner", text: turn.reply }]);
      // on a phone, flag the other tab when something new landed there
      if (pane === "plan") setUnread("chat");
      else if (plansChanged && turn.view.schedules.length > 0) setUnread("plan");
    } catch (e) {
      const message = e instanceof Error ? e.message : String(e);
      if (session) {
        setLines((l) => [...l, { who: "error", text: friendly(message) }]);
        if (pane !== "chat") setUnread("chat");
      } else {
        setError(friendly(message));
      }
    } finally {
      setBusy(false);
      setOpening(null);
    }
  }

  function startOver() {
    if (!window.confirm("Start over with a different audit? This plan and chat will be cleared.")) return;
    setSession(null);
    setView(null);
    setLines([]);
    setPicked(0);
    setPane("chat");
    setCatalogOpen(false);
    setError(null);
  }

  if (!session || !view) {
    return (
      <Upload
        busy={busy}
        error={error}
        opening={opening}
        onFile={(file) => {
          setOpening({ kind: "pdf", name: file.name });
          void run(() => startSession(file));
        }}
        onSample={() => {
          setOpening({ kind: "sample" });
          void run(startSample);
        }}
      />
    );
  }

  const index = Math.min(picked, Math.max(view.schedules.length - 1, 0));
  // the plan on screen goes along, so "add X" edits that plan instead of starting over
  const send = (text: string, shown = text) => void run(() => sendMessage(session, text, index), shown);
  const scheduled = new Set(view.schedules[index]?.sections.map((s) => s.course) ?? []);
  const facts = view.facts;

  const left: "plan" | "audit" = pane === "audit" ? "audit" : "plan"; // the big page beside the chat
  const show = (p: Pane) => {
    setCatalogOpen(false);
    setPane(p);
    if (unread === p) setUnread(null);
  };
  const catalog = (
    <aside
      id="catalog"
      aria-hidden={!catalogOpen}
      className={`ruled z-30 border-ink transition-[transform,visibility] duration-300 ease-out ${
        desktop
          ? "absolute inset-y-0 left-0 w-[430px] max-w-full border-r-2"
          : "fixed inset-x-0 top-0 bottom-[calc(4rem+env(safe-area-inset-bottom))] border-b-2"
      } ${catalogOpen ? "visible translate-x-0 shadow-[8px_0_0_rgba(39,48,74,0.10)]" : "invisible -translate-x-full"}`}
      style={{
        backgroundImage: "linear-gradient(transparent calc(1.75rem - 1px), #CFDDEB calc(1.75rem - 1px))",
      }}
    >
      <Catalog
        session={session}
        open={catalogOpen}
        busy={busy}
        scheduled={scheduled}
        onClose={() => setCatalogOpen(false)}
        onAdd={(c) => send(`Add ${c.code} to my schedule`)}
      />
    </aside>
  );

  return (
    <div className="flex h-[100dvh] flex-col bg-desk">
      <header className="flex shrink-0 flex-wrap items-center gap-x-4 gap-y-1 px-3 pb-2 pt-2 sm:gap-x-6 sm:px-6 sm:pt-3">
        <div className="flex min-w-0 items-center gap-2">
          <Doodle kind="star" className="h-6 w-6 text-pen-red sm:h-7 sm:w-7" strokeWidth={2} />
          <h1 className="font-marker text-2xl font-bold leading-none sm:text-4xl">
            Course<span className="scribble-underline">Buddy</span>
          </h1>
          <span className="font-marker text-base font-bold text-pencil sm:text-xl">{termName(view.term)}</span>
        </div>
        {facts.credits_earned !== null && (
          <span
            className="sketch sketch-thin bg-hl-green px-2 py-0.5 text-sm sm:px-3 sm:text-base"
            style={{ transform: "rotate(-1.5deg)" }}
          >
            <span className="font-marker text-base font-bold sm:text-xl">{facts.credits_earned} credits</span>
            {facts.credits_in_progress ? (
              <span className="text-pencil"> + {facts.credits_in_progress} in progress</span>
            ) : null}
            {facts.credits_required ? <span className="text-pencil"> of {facts.credits_required}</span> : null}
          </span>
        )}
        {facts.standing && (
          <span
            className="hidden h-14 w-14 items-center justify-center rounded-full border-2 border-dashed border-ink bg-hl-blue font-marker text-lg font-bold capitalize leading-none sm:flex"
            style={{ transform: "rotate(8deg)" }}
          >
            {facts.standing}
          </span>
        )}
        <div className="ml-auto flex items-center gap-2">
          <div className="hidden gap-1 lg:flex" role="tablist" aria-label="Show">
            {(["plan", "audit"] as const).map((p) => (
              <button
                key={p}
                type="button"
                role="tab"
                aria-selected={left === p}
                onClick={() => show(p)}
                className={`sketch sketch-thin px-3 py-1 font-marker text-lg font-bold leading-none transition-colors ${
                  left === p ? "bg-hl-yellow" : "bg-paper hover:bg-hl-yellow/50"
                }`}
              >
                {p === "plan" ? "My plan" : "My audit"}
              </button>
            ))}
          </div>
          <button
            type="button"
            onClick={startOver}
            disabled={busy}
            className="px-2 text-sm text-pencil underline decoration-dotted underline-offset-4 hover:text-pen-red disabled:opacity-40"
          >
            start over
          </button>
        </div>
      </header>

      <div className="flex min-h-0 flex-1 px-2 pb-2 lg:px-0 lg:pb-3 lg:pr-3">
        <button
          type="button"
          onClick={() => setCatalogOpen((o) => !o)}
          aria-expanded={catalogOpen}
          aria-controls="catalog"
          className={`mt-8 hidden h-44 w-10 shrink-0 flex-col items-center justify-center gap-2 rounded-r-2xl border-2 border-l-0 border-ink transition-colors lg:flex ${
            catalogOpen ? "bg-hl-yellow" : "bg-hl-blue hover:bg-hl-yellow"
          }`}
        >
          <Doodle kind={catalogOpen ? "check" : "book"} className="h-5 w-5" />
          <span className="rotate-180 font-marker text-xl font-bold [writing-mode:vertical-rl]">Catalog</span>
        </button>

        <div
          className={`${pane !== "chat" ? "block" : "hidden"} sketch relative min-w-0 flex-1 overflow-hidden bg-paper shadow-[4px_5px_0_rgba(39,48,74,0.15)] lg:ml-1 lg:block`}
        >
          {desktop && catalog}
          {desktop && catalogOpen && (
            <div className="absolute inset-0 z-10 bg-desk/40" onClick={() => setCatalogOpen(false)} aria-hidden />
          )}
          {busy && left === "plan" && (
            <div className="pointer-events-none absolute right-4 top-3 z-20 flex animate-rise items-center gap-2 rounded-full border-2 border-ink/70 bg-hl-yellow px-3 py-1 text-sm shadow-[2px_3px_0_rgba(39,48,74,0.14)]">
              <Doodle kind="spiral" className="h-4 w-4 animate-spin" />
              CourseBuddy is working…
            </div>
          )}
          <main
            className={`thin-scroll h-full overflow-y-auto transition-opacity ${busy && left === "plan" ? "opacity-70" : ""}`}
          >
            {left === "audit" ? (
              <Audit session={session} facts={facts} />
            ) : (
              <Canvas
                view={view}
                index={index}
                busy={busy}
                onPick={setPicked}
                onSend={send}
                onDrop={(rule) => void run(() => dropRule(session, rule))}
              />
            )}
          </main>
        </div>

        <div className="hidden lg:block">
          <Spiral />
        </div>

        <aside
          className={`${pane === "chat" ? "block" : "hidden"} sketch sketch-alt min-w-0 flex-1 overflow-hidden bg-paper shadow-[4px_5px_0_rgba(39,48,74,0.15)] lg:block lg:w-[400px] lg:flex-none lg:shrink-0`}
        >
          <Chat
            lines={lines}
            questions={busy ? [] : view.questions}
            choices={busy ? [] : view.choices}
            suggestions={view.suggestions}
            busy={busy}
            onSend={send}
            onChoose={(n, text) => send(String(n), text)}
            onRetry={() => lastWork.current && void run(lastWork.current)}
          />
        </aside>
      </div>

      {!desktop && catalog}
      <nav className="grid shrink-0 grid-cols-4 gap-1.5 border-t-2 border-ink bg-paper px-2 pb-[calc(0.5rem+env(safe-area-inset-bottom))] pt-2 lg:hidden">
        <Tab
          icon="star"
          label="Plan"
          active={pane === "plan" && !catalogOpen}
          dot={unread === "plan"}
          onClick={() => show("plan")}
        />
        <Tab icon="check" label="Audit" active={pane === "audit" && !catalogOpen} onClick={() => show("audit")} />
        <Tab icon="book" label="Catalog" active={catalogOpen} onClick={() => setCatalogOpen((o) => !o)} />
        <Tab
          icon="arrow"
          label="Chat"
          active={pane === "chat" && !catalogOpen}
          dot={unread === "chat"}
          onClick={() => show("chat")}
        />
      </nav>
    </div>
  );
}

/** A bottom tab on phones: a little index card, highlighted when it's the page on screen. */
function Tab({
  icon,
  label,
  active,
  dot = false,
  onClick,
}: {
  icon: DoodleKind;
  label: string;
  active: boolean;
  dot?: boolean;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      className={`sketch sketch-thin relative flex h-11 items-center justify-center gap-1.5 ${
        active ? "bg-hl-yellow" : "bg-paper"
      }`}
    >
      <Doodle kind={icon} className="h-4 w-4" strokeWidth={2.2} />
      <span className="font-marker text-base font-bold leading-none sm:text-lg">{label}</span>
      {dot && <span className="absolute right-2 top-1.5 h-2.5 w-2.5 rounded-full bg-pen-red" aria-label="new" />}
    </button>
  );
}

/** Server errors, said the way a student would want to hear them. */
function friendly(message: string): string {
  if (/failed to fetch|networkerror|load failed/i.test(message)) {
    return "I couldn't reach the server. Check your connection and try again.";
  }
  if (/\((5\d\d)\)/.test(message)) return "Something went wrong on my end. Try again in a moment.";
  return message;
}

function Upload({
  busy,
  error,
  opening,
  onFile,
  onSample,
}: {
  busy: boolean;
  error: string | null;
  opening: { kind: "pdf" | "sample"; name?: string } | null;
  onFile: (f: File) => void;
  onSample: () => void;
}) {
  const [over, setOver] = useState(false);
  return (
    <main className="flex min-h-[100dvh] items-center justify-center bg-desk px-3 py-6 sm:px-4 sm:py-10">
      <div className="relative w-full max-w-2xl">
        {/* sticky note stuck to the page */}
        <div
          className="tape absolute -right-6 -top-6 z-10 hidden w-48 bg-hl-yellow px-4 pb-4 pt-5 shadow-[3px_4px_0_rgba(39,48,74,0.15)] sm:block"
          style={{ transform: "rotate(5deg)" }}
        >
          <p className="font-marker text-2xl font-bold leading-tight">heads up</p>
          <p className="text-sm leading-snug">Check your plan with your advisor before you register.</p>
        </div>

        <div className="sketch ruled pb-10 pl-14 pr-5 pt-8 shadow-[5px_6px_0_rgba(39,48,74,0.15)] sm:px-12 sm:pl-20">
          <p className="font-marker text-2xl font-bold">
            CourseBuddy <span className="font-sans text-base font-normal text-pencil">· for UVM students</span>
          </p>
          <h1 className="mt-1 font-marker text-5xl font-bold leading-[0.95] sm:text-7xl">
            Plan my
            <br />
            <span className="scribble-underline">semester!</span>
            <Doodle kind="star" className="ml-3 inline h-10 w-10 -translate-y-6 text-pen-red" strokeWidth={2} />
          </h1>

          <ul className="mt-8 space-y-1 text-lg">
            {[
              "Upload my DegreeWorks audit",
              "Say what I want, in my own words",
              "Pick a schedule that counts toward my degree",
            ].map((text) => (
              <li key={text} className="flex min-h-7 items-center gap-3">
                <span className="sketch sketch-thin h-5 w-5 shrink-0 bg-paper" aria-hidden />
                {text}
              </li>
            ))}
          </ul>

          {opening ? (
            <div className="mt-10">
              <Loading kind={opening.kind} name={opening.name} />
            </div>
          ) : (
            <>
              <div className="relative mt-10">
                <Doodle
                  kind="arrow"
                  className="absolute -left-12 -top-8 hidden h-10 w-10 rotate-[30deg] text-pen-blue sm:block"
                  strokeWidth={2}
                />
                <label
                  onDragOver={(e) => {
                    e.preventDefault();
                    setOver(true);
                  }}
                  onDragLeave={() => setOver(false)}
                  onDrop={(e) => {
                    e.preventDefault();
                    setOver(false);
                    const file = e.dataTransfer.files[0];
                    if (file && !busy) onFile(file);
                  }}
                  className={`sketch sketch-dashed tape relative flex cursor-pointer flex-col items-center px-6 py-7 text-center transition-colors ${
                    over ? "bg-hl-yellow" : "bg-paper hover:bg-hl-yellow"
                  } ${busy ? "pointer-events-none" : ""}`}
                >
                  <input
                    type="file"
                    accept="application/pdf"
                    className="sr-only"
                    disabled={busy}
                    onChange={(e) => {
                      const file = e.target.files?.[0];
                      if (file) onFile(file);
                    }}
                  />
                  <Doodle kind="upload" className="h-9 w-9 text-pen-blue" />
                  <span className="mt-1 font-marker text-3xl font-bold leading-none">drop your audit PDF here</span>
                  <span className="mt-1 text-pencil">or click to choose it · takes about a minute to read</span>
                </label>
              </div>
              {error && (
                <p className="mt-3 text-pen-red" role="alert">
                  ! {error}
                </p>
              )}
              <button
                type="button"
                onClick={onSample}
                disabled={busy}
                className="sketch sketch-thin mt-5 flex w-full items-center justify-center gap-2 bg-hl-blue px-4 py-2.5 transition-colors hover:bg-hl-yellow disabled:opacity-50"
              >
                <Doodle kind="star" className="h-5 w-5" />
                <span className="font-marker text-xl font-bold leading-none">no audit handy? try a sample student</span>
                <Doodle kind="arrow" className="h-5 w-5" />
              </button>
              <p className="mt-1 text-center text-sm text-pencil">
                A made-up sophomore CS major, with real UVM Spring 2027 classes.
              </p>
            </>
          )}
          <p className="mt-6 text-sm text-pencil">
            CourseBuddy reads your audit to plan with it and doesn&apos;t save it.
          </p>
        </div>
      </div>
    </main>
  );
}
