import { useCallback, useEffect, useRef, useState } from "react";

const DEFAULT_WS_URL =
  import.meta.env.VITE_WS_URL || "ws://localhost:8000/ws/telemetry";
const DEFAULT_API_BASE =
  import.meta.env.VITE_API_BASE || "http://localhost:8000";

const MAX_HISTORY = 120; // 60 seconds @ 2 Hz (500 ms)
const MAX_EVENTS = 80;

function formatMissionTs(timeMs = 0) {
  const s = Math.max(0, Number(timeMs) || 0) / 1000;
  const m = Math.floor(s / 60);
  const rem = s % 60;
  return `T+${String(m).padStart(2, "0")}:${rem.toFixed(1).padStart(4, "0")}`;
}

function nowWallTs() {
  return new Date().toTimeString().slice(0, 8);
}

/**
 * Custom hook managing the NAVSTRA v3.0 WebSocket stream, rolling 60 s buffer,
 * live Event Log, global keyboard shortcuts, and edge-triggered alert metrics.
 */
export function useNavstraSocket(wsUrl = DEFAULT_WS_URL) {
  const [status, setStatus] = useState("CONNECTING"); // CONNECTING | OPEN | RECONNECTING | CLOSED
  const [latest, setLatest] = useState(null);
  const [prev, setPrev] = useState(null);
  const [history, setHistory] = useState([]);
  const [events, setEvents] = useState([]);
  const [lastAck, setLastAck] = useState(null);

  // Edge-triggered detection benchmarks (TrustScore < 40)
  const [timeToAlertS, setTimeToAlertS] = useState(null);
  const [spoofEventCount, setSpoofEventCount] = useState(0);
  const [isMeasuringTta, setIsMeasuringTta] = useState(false);

  const wsRef = useRef(null);
  const reconnectTimerRef = useRef(null);
  const reconnectDelayRef = useRef(1000);
  const unmountedRef = useRef(false);

  // Refs for accurate edge-trigger logic without stale closures or StrictMode side-effects
  const latestRef = useRef(null);
  const historyRef = useRef([]);
  const prevBelow40Ref = useRef(false);
  const prevAttackFlagRef = useRef(false);
  const prevModeRef = useRef(null);
  const attackStartMsRef = useRef(null);
  const lastSampleKeyRef = useRef(null);
  const eventSeqRef = useRef(0);

  const pushEvent = useCallback((level, tag, msg, timeMs) => {
    const tMs =
      timeMs !== null && timeMs !== undefined
        ? timeMs
        : latestRef.current
        ? latestRef.current.Time_ms
        : 0;
    eventSeqRef.current += 1;
    const entry = {
      id: `ev-${Date.now()}-${eventSeqRef.current}`,
      wall_ts: nowWallTs(),
      mission_ts: formatMissionTs(tMs),
      level,
      tag,
      msg,
    };
    setEvents((cur) => [entry, ...cur].slice(0, MAX_EVENTS));
  }, []);

  const clearEvents = useCallback(() => {
    setEvents([]);
    pushEvent("SYS", "LOG", "Event log cleared by operator");
  }, [pushEvent]);

  const resetLocalBenchmarks = useCallback(() => {
    historyRef.current = [];
    setHistory([]);
    setPrev(null);
    setTimeToAlertS(null);
    setSpoofEventCount(0);
    setIsMeasuringTta(false);
    prevBelow40Ref.current = false;
    prevAttackFlagRef.current = false;
    attackStartMsRef.current = null;
    lastSampleKeyRef.current = null;
  }, []);

  const sendCommand = useCallback(
    (payload) => {
      const ws = wsRef.current;
      if (!ws || ws.readyState !== WebSocket.OPEN) {
        pushEvent("WARN", "WS", `Command '${payload.cmd}' skipped — WebSocket offline`);
        return false;
      }

      // Pre-arm Time-to-Alert clock locally when user triggers S / J
      const cmd = String(payload.cmd || "").toLowerCase();
      if (cmd === "reset") {
        resetLocalBenchmarks();
        setEvents([]);
      }

      ws.send(JSON.stringify(payload));
      return true;
    },
    [pushEvent, resetLocalBenchmarks]
  );

  // Incoming telemetry processor
  const handleTelemetryPacket = useCallback(
    (pkt) => {
      const tMs = Number(pkt.Time_ms) || 0;
      const trust = Number(pkt.TrustScore);
      const mode = String(pkt.Mode || "GPS");
      const attackActive = Boolean(pkt.Spoof_Flag) || Boolean(pkt.Jam_Flag);
      const isBelow40 = trust < 40;

      // Strip heavy embedded History before storing single packet
      const { History: incomingHistory, ...cleanPkt } = pkt;

      // Update prev & latest refs/state
      if (latestRef.current) setPrev(latestRef.current);
      latestRef.current = cleanPkt;
      setLatest(cleanPkt);

      // Pure ref-backed 120-sample (60 s) rolling buffer (immune to StrictMode double-invoke)
      if (Array.isArray(incomingHistory) && incomingHistory.length > 0) {
        const seeded = incomingHistory.slice(-MAX_HISTORY);
        historyRef.current = seeded;
        const lastSeed = seeded[seeded.length - 1];
        lastSampleKeyRef.current = `${lastSeed.Source || "SIM"}:${Number(lastSeed.Time_ms) || 0}`;
        setHistory(seeded);
      } else {
        const sampleKey = `${cleanPkt.Source || "SIM"}:${tMs}`;
        const cur = historyRef.current;
        let next;
        if (lastSampleKeyRef.current === sampleKey && cur.length > 0) {
          next = cur.slice();
          next[next.length - 1] = cleanPkt;
        } else {
          // If backend restarted or Time_ms jumped backward sharply, start a fresh trail
          const prevMs = cur.length > 0 ? Number(cur[cur.length - 1].Time_ms) || 0 : -1;
          if (tMs < prevMs) {
            next = [cleanPkt];
          } else {
            next = [...cur, cleanPkt];
            if (next.length > MAX_HISTORY) next = next.slice(next.length - MAX_HISTORY);
          }
          lastSampleKeyRef.current = sampleKey;
        }
        historyRef.current = next;
        setHistory(next);
      }

      // Log mode switches
      if (prevModeRef.current && prevModeRef.current !== mode) {
        const lvl = mode === "GPS" ? "OK" : mode === "HYBRID" ? "WARN" : "CRIT";
        pushEvent(
          lvl,
          "MODE",
          `${prevModeRef.current} → ${mode} (Trust ${trust.toFixed(1)})`,
          tMs
        );
      }
      prevModeRef.current = mode;

      // Edge trigger 1: Attack start (Spoof_Flag or Jam_Flag rising 0 -> 1)
      if (attackActive && !prevAttackFlagRef.current && !isBelow40) {
        attackStartMsRef.current = tMs;
        setIsMeasuringTta(true);
      } else if (!attackActive && prevAttackFlagRef.current && !isBelow40) {
        attackStartMsRef.current = null;
        setIsMeasuringTta(false);
      }
      prevAttackFlagRef.current = attackActive;

      // Edge trigger 2: TrustScore crosses BELOW 40 (rising edge into critical alert)
      if (isBelow40 && !prevBelow40Ref.current) {
        setSpoofEventCount((c) => c + 1);
        const alertLabel =
          pkt.Alert && pkt.Alert !== "NONE"
            ? pkt.Alert
            : `TrustScore plunged below 40 (${trust.toFixed(1)})`;
        pushEvent("CRIT", "ALERT", `!! SPOOF/JAM !! ${alertLabel}`, tMs);

        if (attackStartMsRef.current !== null && attackStartMsRef.current !== undefined) {
          const tta = Math.max(0, (tMs - attackStartMsRef.current) / 1000);
          const rounded = Number(tta.toFixed(2));
          setTimeToAlertS(rounded);
          setIsMeasuringTta(false);
          attackStartMsRef.current = null;
          pushEvent("CRIT", "TTA", `Time-to-Alert: ${rounded.toFixed(2)} s`, tMs);
        } else if (pkt.Time_to_Alert_s !== null && pkt.Time_to_Alert_s !== undefined) {
          setTimeToAlertS(Number(pkt.Time_to_Alert_s));
          setIsMeasuringTta(false);
        }
      } else if (!isBelow40 && prevBelow40Ref.current) {
        pushEvent("OK", "CLEAR", `TrustScore recovered above 40 (${trust.toFixed(1)})`, tMs);
      }
      prevBelow40Ref.current = isBelow40;
    },
    [pushEvent]
  );

  // Auto-reconnect WebSocket lifecycle
  useEffect(() => {
    unmountedRef.current = false;

    const connect = () => {
      if (unmountedRef.current) return;
      setStatus((s) => (s === "CLOSED" || s === "RECONNECTING" ? "RECONNECTING" : "CONNECTING"));

      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        if (unmountedRef.current) {
          ws.close();
          return;
        }
        reconnectDelayRef.current = 1000;
        setStatus("OPEN");
        pushEvent("OK", "LINK", `Connected to ${wsUrl}`);
      };

      ws.onmessage = (evt) => {
        if (unmountedRef.current) return;
        let data;
        try {
          data = JSON.parse(evt.data);
        } catch {
          return;
        }
        if (!data || typeof data !== "object") return;

        if (data.type === "ack") {
          setLastAck(data);
          if (data.message) {
            pushEvent(data.ok ? "SYS" : "WARN", "CMD", data.message);
          }
          return;
        }

        handleTelemetryPacket(data);
      };

      ws.onerror = () => {
        // onclose handles reconnect cleanly
      };

      ws.onclose = () => {
        if (unmountedRef.current) return;
        setStatus("RECONNECTING");
        const delay = reconnectDelayRef.current;
        reconnectDelayRef.current = Math.min(5000, Math.round(delay * 1.5));
        pushEvent("WARN", "LINK", `Disconnected — reconnecting in ${(delay / 1000).toFixed(1)} s`);
        reconnectTimerRef.current = setTimeout(connect, delay);
      };
    };

    connect();

    return () => {
      unmountedRef.current = true;
      if (reconnectTimerRef.current) clearTimeout(reconnectTimerRef.current);
      if (wsRef.current) {
        try {
          wsRef.current.close();
        } catch {
          // ignore
        }
      }
      setStatus("CLOSED");
    };
  }, [wsUrl, handleTelemetryPacket, pushEvent]);

  // Global keyboard shortcuts: S, J, N, E, Space
  useEffect(() => {
    const onKeyDown = (e) => {
      const target = e.target;
      if (
        target &&
        (target.tagName === "INPUT" ||
          target.tagName === "TEXTAREA" ||
          target.tagName === "SELECT" ||
          target.isContentEditable)
      ) {
        return;
      }
      if (e.ctrlKey || e.metaKey || e.altKey) return;

      const key = e.key.toLowerCase();
      if (key === "s") {
        sendCommand({ cmd: "toggle_spoof" });
      } else if (key === "j") {
        sendCommand({ cmd: "toggle_jam" });
      } else if (key === "n") {
        sendCommand({ cmd: "toggle_noise" });
      } else if (key === "e") {
        sendCommand({ cmd: "toggle_emcon" });
      } else if (e.code === "Space") {
        e.preventDefault();
        sendCommand({ cmd: "pause" });
      }
    };

    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [sendCommand]);

  // Convenience command helpers
  const toggleSpoof = useCallback(() => sendCommand({ cmd: "toggle_spoof" }), [sendCommand]);
  const toggleJam = useCallback(() => sendCommand({ cmd: "toggle_jam" }), [sendCommand]);
  const toggleNoise = useCallback(() => sendCommand({ cmd: "toggle_noise" }), [sendCommand]);
  const toggleEmcon = useCallback(() => sendCommand({ cmd: "toggle_emcon" }), [sendCommand]);
  const togglePause = useCallback(() => sendCommand({ cmd: "pause" }), [sendCommand]);
  const resetSim = useCallback(() => sendCommand({ cmd: "reset" }), [sendCommand]);
  const switchSource = useCallback(
    (source, port = "", baudrate = 115200) =>
      sendCommand({ cmd: "switch_source", source, port, baudrate }),
    [sendCommand]
  );

  return {
    status,
    latest,
    prev,
    history,
    events,
    timeToAlertS,
    spoofEventCount,
    isMeasuringTta,
    lastAck,
    apiBase: DEFAULT_API_BASE,
    sendCommand,
    clearEvents,
    toggleSpoof,
    toggleJam,
    toggleNoise,
    toggleEmcon,
    togglePause,
    resetSim,
    switchSource,
  };
}
