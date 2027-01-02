import React, { useCallback, useEffect, useRef, useState } from "react";
import { useNavstraSocket } from "./hooks/useNavstraSocket";
import { playAttackBuzzer, unlockAudio } from "./utils/navalAudio";
import TopCommandBar from "./components/TopCommandBar";
import TacticalControls from "./components/TacticalControls";
import TrustGauge from "./components/TrustGauge";
import MetricGrid from "./components/MetricGrid";
import TacticalRadar from "./components/TacticalRadar";
import TelemetryCharts from "./components/TelemetryCharts";
import EventLog from "./components/EventLog";

export default function App() {
  const {
    status,
    latest,
    prev,
    history,
    events,
    timeToAlertS,
    spoofEventCount,
    isMeasuringTta,
    apiBase,
    toggleSpoof,
    toggleJam,
    toggleNoise,
    toggleEmcon,
    togglePause,
    resetSim,
    switchSource,
    clearEvents,
  } = useNavstraSocket();

  const [audioEnabled, setAudioEnabled] = useState(true);
  const prevAttackAlertRef = useRef(false);

  // Unlock Web Audio API on first user click or key press (autoplay policy)
  useEffect(() => {
    const onFirstInteract = () => {
      unlockAudio();
      window.removeEventListener("pointerdown", onFirstInteract);
      window.removeEventListener("keydown", onFirstInteract);
    };
    window.addEventListener("pointerdown", onFirstInteract);
    window.addEventListener("keydown", onFirstInteract);
    return () => {
      window.removeEventListener("pointerdown", onFirstInteract);
      window.removeEventListener("keydown", onFirstInteract);
    };
  }, []);

  const handleToggleAudio = useCallback(() => {
    unlockAudio();
    setAudioEnabled((prev) => !prev);
  }, []);

  // Keyboard shortcut 'M' to toggle audio mute
  useEffect(() => {
    const onKey = (e) => {
      const t = e.target;
      if (t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.tagName === "SELECT" || t.isContentEditable)) {
        return;
      }
      if (!e.ctrlKey && !e.metaKey && !e.altKey && e.key.toLowerCase() === "m") {
        handleToggleAudio();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [handleToggleAudio]);

  // Attack Buzzer: fires immediately when TrustScore < 40 (or Spoof/Jam active)
  // and pulses rhythmically every 2.4 s while critical attack persists.
  const isUnderAttack = Boolean(
    latest &&
      !latest.Paused &&
      (Number(latest.TrustScore) < 40 || latest.Spoof_Flag || latest.Jam_Flag)
  );

  useEffect(() => {
    if (!audioEnabled || !isUnderAttack) {
      prevAttackAlertRef.current = false;
      return;
    }
    if (!prevAttackAlertRef.current) {
      playAttackBuzzer();
      prevAttackAlertRef.current = true;
    }
    const timer = setInterval(() => {
      playAttackBuzzer();
    }, 2400);
    return () => clearInterval(timer);
  }, [audioEnabled, isUnderAttack]);

  const activeFlags = [];
  if (latest?.Spoof_Flag) activeFlags.push("SPOOF(S)");
  if (latest?.Jam_Flag) activeFlags.push("JAM(J)");
  if (latest?.Noise_Flag) activeFlags.push("NOISE(N)");
  if (latest?.EMCON) activeFlags.push("EMCON(E)");

  return (
    <div className="mx-auto max-w-[1520px] space-y-3 p-3 sm:p-4">
      {/* Top Command Bar & Fixed-Height Alert Banner */}
      <TopCommandBar
        status={status}
        latest={latest}
        sampleCount={history.length}
      />

      {/* Tactical Action Bar + ESP32-S3 Serial Source Switcher */}
      <TacticalControls
        status={status}
        latest={latest}
        historyLen={history.length}
        apiBase={apiBase}
        toggleSpoof={toggleSpoof}
        toggleJam={toggleJam}
        toggleNoise={toggleNoise}
        toggleEmcon={toggleEmcon}
        togglePause={togglePause}
        resetSim={resetSim}
        switchSource={switchSource}
        audioEnabled={audioEnabled}
        onToggleAudio={handleToggleAudio}
      />

      {/* SVG Trust Score Gauge + Fixed 3x2 Telemetry Metric Cards */}
      <div className="grid grid-cols-1 gap-3 lg:grid-cols-[350px_1fr]">
        <TrustGauge
          value={latest ? latest.TrustScore : 0}
          prevValue={prev ? prev.TrustScore : null}
        />
        <MetricGrid
          latest={latest}
          prev={prev}
          timeToAlertS={timeToAlertS}
          spoofEventCount={spoofEventCount}
          isMeasuringTta={isMeasuringTta}
        />
      </div>

      {/* 60 FPS HiDPI Live Dual-Path Tactical Radar */}
      <TacticalRadar history={history} latest={latest} audioEnabled={audioEnabled} />

      {/* Side-by-Side 60 s HiDPI Technical Charts */}
      <TelemetryCharts history={history} latest={latest} />

      {/* Full-Width Live Timestamped Event Log */}
      <EventLog events={events} onClear={clearEvents} />

      {/* Compact Footer Status Bar */}
      <footer className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-naval-border bg-naval-panel/70 px-4 py-2 font-mono text-[11px] text-naval-muted">
        <span>
          LINK: {latest?.Source || "SIM"} • WS: {status} • TIME_MS:{" "}
          {latest?.Time_ms ?? 0}
        </span>
        <span>
          FLAGS: {activeFlags.length ? activeFlags.join(" | ") : "NONE"} •
          BLACK-BOX: {latest?.Blackbox_Count ?? history.length} rows
        </span>
      </footer>
    </div>
  );
}
