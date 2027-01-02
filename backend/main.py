"""
NAVSTRA v3.0 — FastAPI WebSocket & REST Backend
===============================================
Connects the existing simulator.py and serial_reader.py to a React frontend
over a 2 Hz (500 ms) WebSocket stream plus REST endpoints.

Endpoints:
    WS  /ws/telemetry   : 2 Hz live JSON telemetry stream + bidirectional commands
    GET /api/ports      : Available USB-Serial COM ports list
    GET /api/export-csv : Full-session Black-Box CSV download
    GET /api/health     : Server & active link status

WebSocket Commands (JSON from frontend):
    {"cmd": "toggle_spoof"}
    {"cmd": "toggle_jam"}
    {"cmd": "toggle_noise"}
    {"cmd": "toggle_emcon"}
    {"cmd": "pause"}                                 # optional "value": true/false
    {"cmd": "reset"}
    {"cmd": "switch_source", "source": "SIM" | "SERIAL", "port": "COM5", "baudrate": 115200}

Run from project root (C:\\Navstra2.0\\navstra_project):
    python -m uvicorn backend.main:app --reload --port 8000
"""

from __future__ import annotations

import asyncio
from collections import deque
from contextlib import asynccontextmanager
import csv
from datetime import datetime
import io
from pathlib import Path
import sys
from typing import Any, Deque, Dict, List, Optional, Set, Tuple

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse

# Ensure parent project directory is importable regardless of launch cwd
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from serial_reader import Esp32SerialBridge, PYSERIAL_AVAILABLE, list_serial_ports  # noqa: E402
from simulator import NavstraSimulator  # noqa: E402

TICK_INTERVAL_S = 0.5
MAX_HISTORY = 240
MAX_EVENTS = 80
MAX_BLACKBOX = 50_000

CSV_COLUMNS = [
    "Time_ms",
    "Mode",
    "TrustScore",
    "Raw_Lat",
    "Raw_Lon",
    "Trusted_Lat",
    "Trusted_Lon",
    "GPS_Alt",
    "Baro_Alt",
    "Kalman_Gain",
    "Bubble_P",
    "Alert",
    "Residual_m",
    "Alt_Diff_m",
    "Spoof_Flag",
    "Jam_Flag",
    "Noise_Flag",
    "EMCON",
    "Source",
]


def _fmt_mission_ts(time_ms: int) -> str:
    total_s = max(0, time_ms) / 1000.0
    return f"T+{int(total_s // 60):02d}:{total_s % 60:04.1f}"


class NavstraTelemetryHub:
    """Centralized state hub driving 2 Hz telemetry broadcast & commands."""

    def __init__(self) -> None:
        self.simulator = NavstraSimulator(dt_s=TICK_INTERVAL_S)
        self.serial_bridge = Esp32SerialBridge()

        self.source: str = "SIM"  # "SIM" | "SERIAL"
        self.paused: bool = False
        self.emcon_active: bool = False

        # Tracking buffers & benchmarks
        self.history: Deque[Dict[str, Any]] = deque(maxlen=MAX_HISTORY)
        self.blackbox: List[Dict[str, Any]] = []
        self.events: Deque[Dict[str, Any]] = deque(maxlen=MAX_EVENTS)

        self.latest_packet: Optional[Dict[str, Any]] = None
        self.last_logged_mode: str = "GPS"
        self.last_alert_state: str = "NONE"
        self.prev_spoof_detected: bool = False
        self.spoof_event_count: int = 0
        self.time_to_alert_s: Optional[float] = None
        self.attack_inject_ms: Optional[int] = None

        # Active WebSocket clients
        self.clients: Set[WebSocket] = set()
        self._loop_task: Optional[asyncio.Task[None]] = None

        # Seed initial nominal record immediately so first client is never blank
        self._log_event("SYS", "INIT", "NAVSTRA v3.0 FastAPI telemetry hub online", time_ms=0)
        self._step_simulator()

    def _log_event(self, level: str, tag: str, msg: str, time_ms: Optional[int] = None) -> None:
        if time_ms is None:
            time_ms = int(self.latest_packet["Time_ms"]) if self.latest_packet else 0
        self.events.appendleft(
            {
                "wall_ts": datetime.now().strftime("%H:%M:%S"),
                "mission_ts": _fmt_mission_ts(time_ms),
                "level": level,
                "tag": tag,
                "msg": msg,
            }
        )

    def _compose_packet(
        self,
        rec: Dict[str, Any],
        alert_text: str,
        residual_m: float,
        alt_diff_m: float,
        heading_deg: float,
    ) -> Dict[str, Any]:
        """Build the exact 18-field telemetry payload plus compact UI metadata."""
        source_label = (
            f"SERIAL:{self.serial_bridge.port}"
            if self.source == "SERIAL" and self.serial_bridge.port
            else self.source
        )
        return {
            # Required 18 telemetry fields
            "Time_ms": int(rec["Time_ms"]),
            "Mode": str(rec["Mode"]),
            "TrustScore": float(rec["TrustScore"]),
            "Raw_Lat": rec["Raw_Lat"],
            "Raw_Lon": rec["Raw_Lon"],
            "Trusted_Lat": float(rec["Trusted_Lat"]),
            "Trusted_Lon": float(rec["Trusted_Lon"]),
            "GPS_Alt": rec["GPS_Alt"],
            "Baro_Alt": float(rec["Baro_Alt"]),
            "Kalman_Gain": float(rec["Kalman_Gain"]),
            "Bubble_P": float(rec["Bubble_P"]),
            "Alert": str(alert_text),
            "Residual_m": round(float(residual_m), 2),
            "Alt_Diff_m": round(float(alt_diff_m), 2),
            "Spoof_Flag": int(bool(self.simulator.spoof_active)) if self.source == "SIM" else int(bool(self.serial_bridge.spoof_active)),
            "Jam_Flag": int(bool(self.simulator.jam_active)) if self.source == "SIM" else int(bool(self.serial_bridge.jam_active)),
            "Noise_Flag": int(bool(self.simulator.noise_active)) if self.source == "SIM" else int(bool(self.serial_bridge.noise_active)),
            "EMCON": int(bool(self.emcon_active)),
            # Helpful metadata for React console widgets
            "Source": source_label,
            "Paused": self.paused,
            "Connected": True if self.source == "SIM" else self.serial_bridge.connected,
            "Port": self.serial_bridge.port if self.source == "SERIAL" else "",
            "Baudrate": self.serial_bridge.baudrate if self.source == "SERIAL" else 0,
            "Heading_deg": round(float(heading_deg), 1),
            "Time_to_Alert_s": self.time_to_alert_s,
            "Spoof_Event_Count": self.spoof_event_count,
            "Blackbox_Count": len(self.blackbox),
            "RX_Count": self.serial_bridge.rx_count if self.source == "SERIAL" else len(self.blackbox),
            "TX_Count": self.serial_bridge.tx_count if self.source == "SERIAL" else 0,
        }

    def _record_and_evaluate(self, packet: Dict[str, Any]) -> None:
        """Append to history/blackbox and update mode logs, Spoof Count & Time-to-Alert."""
        self.latest_packet = packet
        self.history.append(packet)

        if len(self.blackbox) >= MAX_BLACKBOX:
            self.blackbox.pop(0)
        self.blackbox.append({col: packet.get(col) for col in CSV_COLUMNS})

        t_ms = int(packet["Time_ms"])
        mode = str(packet["Mode"])
        trust = float(packet["TrustScore"])
        alert_str = str(packet["Alert"])
        residual_m = float(packet["Residual_m"])
        alt_diff_m = float(packet["Alt_Diff_m"])

        # Mode switch log
        if mode != self.last_logged_mode:
            lvl = "OK" if mode == "GPS" else ("WARN" if mode == "HYBRID" else "CRIT")
            self._log_event(lvl, "MODE", f"{self.last_logged_mode} -> {mode} (Trust {trust:.1f})", t_ms)
            self.last_logged_mode = mode

        # Alert transition log
        if alert_str.startswith("SPOOF"):
            cur_a = "SPOOF"
        elif alert_str.startswith("JAMMING"):
            cur_a = "JAM"
        elif alert_str.startswith("NOISE") or alert_str.startswith("DEGRADED"):
            cur_a = "NOISE"
        else:
            cur_a = "NONE"

        if cur_a != self.last_alert_state:
            if cur_a == "SPOOF":
                self._log_event("CRIT", "ALERT", f"SPOOF DETECTED ({residual_m:,.0f} m | ΔAlt {alt_diff_m:.1f} m)", t_ms)
            elif cur_a == "JAM":
                self._log_event("CRIT", "ALERT", "GPS SIGNAL LOST — Dead Reckoning active", t_ms)
            elif cur_a == "NOISE":
                self._log_event("WARN", "ALERT", "High GPS multipath noise — Dynamic R elevated", t_ms)
            else:
                self._log_event("OK", "CLEAR", "GNSS anomaly cleared — nominal lock returning", t_ms)
            self.last_alert_state = cur_a

        # Edge-triggered Spoofing Event Count
        is_spoof_now = cur_a == "SPOOF" or residual_m > 120.0 or alt_diff_m > 40.0
        if is_spoof_now and not self.prev_spoof_detected:
            self.spoof_event_count += 1
        self.prev_spoof_detected = is_spoof_now

        # Time-to-Alert (attack trigger -> Trust < 40)
        if trust < 40.0 and self.attack_inject_ms is not None:
            tta = round(max(0.0, (t_ms - self.attack_inject_ms) / 1000.0), 2)
            self.time_to_alert_s = tta
            self.attack_inject_ms = None
            self._log_event("CRIT", "TTA", f"Time-to-Alert measured: {tta:.2f} s", t_ms)

    def _step_simulator(self) -> Dict[str, Any]:
        rec = self.simulator.step()
        packet = self._compose_packet(
            rec,
            alert_text=self.simulator.last_alert,
            residual_m=self.simulator.last_residual_m,
            alt_diff_m=self.simulator.last_alt_diff_m,
            heading_deg=self.simulator._heading_deg,
        )
        self._record_and_evaluate(packet)
        return packet

    def _poll_serial(self) -> List[Dict[str, Any]]:
        emitted: List[Dict[str, Any]] = []
        if not self.serial_bridge.connected:
            return emitted
        for rec in self.serial_bridge.pop_records():
            packet = self._compose_packet(
                rec,
                alert_text=self.serial_bridge.last_alert,
                residual_m=self.serial_bridge.last_residual_m,
                alt_diff_m=self.serial_bridge.last_alt_diff_m,
                heading_deg=45.0,
            )
            self._record_and_evaluate(packet)
            emitted.append(packet)
        return emitted

    def current_status_snapshot(self, include_history: bool = False) -> Dict[str, Any]:
        """Return latest telemetry packet with synced live flags & event list."""
        base = dict(self.latest_packet) if self.latest_packet else {}
        base["Paused"] = self.paused
        base["EMCON"] = int(bool(self.emcon_active))
        base["Source"] = (
            f"SERIAL:{self.serial_bridge.port}"
            if self.source == "SERIAL" and self.serial_bridge.port
            else self.source
        )
        base["Connected"] = True if self.source == "SIM" else self.serial_bridge.connected
        base["Port"] = self.serial_bridge.port if self.source == "SERIAL" else ""
        base["Baudrate"] = self.serial_bridge.baudrate if self.source == "SERIAL" else 0
        if self.source == "SIM":
            base["Spoof_Flag"] = int(bool(self.simulator.spoof_active))
            base["Jam_Flag"] = int(bool(self.simulator.jam_active))
            base["Noise_Flag"] = int(bool(self.simulator.noise_active))
        base["Time_to_Alert_s"] = self.time_to_alert_s
        base["Spoof_Event_Count"] = self.spoof_event_count
        base["Blackbox_Count"] = len(self.blackbox)
        base["Events"] = list(self.events)[:25]
        if include_history:
            base["History"] = list(self.history)[-120:]
        return base

    def reset(self) -> None:
        self.simulator.reset()
        self.simulator.spoof_active = False
        self.simulator.jam_active = False
        self.simulator.noise_active = False
        self.serial_bridge.spoof_active = False
        self.serial_bridge.jam_active = False
        self.serial_bridge.noise_active = False
        self.emcon_active = False
        self.paused = False
        self.history.clear()
        self.blackbox.clear()
        self.events.clear()
        self.last_logged_mode = "GPS"
        self.last_alert_state = "NONE"
        self.prev_spoof_detected = False
        self.spoof_event_count = 0
        self.time_to_alert_s = None
        self.attack_inject_ms = None
        self._log_event("SYS", "RESET", "Telemetry session reset — GPS nominal lock", time_ms=0)
        if self.source == "SIM":
            self._step_simulator()

    def handle_command(self, payload: Dict[str, Any]) -> Tuple[bool, str]:
        """Process a JSON command received over /ws/telemetry."""
        cmd = str(payload.get("cmd", "")).strip().lower()
        t_ms = int(self.latest_packet["Time_ms"]) if self.latest_packet else 0

        if cmd == "toggle_spoof":
            if self.source == "SERIAL":
                ok, msg = self.serial_bridge.send_command("S")
                if ok:
                    self.serial_bridge.spoof_active = not self.serial_bridge.spoof_active
                    self.attack_inject_ms = t_ms if self.serial_bridge.spoof_active else None
                self._log_event("CRIT" if ok else "WARN", "TX", msg, t_ms)
                return ok, msg
            self.simulator.spoof_active = not self.simulator.spoof_active
            state = self.simulator.spoof_active
            self.attack_inject_ms = t_ms if state else None
            msg = f"Spoofing {'ENABLED' if state else 'DISABLED'}"
            self._log_event("CRIT" if state else "OK", "SPOOF", msg, t_ms)
            return True, msg

        if cmd == "toggle_jam":
            if self.source == "SERIAL":
                ok, msg = self.serial_bridge.send_command("J")
                if ok:
                    self.serial_bridge.jam_active = not self.serial_bridge.jam_active
                    self.attack_inject_ms = t_ms if self.serial_bridge.jam_active else None
                self._log_event("CRIT" if ok else "WARN", "TX", msg, t_ms)
                return ok, msg
            self.simulator.jam_active = not self.simulator.jam_active
            state = self.simulator.jam_active
            self.attack_inject_ms = t_ms if state else None
            msg = f"GPS Jamming {'ENABLED' if state else 'DISABLED'}"
            self._log_event("CRIT" if state else "OK", "JAM", msg, t_ms)
            return True, msg

        if cmd == "toggle_noise":
            if self.source == "SERIAL":
                ok, msg = self.serial_bridge.send_command("N")
                if ok:
                    self.serial_bridge.noise_active = not self.serial_bridge.noise_active
                self._log_event("WARN", "TX", msg, t_ms)
                return ok, msg
            self.simulator.noise_active = not self.simulator.noise_active
            state = self.simulator.noise_active
            msg = f"Noisy GPS {'ENABLED' if state else 'DISABLED'}"
            self._log_event("WARN" if state else "OK", "NOISE", msg, t_ms)
            return True, msg

        if cmd == "toggle_emcon":
            self.emcon_active = not self.emcon_active
            msg = (
                "EMCON Stealth ENGAGED — RF/Wi-Fi TX DISABLED (Rx-Only)"
                if self.emcon_active
                else "EMCON Stealth RELEASED — RF/Wi-Fi TX STANDBY"
            )
            self._log_event("EMCON" if self.emcon_active else "SYS", "EMCON", msg, t_ms)
            return True, msg

        if cmd == "pause":
            if "value" in payload and isinstance(payload["value"], bool):
                self.paused = payload["value"]
            else:
                self.paused = not self.paused
            msg = "Telemetry PAUSED" if self.paused else "Telemetry RESUMED"
            self._log_event("SYS", "CTRL", msg, t_ms)
            return True, msg

        if cmd == "reset":
            self.reset()
            return True, "Simulation & Black-Box log reset"

        if cmd == "switch_source":
            raw_src = str(payload.get("source", "SIM")).strip().upper()
            if raw_src in ("SIM", "SIMULATION", "SIMULATOR", "MOCK"):
                if self.serial_bridge.connected:
                    self.serial_bridge.disconnect()
                self.source = "SIM"
                self.attack_inject_ms = None
                self._log_event("SYS", "SOURCE", "Switched to Simulation Mode (simulator.py)", t_ms)
                return True, "Switched to Simulation Mode"

            if raw_src in ("SERIAL", "ESP32", "LIVE", "HARDWARE"):
                port = str(payload.get("port", "")).strip()
                baudrate = int(payload.get("baudrate") or payload.get("baud") or 115200)
                if not port:
                    avail = list_serial_ports()
                    if not avail:
                        return False, "No COM port provided or detected"
                    port = avail[0][0]
                ok, msg = self.serial_bridge.connect(port, baudrate)
                if ok:
                    self.source = "SERIAL"
                    self.attack_inject_ms = None
                    self._log_event("OK", "SOURCE", f"Live ESP32-S3 Serial active: {msg}", t_ms)
                else:
                    self._log_event("CRIT", "LINK", msg, t_ms)
                return ok, msg

            return False, f"Unknown source '{raw_src}' (expected 'SIM' or 'SERIAL')"

        return False, f"Unknown command '{cmd}'"

    async def broadcast(self, message: Dict[str, Any]) -> None:
        if not self.clients:
            return
        dead: List[WebSocket] = []
        for ws in list(self.clients):
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.clients.discard(ws)

    async def _run_loop(self) -> None:
        while True:
            t_start = asyncio.get_running_loop().time()
            try:
                if not self.paused:
                    if self.source == "SIM":
                        self._step_simulator()
                        await self.broadcast(self.current_status_snapshot())
                    else:
                        new_packets = self._poll_serial()
                        if new_packets:
                            await self.broadcast(self.current_status_snapshot())
                        else:
                            # Keep heartbeat alive every 500 ms with current serial link state
                            await self.broadcast(self.current_status_snapshot())
                else:
                    await self.broadcast(self.current_status_snapshot())
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self._log_event("WARN", "SYS", f"Telemetry loop notice: {exc}")

            elapsed = asyncio.get_running_loop().time() - t_start
            await asyncio.sleep(max(0.05, TICK_INTERVAL_S - elapsed))

    def start(self) -> None:
        if self._loop_task is None or self._loop_task.done():
            self._loop_task = asyncio.create_task(self._run_loop())

    async def stop(self) -> None:
        if self._loop_task is not None and not self._loop_task.done():
            self._loop_task.cancel()
            try:
                await self._loop_task
            except asyncio.CancelledError:
                pass
        self._loop_task = None
        if self.serial_bridge.connected:
            self.serial_bridge.disconnect()

    def build_csv_bytes(self) -> bytes:
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for row in self.blackbox:
            writer.writerow({k: ("" if row.get(k) is None else row.get(k)) for k in CSV_COLUMNS})
        return buf.getvalue().encode("utf-8")


hub = NavstraTelemetryHub()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    hub.start()
    try:
        yield
    finally:
        await hub.stop()


app = FastAPI(
    title="NAVSTRA v3.0 Telemetry API",
    version="3.0.0",
    description="Real-time 2 Hz WebSocket telemetry & ESP32-S3 Serial bridge for NAVSTRA Naval Command Console.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8501",
        "http://127.0.0.1:8501",
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


@app.get("/api/health")
def get_health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "source": hub.source,
        "paused": hub.paused,
        "emcon": hub.emcon_active,
        "serial_connected": hub.serial_bridge.connected,
        "serial_port": hub.serial_bridge.port,
        "blackbox_rows": len(hub.blackbox),
        "ws_clients": len(hub.clients),
    }


@app.get("/api/ports")
def get_serial_ports() -> Dict[str, Any]:
    """Return available USB-Serial COM ports for Live ESP32-S3 mode."""
    ports = list_serial_ports()
    return {
        "pyserial_available": PYSERIAL_AVAILABLE,
        "ports": [{"device": dev, "description": desc} for dev, desc in ports],
        "active_source": hub.source,
        "connected": hub.serial_bridge.connected,
        "active_port": hub.serial_bridge.port,
        "baudrate": hub.serial_bridge.baudrate,
    }


@app.get("/api/export-csv")
def export_blackbox_csv():
    """Download the complete session Black-Box telemetry log as .csv."""
    if not hub.blackbox:
        return JSONResponse(status_code=404, content={"detail": "No telemetry recorded yet."})
    csv_bytes = hub.build_csv_bytes()
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"navstra_blackbox_{stamp}.csv"
    return StreamingResponse(
        io.BytesIO(csv_bytes),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.websocket("/ws/telemetry")
async def websocket_telemetry(websocket: WebSocket) -> None:
    """2 Hz telemetry JSON stream + bidirectional tactical command channel."""
    await websocket.accept()
    hub.clients.add(websocket)
    try:
        # Send immediate snapshot WITH rolling 60s history so refresh never shows blank charts
        await websocket.send_json(hub.current_status_snapshot(include_history=True))
        while True:
            payload = await websocket.receive_json()
            if not isinstance(payload, dict):
                await websocket.send_json({"type": "ack", "ok": False, "message": "Invalid JSON object"})
                continue
            ok, msg = hub.handle_command(payload)
            await websocket.send_json(
                {
                    "type": "ack",
                    "cmd": payload.get("cmd"),
                    "ok": ok,
                    "message": msg,
                }
            )
            # Push updated state instantly (include reset history on reset/switch_source)
            cmd_name = str(payload.get("cmd", "")).strip().lower()
            await hub.broadcast(
                hub.current_status_snapshot(include_history=(cmd_name in ("reset", "switch_source")))
            )
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        hub.clients.discard(websocket)
