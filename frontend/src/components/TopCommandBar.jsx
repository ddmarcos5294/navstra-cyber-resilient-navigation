import React from "react";

function formatMissionClock(timeMs = 0) {
  const s = Math.max(0, Number(timeMs) || 0) / 1000;
  const mins = Math.floor(s / 60);
  const secs = s % 60;
  return `T+${String(mins).padStart(2, "0")}:${secs.toFixed(1).padStart(4, "0")}`;
}

function getModeStyles(mode) {
  if (mode === "GPS") {
    return {
      pill: "border-emerald-500 bg-emerald-500/15 text-emerald-300 shadow-glowGreen",
      dot: "bg-emerald-400 shadow-[0_0_8px_#10b981]",
    };
  }
  if (mode === "HYBRID") {
    return {
      pill: "border-amber-500 bg-amber-500/15 text-amber-300 shadow-glowAmber",
      dot: "bg-amber-400 shadow-[0_0_8px_#f59e0b]",
    };
  }
  return {
    pill: "border-red-500 bg-red-500/20 text-red-300 shadow-glowRed",
    dot: "bg-red-400 shadow-[0_0_10px_#ef4444]",
  };
}

export default function TopCommandBar({ status, latest, sampleCount = 0 }) {
  const mode = latest?.Mode || "GPS";
  const trust = latest ? Number(latest.TrustScore) : null;
  const emconOn = Boolean(latest?.EMCON);
  const paused = Boolean(latest?.Paused);
  const sourceLabel = latest?.Source || "SIM";
  const alertText = latest?.Alert || "NONE";
  const modeStyle = getModeStyles(mode);

  let bannerClass =
    "border-naval-border bg-naval-panelAlt/70 text-naval-muted";
  let bannerMain = "AWAITING WEBSOCKET TELEMETRY STREAM…";
  let bannerDetail = "Connecting to ws://localhost:8000/ws/telemetry";

  if (trust !== null) {
    if (trust < 40) {
      bannerClass =
        "animate-alertPulse border-[1.5px] border-red-500 bg-gradient-to-r from-red-950/95 via-red-900/90 to-red-950/95 text-red-50";
      bannerMain = "!! SPOOF / JAM DETECTED !!";
      bannerDetail =
        alertText !== "NONE"
          ? alertText
          : "CRITICAL TRUST SCORE — DEAD RECKONING ENGAGED";
    } else if (trust < 75) {
      bannerClass =
        "border-amber-500/60 bg-amber-500/10 text-amber-200";
      bannerMain = "▲ CAUTION: GNSS INTEGRITY DEGRADED";
      bannerDetail =
        alertText !== "NONE"
          ? alertText
          : "HYBRID SENSOR FUSION ACTIVE";
    } else {
      bannerClass =
        "border-emerald-500/35 bg-emerald-500/10 text-emerald-300";
      bannerMain = "✔ ALL SYSTEMS NOMINAL — GNSS INTEGRITY VERIFIED";
      bannerDetail = "No active spoofing or jamming anomalies detected";
    }
  }

  return (
    <div className="space-y-2.5">
      {/* Main Command Bar */}
      <header className="flex min-h-[60px] flex-wrap items-center justify-between gap-3 rounded-xl border border-naval-border border-l-4 border-l-naval-cyan bg-gradient-to-r from-[#091528] to-[#0e213d] px-4 py-2.5 shadow-panel">
        <div className="flex min-w-0 items-center gap-3">
          <img
            src="/navstra-logo.png?v=2"
            alt="NAVSTRA Logo"
            className="h-10 w-10 shrink-0 rounded-full object-cover shadow-glowCyan"
          />
          <div className="min-w-0">
            <h1 className="whitespace-nowrap text-lg font-extrabold tracking-[0.08em] text-slate-100 sm:text-xl">
              NAVSTRA NAVAL COMMAND CONSOLE
            </h1>
            <p className="truncate font-mono text-[11px] uppercase tracking-[0.14em] text-naval-muted">
              Cyber-Resilient Hybrid Navigation System • v3.0 • {sourceLabel}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 font-mono text-xs">
          {/* WebSocket Link Chip */}
          <span
            className={`whitespace-nowrap rounded-md border px-2.5 py-1 ${
              status === "OPEN"
                ? "border-emerald-500/45 bg-emerald-500/10 text-emerald-300"
                : "border-amber-500/45 bg-amber-500/10 text-amber-300"
            }`}
          >
            {status === "OPEN" ? "WS ● ONLINE" : `WS ○ ${status}`}
          </span>

          {/* EMCON RF Transmitter Status Chip */}
          <span
            className={`whitespace-nowrap rounded-md border px-2.5 py-1 ${
              emconOn
                ? "border-amber-400 bg-amber-500/20 font-extrabold text-amber-300 shadow-glowAmber"
                : "border-naval-border bg-naval-panelAlt/90 text-naval-muted"
            }`}
          >
            {emconOn ? "🔇 EMCON: SILENT (RF OFF)" : "📡 RF TX: STANDBY"}
          </span>

          {/* Live / Paused Chip */}
          <span
            className={`whitespace-nowrap rounded-md border px-2.5 py-1 ${
              paused
                ? "border-amber-500/45 bg-amber-500/10 text-amber-300"
                : "border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
            }`}
          >
            {paused ? "❚❚ PAUSED" : "● LIVE • 0.5s"}
          </span>

          {/* Mission Clock */}
          <span className="tabular whitespace-nowrap rounded-md border border-naval-border bg-naval-panelAlt px-2.5 py-1 text-sky-300">
            {formatMissionClock(latest?.Time_ms || 0)}
          </span>

          {/* Sample Counter */}
          <span className="tabular whitespace-nowrap rounded-md border border-naval-border bg-naval-panelAlt px-2.5 py-1 text-slate-300">
            SAMPLE #{String(latest?.Blackbox_Count ?? sampleCount).padStart(3, "0")}
          </span>

          {/* Fixed-width Mode Badge (zero horizontal shift) */}
          <span
            className={`inline-flex min-w-[140px] items-center justify-center gap-2 whitespace-nowrap rounded-full border-[1.5px] px-4 py-1 text-xs font-extrabold tracking-[0.10em] ${modeStyle.pill}`}
          >
            <span className={`h-2.5 w-2.5 rounded-full ${modeStyle.dot}`} />
            {mode}
          </span>
        </div>
      </header>

      {/* Fixed-Height Alert Banner (zero vertical layout shift) */}
      <div
        className={`flex h-11 items-center justify-between gap-4 overflow-hidden rounded-lg border px-4 font-mono ${bannerClass}`}
      >
        <span className="whitespace-nowrap text-sm font-extrabold tracking-[0.08em]">
          {bannerMain}
        </span>
        <span className="truncate text-xs opacity-90">{bannerDetail}</span>
      </div>
    </div>
  );
}
