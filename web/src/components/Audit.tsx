"use client";

import { useEffect, useState } from "react";
import { getRecord, type AuditRecord, type View } from "@/lib/api";
import { Doodle } from "./palette";

type Status = AuditRecord["blocks"][number]["status"];
type Tab = "requirements" | "courses";

const STATUS_LABEL: Record<Status, string> = {
  done: "done",
  in_progress: "in progress",
  open: "still needed",
};
const STATUS_STYLE: Record<Status, string> = {
  done: "bg-hl-green",
  in_progress: "bg-hl-blue",
  open: "bg-hl-orange",
};

/** The student's audit as read: programs, credits, every requirement, and courses by term.
 * Everything comes from the server's reading of the audit; nothing is worked out here. */
export function Audit({ session, facts }: { session: string; facts: View["facts"] }) {
  const [record, setRecord] = useState<AuditRecord | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("requirements");

  useEffect(() => {
    let live = true;
    getRecord(session)
      .then((r) => live && setRecord(r))
      .catch((e: unknown) => live && setError(e instanceof Error ? e.message : String(e)));
    return () => {
      live = false;
    };
  }, [session]);

  if (error) return <p className="px-8 py-6 text-pen-red">! {error}</p>;
  if (!record) return <Skeleton />;

  const rows = record.blocks.flatMap((b) => b.requirements.filter((r) => !r.group));
  const done = rows.filter((r) => r.status !== "open").length;
  const courseCount = record.terms.reduce((n, t) => n + t.courses.length, 0);

  return (
    <div className="animate-rise space-y-6 px-3 py-4 sm:px-8 sm:py-6">
      <Summary record={record} facts={facts} done={done} total={rows.length} />

      <div className="flex gap-2" role="tablist">
        <TabButton active={tab === "requirements"} onClick={() => setTab("requirements")}>
          Requirements <span className="text-pencil">· {rows.length - done} left</span>
        </TabButton>
        <TabButton active={tab === "courses"} onClick={() => setTab("courses")}>
          Courses <span className="text-pencil">· {courseCount}</span>
        </TabButton>
      </div>

      {tab === "requirements" ? <Requirements record={record} /> : <Courses record={record} />}

      <p className="text-sm text-pencil">
        Read from your DegreeWorks audit. If something looks wrong, your audit or your advisor has the final word.
      </p>
    </div>
  );
}

function Summary({
  record,
  facts,
  done,
  total,
}: {
  record: AuditRecord;
  facts: View["facts"];
  done: number;
  total: number;
}) {
  const required = facts.credits_required;
  const earned = facts.credits_earned ?? 0;
  const progress = facts.credits_in_progress ?? 0;
  const pct = (n: number) => (required ? `${Math.min(100, (n / required) * 100)}%` : "0%");

  return (
    <section className="sketch sketch-alt bg-paper px-5 py-4 shadow-[3px_4px_0_rgba(39,48,74,0.12)]">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <h2 className="font-marker text-3xl font-bold leading-none">
          <span className="scribble-underline">My audit</span>
        </h2>
        {record.catalog_year && <span className="text-pencil">catalog {record.catalog_year}</span>}
      </div>

      <div className="mt-3 flex flex-wrap gap-2">
        {record.programs.map((p) => (
          <span key={`${p.type}${p.name}`} className="sketch sketch-thin bg-hl-yellow/70 px-2.5 py-0.5 text-sm">
            <span className="capitalize text-pencil">{p.type}</span> · {p.name}
          </span>
        ))}
      </div>

      <dl className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Stat label="credits earned" value={facts.credits_earned ?? "—"} />
        <Stat label="in progress" value={facts.credits_in_progress ?? 0} />
        <Stat label="GPA" value={record.gpa?.toFixed(2) ?? "—"} />
        <Stat label="requirements done" value={`${done}/${total}`} />
      </dl>

      {required ? (
        <div className="mt-4">
          <div className="h-5 overflow-hidden rounded-full border-2 border-ink/70 bg-paper p-[2px]">
            <div className="flex h-full overflow-hidden rounded-full">
              <div className="h-full bg-hl-green" style={{ width: pct(earned) }} />
              <div className="hatch h-full bg-hl-blue" style={{ width: pct(progress) }} />
            </div>
          </div>
          <div className="mt-1 flex flex-wrap justify-between gap-x-4 text-sm text-pencil">
            <span>
              <Dot className="bg-hl-green" /> earned <Dot className="hatch ml-2 bg-hl-blue" /> in progress
            </span>
            <span>
              {facts.credits_remaining !== null
                ? `${facts.credits_remaining} more to reach ${required}`
                : `${required} needed`}
            </span>
          </div>
        </div>
      ) : null}
    </section>
  );
}

function Stat({ label, value }: { label: string; value: string | number }) {
  return (
    <div>
      <dt className="text-sm text-pencil">{label}</dt>
      <dd className="font-marker text-2xl font-bold leading-tight">{value}</dd>
    </div>
  );
}

function Dot({ className }: { className: string }) {
  return <span className={`inline-block h-2.5 w-2.5 rounded-full border border-ink/40 align-middle ${className}`} />;
}

function TabButton({ active, onClick, children }: { active: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      type="button"
      role="tab"
      aria-selected={active}
      onClick={onClick}
      className={`sketch sketch-thin px-3 py-1 font-marker text-lg font-bold leading-none transition-colors ${
        active ? "bg-hl-yellow" : "bg-paper hover:bg-hl-yellow/50"
      }`}
    >
      {children}
    </button>
  );
}

function StatusMark({ status }: { status: Status }) {
  return (
    <span
      className="sketch sketch-thin relative mt-0.5 inline-block h-5 w-5 shrink-0 bg-paper"
      aria-label={STATUS_LABEL[status]}
    >
      {status === "done" && (
        <Doodle kind="check" className="absolute -left-0.5 -top-2 h-7 w-7 text-pen-blue" strokeWidth={3} />
      )}
      {status === "in_progress" && <span className="hatch absolute inset-[3px] rounded-full bg-hl-blue" />}
    </span>
  );
}

function Requirements({ record }: { record: AuditRecord }) {
  const [onlyOpen, setOnlyOpen] = useState(false);
  return (
    <div className="space-y-4">
      <label className="flex w-fit cursor-pointer items-center gap-2 text-sm">
        <input
          type="checkbox"
          checked={onlyOpen}
          onChange={(e) => setOnlyOpen(e.target.checked)}
          className="h-4 w-4 accent-pen-blue"
        />
        Only show what I still need
      </label>
      {record.blocks.map((block) => {
        const rows = onlyOpen ? block.requirements.filter((r) => r.status === "open") : block.requirements;
        if (rows.length === 0) return null;
        return <Block key={block.title} block={block} rows={rows} />;
      })}
    </div>
  );
}

function Block({
  block,
  rows,
}: {
  block: AuditRecord["blocks"][number];
  rows: AuditRecord["blocks"][number]["requirements"];
}) {
  const [open, setOpen] = useState(block.status !== "done");
  const leaves = block.requirements.filter((r) => !r.group);
  const done = leaves.filter((r) => r.status !== "open").length;
  return (
    <section className="sketch bg-paper shadow-[3px_4px_0_rgba(39,48,74,0.10)]">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        className="flex w-full flex-wrap items-center gap-x-3 gap-y-1 px-4 py-3 text-left"
      >
        <span className={`inline-block transition-transform ${open ? "rotate-90" : ""}`} aria-hidden>
          ▸
        </span>
        <h3 className="font-marker text-xl font-bold leading-tight">{block.title}</h3>
        <span className={`sketch sketch-thin px-2 text-sm ${STATUS_STYLE[block.status]}`}>
          {STATUS_LABEL[block.status]}
        </span>
        <span className="ml-auto text-sm text-pencil">
          {done} of {leaves.length} done
        </span>
      </button>
      {open && (
        <ul className="animate-rise space-y-1 border-t-2 border-dashed border-ink/20 px-4 pb-3 pt-2">
          {rows.map((r, i) => (
            <li
              key={`${r.title}${i}`}
              className="flex items-start gap-2.5 py-1"
              style={{ paddingLeft: `${r.depth * 1.25}rem` }}
            >
              <StatusMark status={r.status} />
              <div className="min-w-0 flex-1">
                <p className={`leading-snug ${r.group ? "font-bold" : ""}`}>{r.title}</p>
                {r.still_needed && <p className="text-sm text-pen-red">Still needed: {r.still_needed}</p>}
                {r.courses.length > 0 && (
                  <div className="mt-1 flex flex-wrap gap-1">
                    {r.courses.map((c) => (
                      <span key={c} className="rounded bg-desk px-1.5 text-xs text-ink/80">
                        {c}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function Courses({ record }: { record: AuditRecord }) {
  const terms = [...record.terms].reverse(); // newest first
  return (
    <div className="space-y-4">
      {terms.map((t) => {
        const credits = t.courses.reduce((n, c) => n + (c.credits ?? 0), 0);
        const current = t.courses.some((c) => c.status !== "complete");
        return (
          <section key={t.term} className="sketch bg-paper px-4 py-3 shadow-[3px_4px_0_rgba(39,48,74,0.10)]">
            <div className="flex flex-wrap items-baseline gap-x-3">
              <h3 className="font-marker text-xl font-bold">{t.term}</h3>
              <span className="text-sm text-pencil">
                {t.courses.length} course{t.courses.length === 1 ? "" : "s"} · {credits} cr
              </span>
              {current && <span className="sketch sketch-thin bg-hl-blue px-2 text-sm">in progress</span>}
            </div>
            <ul className="mt-2 divide-y divide-dashed divide-ink/15">
              {t.courses.map((c) => (
                <li key={c.code} className="flex items-center gap-3 py-1.5">
                  <span className="w-24 shrink-0 font-bold">{c.code}</span>
                  <span className="min-w-0 flex-1 truncate text-ink/85">{c.title ?? ""}</span>
                  <span className="shrink-0 text-sm text-pencil">{c.credits ?? "?"} cr</span>
                  <span
                    className={`w-12 shrink-0 text-center font-marker text-lg font-bold leading-none ${
                      c.status === "complete" ? "text-pen-blue" : "text-pencil"
                    }`}
                    title={c.status === "complete" ? "grade" : "in progress"}
                  >
                    {c.status === "complete" ? (c.grade ?? "✓") : "IP"}
                  </span>
                </li>
              ))}
            </ul>
          </section>
        );
      })}
      {record.not_counted.length > 0 && (
        <section className="px-1 text-sm text-pencil">
          <p className="font-bold">Not counted toward your degree</p>
          {record.not_counted.map((c) => (
            <p key={c.code}>
              {c.code}
              {c.reason ? ` · ${c.reason}` : ""}
            </p>
          ))}
        </section>
      )}
    </div>
  );
}

function Skeleton() {
  return (
    <div className="space-y-4 px-3 py-4 sm:px-8 sm:py-6" aria-label="Loading your audit">
      {[28, 12, 40, 40].map((h, i) => (
        <div key={i} className="animate-pulse rounded-2xl bg-desk/80" style={{ height: `${h * 4}px` }} />
      ))}
    </div>
  );
}
