"""
NAVSTRA v3.0 — ESP32-S3 Serial Bridge & Regex Parser
====================================================
Reads live telemetry lines over USB-Serial (PySerial) in a background daemon
thread so the Streamlit Naval Command Console never blocks or freezes.

Expected ESP32-S3 line format (flexible key/value regex parser):
    Mode: GPS | Trust: 100 | Lat: 18.885020 | Lon: 72.750021 | BaroAlt: 2.50

Also extracts optional extended fields when present:
    Time_ms / Time, Raw_Lat / RawLat, Raw_Lon / RawLon, Trusted_Lat / TrustedLat,
    Trusted_Lon / TrustedLon, GPS_Alt / GPSAlt / Alt, Kalman_Gain / K, Bubble_P / P.

Sends single-character attack/test commands ('S', 'J', 'N') back to the ESP32-S3.
"""

from __future__ import annotations

from collections import deque
import math
import re
import threading
import time
from typing import Any, Deque, Dict, List, Optional, Tuple

try:
    import serial
    import serial.tools.list_ports

    PYSERIAL_AVAILABLE = True
except ImportError:
    serial = None  # type: ignore[assignment]
    PYSERIAL_AVAILABLE = False

EARTH_RADIUS_M = 6_371_000.0

# Compiled regex patterns for robust pipe-delimited ESP32 telemetry parsing
_MODE_RE = re.compile(
    r"\bMode\s*[:=]\s*(GPS|HYBRID|DEAD[\s_]*RECKON(?:ING)?|DR)\b",
    re.IGNORECASE,
)
_KV_FLOAT_PATTERNS: Dict[str, re.Pattern[str]] = {
    "Time_ms": re.compile(r"\b(?:Time_ms|TimeMs|Time)\s*[:=]\s*(-?\d+(?:\.\d+)?)", re.IGNORECASE),
    "TrustScore": re.compile(r"\b(?:TrustScore|Trust)\s*[:=]\s*(-?\d+(?:\.\d+)?)", re.IGNORECASE),
    "Raw_Lat": re.compile(r"\b(?:Raw_Lat|RawLat)\s*[:=]\s*(NaN|None|N/?A|LOST|-?\d+(?:\.\d+)?)", re.IGNORECASE),
    "Raw_Lon": re.compile(r"\b(?:Raw_Lon|RawLon)\s*[:=]\s*(NaN|None|N/?A|LOST|-?\d+(?:\.\d+)?)", re.IGNORECASE),
    "Trusted_Lat": re.compile(r"\b(?:Trusted_Lat|TrustedLat)\s*[:=]\s*(NaN|None|N/?A|LOST|-?\d+(?:\.\d+)?)", re.IGNORECASE),
    "Trusted_Lon": re.compile(r"\b(?:Trusted_Lon|TrustedLon)\s*[:=]\s*(NaN|None|N/?A|LOST|-?\d+(?:\.\d+)?)", re.IGNORECASE),
    "Lat": re.compile(r"(?<![A-Za-z_])Lat\s*[:=]\s*(NaN|None|N/?A|LOST|-?\d+(?:\.\d+)?)", re.IGNORECASE),
    "Lon": re.compile(r"(?<![A-Za-z_])Lon\s*[:=]\s*(NaN|None|N/?A|LOST|-?\d+(?:\.\d+)?)", re.IGNORECASE),
    "GPS_Alt": re.compile(r"\b(?:GPS_Alt|GPSAlt|GpsAlt|Alt)\s*[:=]\s*(NaN|None|N/?A|LOST|-?\d+(?:\.\d+)?)", re.IGNORECASE),
    "Baro_Alt": re.compile(r"\b(?:Baro_Alt|BaroAlt|Baro)\s*[:=]\s*(-?\d+(?:\.\d+)?)", re.IGNORECASE),
    "Kalman_Gain": re.compile(r"\b(?:Kalman_Gain|KalmanGain|Gain|K)\s*[:=]\s*(-?\d+(?:\.\d+)?)", re.IGNORECASE),
    "Bubble_P": re.compile(r"\b(?:Bubble_P|BubbleP|Bubble|CovP|P)\s*[:=]\s*(-?\d+(?:\.\d+)?)", re.IGNORECASE),
}


def _to_optional_float(token: Optional[str]) -> Optional[float]:
    if token is None:
        return None
    cleaned = token.strip().upper()
    if cleaned in ("NAN", "NONE", "N/A", "NA", "LOST", ""):
        return None
    try:
        val = float(cleaned)
        return None if math.isnan(val) else val
    except ValueError:
        return None


def _normalize_mode(raw_mode: str) -> str:
    m = raw_mode.strip().upper().replace("_", " ")
    if "DEAD" in m or m == "DR":
        return "DEAD RECKON"
    if "HYBRID" in m:
        return "HYBRID"
    return "GPS"


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2.0) ** 2
    )
    return 2.0 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(a)))


def list_serial_ports() -> List[Tuple[str, str]]:
    """Return list of (port_device, label) tuples for available serial ports."""
    if not PYSERIAL_AVAILABLE:
        return []
    ports = serial.tools.list_ports.comports()
    results: List[Tuple[str, str]] = []
    for p in sorted(ports, key=lambda x: x.device):
        desc = p.description or "Serial Device"
        results.append((p.device, f"{p.device} — {desc}"))
    return results


def parse_esp32_line(
    line: str,
    fallback_time_ms: int = 0,
    prev_trusted_lat: Optional[float] = None,
    prev_trusted_lon: Optional[float] = None,
) -> Optional[Dict[str, Any]]:
    """
    Parse one NAVSTRA ESP32-S3 serial line into the standard 11-field dict.

    Returns None for debug/boot/unrecognized lines so non-telemetry serial logs
    are safely ignored without crashing the dashboard.
    """
    if not line:
        return None

    mode_match = _MODE_RE.search(line)
    if not mode_match:
        return None

    extracted: Dict[str, Optional[float]] = {}
    for key, pattern in _KV_FLOAT_PATTERNS.items():
        m = pattern.search(line)
        extracted[key] = _to_optional_float(m.group(1)) if m else None

    mode = _normalize_mode(mode_match.group(1))
    trust = extracted["TrustScore"]
    if trust is None:
        return None
    trust = max(0.0, min(100.0, trust))

    # Resolve coordinates: support both full Raw/Trusted pairs and simple Lat/Lon
    generic_lat = extracted["Lat"]
    generic_lon = extracted["Lon"]
    trusted_lat = extracted["Trusted_Lat"] if extracted["Trusted_Lat"] is not None else generic_lat
    trusted_lon = extracted["Trusted_Lon"] if extracted["Trusted_Lon"] is not None else generic_lon
    raw_lat = extracted["Raw_Lat"] if extracted["Raw_Lat"] is not None else generic_lat
    raw_lon = extracted["Raw_Lon"] if extracted["Raw_Lon"] is not None else generic_lon

    # During blackout/DR lines where only NaN/LOST is emitted, hold last trusted fix
    if trusted_lat is None:
        trusted_lat = prev_trusted_lat if prev_trusted_lat is not None else 0.0
    if trusted_lon is None:
        trusted_lon = prev_trusted_lon if prev_trusted_lon is not None else 0.0

    baro_alt = extracted["Baro_Alt"] if extracted["Baro_Alt"] is not None else 0.0
    gps_alt = extracted["GPS_Alt"]
    time_ms = int(round(extracted["Time_ms"])) if extracted["Time_ms"] is not None else int(fallback_time_ms)

    # Sensible fallbacks if ESP32 line omits K or Bubble_P
    kalman_gain = extracted["Kalman_Gain"]
    if kalman_gain is None:
        if mode == "DEAD RECKON" or trust < 35.0:
            kalman_gain = 0.0
        elif mode == "HYBRID" or trust < 75.0:
            kalman_gain = round(max(0.05, min(0.55, (trust / 100.0) * 0.65)), 3)
        else:
            kalman_gain = round(max(0.55, min(0.88, (trust / 100.0) * 0.80)), 3)
    else:
        kalman_gain = max(0.0, min(1.0, kalman_gain))

    bubble_p = extracted["Bubble_P"]
    if bubble_p is None:
        if mode == "DEAD RECKON" or trust < 35.0:
            bubble_p = round(65.0 + (40.0 - min(40.0, trust)) * 1.4, 2)
        elif mode == "HYBRID" or trust < 75.0:
            bubble_p = round(18.0 + (75.0 - min(75.0, trust)) * 0.9, 2)
        else:
            bubble_p = round(4.5 + (100.0 - trust) * 0.25, 2)

    return {
        "Time_ms": time_ms,
        "Mode": mode,
        "TrustScore": round(trust, 1),
        "Raw_Lat": round(raw_lat, 6) if raw_lat is not None else None,
        "Raw_Lon": round(raw_lon, 6) if raw_lon is not None else None,
        "Trusted_Lat": round(trusted_lat, 6),
        "Trusted_Lon": round(trusted_lon, 6),
        "GPS_Alt": round(gps_alt, 2) if gps_alt is not None else None,
        "Baro_Alt": round(baro_alt, 2),
        "Kalman_Gain": round(kalman_gain, 3),
        "Bubble_P": round(bubble_p, 2),
    }


class Esp32SerialBridge:
    """Thread-safe USB-Serial telemetry reader & command sender for ESP32-S3."""

    def __init__(self) -> None:
        self._ser: Optional[Any] = None
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._start_monotonic = 0.0

        self._queue: Deque[Dict[str, Any]] = deque(maxlen=120)
        self.connected: bool = False
        self.port: str = ""
        self.baudrate: int = 115200
        self.rx_count: int = 0
        self.tx_count: int = 0
        self.last_raw_line: str = ""
        self.last_error: str = ""
        self.last_record: Optional[Dict[str, Any]] = None

        # Attributes matching NavstraSimulator interface for drop-in UI reuse
        self.last_alert: str = "NONE"
        self.last_residual_m: float = 0.0
        self.last_alt_diff_m: float = 0.0
        self.spoof_active: bool = False
        self.jam_active: bool = False
        self.noise_active: bool = False
        self.start_lat: float = 18.8850
        self.start_lon: float = 72.7500
        self._origin_locked: bool = False

    def connect(self, port: str, baudrate: int = 115200) -> Tuple[bool, str]:
        """Open serial port and start background reader thread."""
        if not PYSERIAL_AVAILABLE:
            msg = "pyserial is not installed. Run: python -m pip install pyserial"
            self.last_error = msg
            return False, msg

        self.disconnect()
        try:
            self._ser = serial.Serial(port=port, baudrate=int(baudrate), timeout=0.4)
        except Exception as exc:
            msg = f"Failed to open {port} @ {baudrate}: {exc}"
            self.last_error = msg
            return False, msg

        self.port = port
        self.baudrate = int(baudrate)
        self.connected = True
        self.last_error = ""
        self.rx_count = 0
        self.tx_count = 0
        self._origin_locked = False
        self._start_monotonic = time.monotonic()
        self._stop_event.clear()

        with self._lock:
            self._queue.clear()

        self._thread = threading.Thread(target=self._reader_loop, daemon=True)
        self._thread.start()
        return True, f"Connected to {port} @ {baudrate} baud"

    def disconnect(self) -> None:
        """Stop reader thread cleanly and release the serial COM port."""
        self._stop_event.set()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=1.0)
        self._thread = None

        if self._ser is not None:
            try:
                if self._ser.is_open:
                    self._ser.close()
            except Exception:
                pass
        self._ser = None
        self.connected = False

    def send_command(self, cmd_char: str) -> Tuple[bool, str]:
        """Send a single command character ('S', 'J', 'N', etc.) to the ESP32-S3."""
        if not self.connected or self._ser is None or not getattr(self._ser, "is_open", False):
            return False, "Serial port not connected"
        cmd = str(cmd_char).strip()[:1].upper()
        if not cmd:
            return False, "Empty command"
        try:
            with self._lock:
                self._ser.write(cmd.encode("ascii"))
                self._ser.flush()
                self.tx_count += 1
            return True, f"TX → {self.port}: '{cmd}'"
        except Exception as exc:
            msg = f"TX failed ({cmd}): {exc}"
            self.last_error = msg
            return False, msg

    def pop_records(self) -> List[Dict[str, Any]]:
        """Return and clear all newly parsed telemetry records since last poll."""
        with self._lock:
            items = list(self._queue)
            self._queue.clear()
        return items

    def _update_diagnostics(self, rec: Dict[str, Any]) -> None:
        raw_lat = rec["Raw_Lat"]
        raw_lon = rec["Raw_Lon"]
        tr_lat = float(rec["Trusted_Lat"])
        tr_lon = float(rec["Trusted_Lon"])
        gps_alt = rec["GPS_Alt"]
        baro_alt = float(rec["Baro_Alt"])

        if not self._origin_locked and tr_lat != 0.0 and tr_lon != 0.0:
            self.start_lat = tr_lat
            self.start_lon = tr_lon
            self._origin_locked = True

        if raw_lat is None or raw_lon is None:
            self.last_residual_m = 0.0
        else:
            self.last_residual_m = round(
                _haversine_m(tr_lat, tr_lon, float(raw_lat), float(raw_lon)), 2
            )

        if gps_alt is None:
            self.last_alt_diff_m = 0.0
        else:
            self.last_alt_diff_m = round(abs(float(gps_alt) - baro_alt), 2)

        mode = str(rec["Mode"])
        trust = float(rec["TrustScore"])
        if raw_lat is None or (mode == "DEAD RECKON" and gps_alt is None):
            self.last_alert = "JAMMING: GPS SIGNAL LOSS (ESP32-S3)"
        elif self.last_residual_m > 120.0 or self.last_alt_diff_m > 40.0 or (mode == "DEAD RECKON" and trust < 40.0):
            self.last_alert = (
                f"SPOOF DETECTED (ESP32-S3): Trust {trust:.0f} | Δ {self.last_residual_m:.0f} m"
            )
        elif mode == "HYBRID" or trust < 75.0:
            self.last_alert = f"DEGRADED GNSS (ESP32-S3): Trust {trust:.0f} — HYBRID"
        else:
            self.last_alert = "NONE"

    def _reader_loop(self) -> None:
        prev_lat: Optional[float] = None
        prev_lon: Optional[float] = None
        while not self._stop_event.is_set():
            ser = self._ser
            if ser is None:
                break
            try:
                raw_bytes = ser.readline()
            except Exception as exc:
                self.last_error = f"Serial read error: {exc}"
                self.connected = False
                break

            if not raw_bytes:
                continue

            line = raw_bytes.decode("utf-8", errors="ignore").strip()
            if not line:
                continue
            self.last_raw_line = line

            elapsed_ms = int(round((time.monotonic() - self._start_monotonic) * 1000))
            rec = parse_esp32_line(
                line,
                fallback_time_ms=elapsed_ms,
                prev_trusted_lat=prev_lat,
                prev_trusted_lon=prev_lon,
            )
            if rec is None:
                continue

            prev_lat = float(rec["Trusted_Lat"])
            prev_lon = float(rec["Trusted_Lon"])
            self._update_diagnostics(rec)
            with self._lock:
                self.last_record = rec
                self.rx_count += 1
                self._queue.append(rec)
