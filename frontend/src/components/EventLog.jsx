import React, { useMemo, useState } from "react";

const TAG_STYLE = {
  CRIT: "bg-red-500/20 text-red-300 ring-1 ring-inset ring-red-500/30",
  WARN: "bg-amber-500/20 text-amber-300 ring-1 ring-inset ring-amber-500/30",
  OK: "bg-emerald-500/20 text-emerald-300 ring-1 ring-inset ring-emerald-500/30",
  EMCON: "bg-amber-600/30 text-amber-200 ring-1 ring-inset ring-amber-400/40",
  SYS: "bg-sky-500/20 text-sky-300 ring-1 ring-inset ring-sky-500/30",
};

const FILTERS = ["ALL", "CRIT", "MODE", "EMCON"];

export default function EventLog({ events = [], onClear }) {
  const [filter, setFilter] = useState("ALL");

  const filtered = useMemo(() => {
    if (filter === "ALL") return events;
    if (filter === "CRIT") return events.filter((e) => e.level === "CRIT");
    if (filter === "MODE") return events.filter((e) => e.tag === "MODE");
    if (filter === "EMCON") return events.filter((e) => e.tag === "EMCON");
    return events;
  }, [events, filter]);

  return (
    <div className="overflow-hidden rounded-xl border border-naval-border border-t-[3px] border-t-naval-cyan bg-naval-panel shadow-panel">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-naval-border bg-naval-bg px-4 py-2 font-mono text-xs">
        <span className="font-extrabold uppercase tracking-[0.11em] text-slate-200">
          📜 Live Tactical Event Log
          <span className="ml-2 font-normal text-naval-muted">
            ({filtered.length}/{events.length})
          </span>
        </span>

        <div className="flex flex-wrap items-center gap-1.5">
          {FILTERS.map((f) => (
            <button
              key={f}
              type="button"
              onClick={() => setFilter(f)}
              className={`rounded px-2 py-0.5 text-[10px] font-bold transition ${
                filter === f
                  ? "bg-sky-500/25 text-sky-200 ring-1 ring-inset ring-sky-400/60"
                  : "border border-naval-border text-naval-muted hover:text-slate-200"
              }`}
            >
              {f}
            </button>
          ))}
          <button
            type="button"
            onClick={onClear}
            className="ml-2 rounded border border-naval-border bg-naval-panelAlt px-2.5 py-0.5 text-[11px] font-bold text-slate-300 transition hover:border-naval-cyan hover:text-white"
          >
            Clear Log
          </button>
        </div>
      </div>

      <div className="h-48 overflow-y-auto bg-naval-deep px-4 py-2 font-mono text-xs">
        {filtered.length === 0 ? (
          <div className="py-4 text-naval-muted">
            {events.length === 0
              ? "Waiting for telemetry events..."
              : `No ${filter} events recorded yet.`}
          </div>
        ) : (
          filtered.map((ev) => (
            <div
              key={ev.id}
              className="grid grid-cols-[148px_68px_1fr] items-baseline gap-2.5 border-b border-naval-border/40 py-1.5 last:border-b-0"
            >
              <span className="tabular whitespace-nowrap text-naval-muted">
                [{ev.wall_ts} | {ev.mission_ts}]
              </span>
              <span
                className={`rounded px-1.5 py-0.5 text-center text-[10px] font-extrabold tracking-wider ${
                  TAG_STYLE[ev.level] || TAG_STYLE.SYS
                }`}
              >
                {ev.tag}
              </span>
              <span className="break-words text-slate-200">{ev.msg}</span>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
