import React, { useCallback, useEffect, useState } from "react";

const BAUD_OPTIONS = [115200, 9600, 57600, 230400, 921600];

export default function TacticalControls({
  status,
  latest,
  historyLen = 0,
  apiBase,
  toggleSpoof,
  toggleJam,
  toggleNoise,
  toggleEmcon,
  togglePause,
  resetSim,
  switchSource,
  audioEnabled = true,
  onToggleAudio,
}) {
  const isBackendSerial = String(latest?.Source || "SIM").startsWith("SERIAL");
  const isSerialConnected = isBackendSerial && Boolean(latest?.Connected);

  const [uiSource, setUiSource] = useState(isBackendSerial ? "SERIAL" : "SIM");
  const [ports, setPorts] = useState([]);
  const [pyserialOk, setPyserialOk] = useState(true);
  const [selectedPort, setSelectedPort] = useState("");
  const [baudrate, setBaudrate] = useState(115200);
  const [portsLoading, setPortsLoading] = useState(false);
  const [portsError, setPortsError] = useState("");
  const [csvBusy, setCsvBusy] = useState(false);
  const [csvNote, setCsvNote] = useState("");
  const csvTimerRef = React.useRef(null);

  useEffect(() => {
    return () => {
      if (csvTimerRef.current) clearTimeout(csvTimerRef.current);
    };
  }, []);

  useEffect(() => {
    if (isBackendSerial) {
      setUiSource("SERIAL");
      if (latest?.Port) setSelectedPort(latest.Port);
      if (latest?.Baudrate) setBaudrate(Number(latest.Baudrate));
    }
  }, [isBackendSerial, latest?.Port, latest?.Baudrate]);

  const fetchPorts = useCallback(async () => {
    setPortsLoading(true);
    setPortsError("");
    try {
      const res = await fetch(`${apiBase}/api/ports`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      setPyserialOk(data.pyserial_available !== false);
      const list = Array.isArray(data.ports) ? data.ports : [];
      setPorts(list);
      if (list.length > 0 && !selectedPort) {
        setSelectedPort(list[0].device);
      } else if (data.active_port) {
        setSelectedPort(data.active_port);
      }
    } catch (err) {
      setPortsError(`Could not load /api/ports (${err.message})`);
    } finally {
      setPortsLoading(false);
    }
  }, [apiBase, selectedPort]);

  useEffect(() => {
    if (uiSource === "SERIAL") {
      fetchPorts();
    }
  }, [uiSource, fetchPorts]);

  const handleSelectSim = () => {
    setUiSource("SIM");
    if (isBackendSerial) {
      switchSource("SIM");
    }
  };

  const handleSelectSerial = () => {
    setUiSource("SERIAL");
    fetchPorts();
  };

  const handleConnect = () => {
    if (!selectedPort) return;
    switchSource("SERIAL", selectedPort, Number(baudrate));
  };

  const handleDisconnect = () => {
    switchSource("SIM");
  };

  const handleExportCsv = async () => {
    setCsvBusy(true);
    setCsvNote("");
    try {
      const res = await fetch(`${apiBase}/api/export-csv`);
      if (!res.ok) {
        const msg = res.status === 404 ? "No telemetry yet" : `Export HTTP ${res.status}`;
        setCsvNote(msg);
        return;
      }
      const blob = await res.blob();
      const disp = res.headers.get("Content-Disposition") || "";
      const match = disp.match(/filename="?([^"]+)"?/i);
      const filename = match ? match[1] : `navstra_blackbox_${Date.now()}.csv`;
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      setCsvNote("Downloaded!");
      if (csvTimerRef.current) clearTimeout(csvTimerRef.current);
      csvTimerRef.current = setTimeout(() => setCsvNote(""), 2500);
    } catch {
      setCsvNote("Backend offline");
    } finally {
      setCsvBusy(false);
    }
  };

  const wsOpen = status === "OPEN";
  const spoofOn = Boolean(latest?.Spoof_Flag);
  const jamOn = Boolean(latest?.Jam_Flag);
  const noiseOn = Boolean(latest?.Noise_Flag);
  const emconOn = Boolean(latest?.EMCON);
  const paused = Boolean(latest?.Paused);
  const bbCount = Number(latest?.Blackbox_Count ?? historyLen);

  return (
    <div className="space-y-2.5">
      {/* Row A: Tactical Action Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-naval-border bg-naval-bg px-3 py-2 shadow-panel">
        <div className="flex flex-wrap items-center gap-2 font-mono text-xs font-bold">
          <button
            type="button"
            disabled={!wsOpen}
            onClick={toggleSpoof}
            className={`rounded-lg border px-3 py-1.5 transition disabled:opacity-45 ${
              spoofOn
                ? "border-red-500 bg-red-500/25 text-red-100 shadow-glowRed"
                : "border-naval-border bg-naval-panelAlt text-slate-200 hover:border-naval-cyan"
            }`}
          >
            <kbd className="mr-1 rounded bg-white/10 px-1 text-[10px]">S</kbd>
            Spoof
          </button>

          <button
            type="button"
            disabled={!wsOpen}
            onClick={toggleJam}
            className={`rounded-lg border px-3 py-1.5 transition disabled:opacity-45 ${
              jamOn
                ? "border-red-400 bg-red-500/25 text-red-100 shadow-glowRed"
                : "border-naval-border bg-naval-panelAlt text-slate-200 hover:border-naval-cyan"
            }`}
          >
            <kbd className="mr-1 rounded bg-white/10 px-1 text-[10px]">J</kbd>
            Jam
          </button>

          <button
            type="button"
            disabled={!wsOpen}
            onClick={toggleNoise}
            className={`rounded-lg border px-3 py-1.5 transition disabled:opacity-45 ${
              noiseOn
                ? "border-amber-500 bg-amber-500/20 text-amber-200 shadow-glowAmber"
                : "border-naval-border bg-naval-panelAlt text-slate-200 hover:border-naval-cyan"
            }`}
          >
            <kbd className="mr-1 rounded bg-white/10 px-1 text-[10px]">N</kbd>
            Noise
          </button>

          <button
            type="button"
            disabled={!wsOpen}
            onClick={toggleEmcon}
            className={`rounded-lg border px-3 py-1.5 transition disabled:opacity-45 ${
              emconOn
                ? "border-amber-400 bg-amber-600/25 text-amber-100 shadow-glowAmber"
                : "border-naval-border bg-naval-panelAlt text-slate-200 hover:border-naval-cyan"
            }`}
          >
            <kbd className="mr-1 rounded bg-white/10 px-1 text-[10px]">E</kbd>
            EMCON
          </button>

          <button
            type="button"
            disabled={!wsOpen}
            onClick={togglePause}
            className={`rounded-lg border px-3 py-1.5 transition disabled:opacity-45 ${
              paused
                ? "border-sky-400 bg-sky-500/20 text-sky-100"
                : "border-naval-border bg-naval-panelAlt text-slate-200 hover:border-naval-cyan"
            }`}
          >
            <kbd className="mr-1 rounded bg-white/10 px-1 text-[10px]">Space</kbd>
            {paused ? "Resume" : "Pause"}
          </button>

          <button
            type="button"
            disabled={!wsOpen}
            onClick={(e) => {
              e.currentTarget.blur();
              resetSim();
            }}
            className="rounded-lg border border-naval-border bg-naval-panelAlt px-3 py-1.5 text-slate-200 transition hover:border-naval-cyan disabled:opacity-45"
          >
            ↺ Reset
          </button>

          <button
            type="button"
            onClick={onToggleAudio}
            title="Toggle sonar radar ping & attack buzzer (Shortcut: M)"
            className={`rounded-lg border px-3 py-1.5 transition ${
              audioEnabled
                ? "border-sky-500/70 bg-sky-500/15 text-sky-200 shadow-glowCyan"
                : "border-naval-border bg-naval-panelAlt text-naval-muted hover:border-naval-cyan hover:text-slate-200"
            }`}
          >
            <kbd className="mr-1 rounded bg-white/10 px-1 text-[10px]">M</kbd>
            {audioEnabled ? "🔊 Audio ON" : "🔇 Muted"}
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-2 font-mono text-xs">
          {csvNote ? (
            <span className="text-[11px] text-emerald-300">{csvNote}</span>
          ) : (
            <span className="hidden text-[11px] text-naval-muted md:inline">
              BUF: {historyLen}/120 • BB: {bbCount}
            </span>
          )}
          <button
            type="button"
            disabled={csvBusy || bbCount === 0}
            onClick={handleExportCsv}
            className="rounded-lg border border-emerald-500 bg-emerald-500/15 px-3 py-1.5 font-bold text-emerald-300 transition hover:bg-emerald-500/25 disabled:opacity-45"
          >
            {csvBusy ? "Exporting…" : "⬇ Download Black-Box (.csv)"}
          </button>
        </div>
      </div>

      {/* Row B: Telemetry Source Switcher Panel (SIM vs Live ESP32-S3 Serial) */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-naval-border bg-naval-panel px-3.5 py-2.5 font-mono text-xs shadow-panel">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-[11px] font-bold uppercase tracking-[0.11em] text-naval-muted">
            Source:
          </span>
          <div className="inline-flex overflow-hidden rounded-lg border border-naval-border bg-naval-deep p-0.5">
            <button
              type="button"
              onClick={handleSelectSim}
              className={`rounded-md px-3 py-1 text-[11px] font-bold transition ${
                uiSource === "SIM"
                  ? "bg-sky-500/20 text-sky-200 ring-1 ring-inset ring-sky-400/60"
                  : "text-naval-muted hover:text-slate-200"
              }`}
            >
              Simulation Mode
            </button>
            <button
              type="button"
              onClick={handleSelectSerial}
              className={`rounded-md px-3 py-1 text-[11px] font-bold transition ${
                uiSource === "SERIAL"
                  ? "bg-emerald-500/20 text-emerald-200 ring-1 ring-inset ring-emerald-400/60"
                  : "text-naval-muted hover:text-slate-200"
              }`}
            >
              Live ESP32-S3 Serial Mode
            </button>
          </div>
        </div>

        {uiSource === "SIM" ? (
          <div className="flex items-center gap-3 text-[11px] text-naval-muted">
            <span className="text-emerald-400">● simulator.py active (2 Hz / 500 ms)</span>
            <span className="hidden sm:inline">Keys: S / J / N / E / Space</span>
          </div>
        ) : (
          <div className="flex flex-wrap items-center gap-2">
            {!pyserialOk ? (
              <span className="rounded border border-red-500/50 bg-red-500/15 px-2 py-1 text-[11px] text-red-300">
                pyserial not installed on backend
              </span>
            ) : null}

            <select
              value={selectedPort}
              onChange={(e) => setSelectedPort(e.target.value)}
              disabled={isSerialConnected}
              className="rounded-md border border-naval-border bg-naval-deep px-2.5 py-1 text-[11px] text-slate-200 outline-none focus:border-naval-cyan disabled:opacity-50"
            >
              {ports.length === 0 ? (
                <option value="">No COM port detected</option>
              ) : (
                ports.map((p) => (
                  <option key={p.device} value={p.device}>
                    {p.description || p.device}
                  </option>
                ))
              )}
            </select>

            <button
              type="button"
              onClick={fetchPorts}
              disabled={portsLoading || isSerialConnected}
              title="Refresh COM ports from /api/ports"
              className="rounded-md border border-naval-border bg-naval-panelAlt px-2 py-1 text-[11px] text-slate-200 hover:border-naval-cyan disabled:opacity-45"
            >
              {portsLoading ? "…" : "↻"}
            </button>

            <select
              value={baudrate}
              onChange={(e) => setBaudrate(Number(e.target.value))}
              disabled={isSerialConnected}
              className="rounded-md border border-naval-border bg-naval-deep px-2 py-1 text-[11px] text-slate-200 outline-none focus:border-naval-cyan disabled:opacity-50"
            >
              {BAUD_OPTIONS.map((b) => (
                <option key={b} value={b}>
                  {b} baud
                </option>
              ))}
            </select>

            {isSerialConnected ? (
              <button
                type="button"
                onClick={handleDisconnect}
                className="rounded-md border border-red-500 bg-red-500/20 px-3 py-1 text-[11px] font-bold text-red-200 hover:bg-red-500/30"
              >
                Disconnect ({latest?.Port})
              </button>
            ) : (
              <button
                type="button"
                onClick={handleConnect}
                disabled={!wsOpen || !selectedPort || !pyserialOk}
                className="rounded-md border border-emerald-500 bg-emerald-500/20 px-3 py-1 text-[11px] font-bold text-emerald-200 hover:bg-emerald-500/30 disabled:opacity-45"
              >
                Connect
              </button>
            )}

            <span
              className={`rounded-md border px-2 py-1 text-[10px] font-bold ${
                isSerialConnected
                  ? "border-emerald-500/50 bg-emerald-500/10 text-emerald-300"
                  : "border-naval-border bg-naval-deep text-naval-muted"
              }`}
            >
              {isSerialConnected
                ? `RX ${latest?.RX_Count ?? 0} | TX ${latest?.TX_Count ?? 0}`
                : "DISCONNECTED"}
            </span>

            {portsError ? (
              <span className="text-[11px] text-amber-300">{portsError}</span>
            ) : null}
          </div>
        )}
      </div>
    </div>
  );
}
