"""
NAVSTRA v3.0 — Naval Command Console (Zero-Blink Redesign)
==========================================================
Sleek Streamlit host integrating:
    - simulator.py      : Exact NAVSTRA v3.0 kinematics, Kalman & Trust Engine
    - serial_reader.py  : Live ESP32-S3 PySerial bridge + regex parser
    - console_ui.py     : Single self-contained HiDPI Canvas + SVG CIC console

In Simulation Mode, the console runs in ONE static iframe with ZERO Streamlit
reruns, ZERO Plotly ResizeObserver loops, and 0.0% blink / stretch / lag.
In Live ESP32-S3 Serial Mode, the sidebar controls real COM-port telemetry,
sends 'S' / 'J' / 'N' over PySerial, and exports the full Black-Box CSV.

Run:
    python -m streamlit run app.py
"""

from __future__ import annotations

from collections import deque
import csv
from datetime import datetime
import html
import io
from pathlib import Path
from typing import Any, Dict, List, Optional

import streamlit as st

from console_ui import build_console_html
from serial_reader import Esp32SerialBridge, PYSERIAL_AVAILABLE, list_serial_ports
from simulator import NavstraSimulator

# ---------------------------------------------------------------------------
# Page Setup & Minimal Chrome Styling
# ---------------------------------------------------------------------------
_FAVICON_PATH = Path(__file__).parent / "frontend" / "public" / "favicon.png"
if not _FAVICON_PATH.exists():
    _FAVICON_PATH = Path(__file__).parent / "favicon.png"

st.set_page_config(
    page_title="NAVSTRA Naval Command Console",
    page_icon=str(_FAVICON_PATH) if _FAVICON_PATH.exists() else "⚓",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
<style>
.stApp {
background: #040911;
color: #e2e8f0;
}
[data-testid="stSidebar"] {
background: #07101e;
border-right: 1px solid #1a3352;
}
.block-container {
padding-top: 0.7rem;
padding-bottom: 0.6rem;
padding-left: 1rem;
padding-right: 1rem;
max-width: 1520px;
}
header[data-testid="stHeader"] {
background: rgba(4, 9, 17, 0.75);
}
[data-testid="stStatusWidget"] {
display: none !important;
}
iframe[title="streamlit_components_v1.html"],
iframe {
border: none !important;
border-radius: 14px;
display: block;
}
.side-badge {
border-radius: 8px;
padding: 8px 10px;
margin: 6px 0 10px 0;
font-family: "Consolas", "Courier New", monospace;
font-size: 0.73rem;
line-height: 1.48;
word-break: break-word;
}
.sb-ok { background: rgba(16,185,129,0.12); border: 1px solid #10b981; color: #6ee7b7; }
.sb-off { background: rgba(10,22,40,0.9); border: 1px solid #1e3554; color: #7ea0c4; }
.sb-emcon { background: rgba(120,53,15,0.28); border: 1px solid #f59e0b; color: #fcd34d; }
</style>
""",
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Session State (Pre-seed Simulation Mode directly from simulator.py)
# ---------------------------------------------------------------------------
MAX_HISTORY = 240
MAX_EVENTS = 80
MAX_BLACKBOX = 50000


def _seed_sim_payload() -> Dict[str, Any]:
    """Generate initial warm-start state using existing NavstraSimulator."""
    sim = NavstraSimulator(dt_s=0.5)
    seed_hist: List[Dict[str, Any]] = []
    seed_bb: List[Dict[str, Any]] = []
    for _ in range(12):  # 6 seconds of crisp nominal track on load
        rec = sim.step()
        seed_hist.append(rec)
        row = dict(rec)
        row.update(
            Source="SIM",
            Alert=sim.last_alert,
            Residual_m=sim.last_residual_m,
            Alt_Diff_m=sim.last_alt_diff_m,
            Spoof_Flag=0,
            Jam_Flag=0,
            Noise_Flag=0,
            EMCON=0,
        )
        seed_bb.append(row)

    last_rec = seed_hist[-1]
    return {
        "mode_type": "live_sim",
        "connected": True,
        "port": "",
        "baudrate": 115200,
        "sim_config": {
            "start_lat": sim.start_lat,
            "start_lon": sim.start_lon,
            "heading_deg": sim.base_heading_deg,
            "speed_mps": sim.speed_mps,
            "dt_s": sim.dt_s,
            "baro_base_alt_m": sim.baro_base_alt_m,
            "spoof_jump_m": sim.spoof_jump_m,
            "spoof_alt_spike_m": sim.spoof_alt_spike_m,
        },
        "phys": {
            "tick": sim.tick_count,
            "time_ms": sim.time_ms,
            "true_lat": sim._true_lat,
            "true_lon": sim._true_lon,
            "trusted_lat": sim._trusted_lat,
            "trusted_lon": sim._trusted_lon,
            "heading_deg": sim._heading_deg,
            "dr_bn": sim._dr_bias_n_mps,
            "dr_be": sim._dr_bias_e_mps,
            "p_cov": sim._p_cov,
            "k_gain": sim._kalman_gain,
            "trust": sim._trust_score,
            "mode": sim._mode,
        },
        "flags": {"spoof": False, "jam": False, "noise": False, "emcon": False},
        "history": seed_hist,
        "blackbox": seed_bb,
        "events": [
            {
                "wall_ts": datetime.now().strftime("%H:%M:%S"),
                "mission_ts": f"T+00:{last_rec['Time_ms'] / 1000.0:04.1f}",
                "level": "SYS",
                "tag": "INIT",
                "msg": "NAVSTRA v3.0 Console online — Zero-blink HiDPI Canvas engine ready (seeded from simulator.py)",
            }
        ],
        "last_alert": sim.last_alert,
        "last_residual_m": sim.last_residual_m,
        "last_alt_diff_m": sim.last_alt_diff_m,
        "prev_spoof_detected": False,
        "spoof_event_count": 0,
        "time_to_alert_s": None,
        "attack_inject_ms": None,
    }


def _rows_to_csv_bytes(rows: List[Dict[str, Any]]) -> bytes:
    if not rows:
        return b""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    for row in rows:
        writer.writerow({k: ("" if v is None else v) for k, v in row.items()})
    return buf.getvalue().encode("utf-8")


if "sim_payload" not in st.session_state:
    st.session_state.sim_payload = _seed_sim_payload()
if "data_source" not in st.session_state:
    st.session_state.data_source = "Simulation Mode"
if "serial_bridge" not in st.session_state:
    st.session_state.serial_bridge = Esp32SerialBridge()
if "serial_ports_cache" not in st.session_state:
    st.session_state.serial_ports_cache = list_serial_ports()
if "serial_history" not in st.session_state:
    st.session_state.serial_history = deque(maxlen=MAX_HISTORY)
if "serial_blackbox" not in st.session_state:
    st.session_state.serial_blackbox = []
if "serial_events" not in st.session_state:
    st.session_state.serial_events = deque(maxlen=MAX_EVENTS)
    st.session_state.serial_events.appendleft(
        {
            "wall_ts": datetime.now().strftime("%H:%M:%S"),
            "mission_ts": "T+00:00.0",
            "level": "SYS",
            "tag": "INIT",
            "msg": "ESP32-S3 Serial Bridge standby — select COM port & Connect",
        }
    )
if "serial_emcon" not in st.session_state:
    st.session_state.serial_emcon = False
if "serial_last_mode" not in st.session_state:
    st.session_state.serial_last_mode = "GPS"
if "serial_last_alert_state" not in st.session_state:
    st.session_state.serial_last_alert_state = "NONE"
if "serial_spoof_count" not in st.session_state:
    st.session_state.serial_spoof_count = 0
if "serial_prev_spoof" not in st.session_state:
    st.session_state.serial_prev_spoof = False
if "serial_inject_ms" not in st.session_state:
    st.session_state.serial_inject_ms = None
if "serial_tta_s" not in st.session_state:
    st.session_state.serial_tta_s = None


def _log_serial_event(level: str, tag: str, msg: str, time_ms: int = 0) -> None:
    s = max(0, time_ms) / 1000.0
    st.session_state.serial_events.appendleft(
        {
            "wall_ts": datetime.now().strftime("%H:%M:%S"),
            "mission_ts": f"T+{int(s // 60):02d}:{s % 60:04.1f}",
            "level": level,
            "tag": tag,
            "msg": msg,
        }
    )


def _send_serial_cmd(cmd_char: str, label: str) -> None:
    bridge: Esp32SerialBridge = st.session_state.serial_bridge
    ok, msg = bridge.send_command(cmd_char)
    if ok:
        if cmd_char in ("S", "J"):
            last = st.session_state.serial_history[-1] if st.session_state.serial_history else None
            st.session_state.serial_inject_ms = int(last["Time_ms"]) if last else 0
        _log_serial_event("CRIT" if cmd_char in ("S", "J") else "WARN", "TX", f"{msg} ({label})")
    else:
        _log_serial_event("WARN", "TX", f"Command '{cmd_char}' blocked: {msg}")


# ---------------------------------------------------------------------------
# Sidebar: Data Source Switcher & ESP32-S3 Serial Controls
# ---------------------------------------------------------------------------
bridge: Esp32SerialBridge = st.session_state.serial_bridge

with st.sidebar:
    st.markdown(
        '<div style="font-family:Consolas,monospace;font-size:0.80rem;'
        'color:#38bdf8;font-weight:800;letter-spacing:0.10em;">'
        '⚓ NAVSTRA v3.0 SOURCE</div>',
        unsafe_allow_html=True,
    )
    st.radio(
        "Telemetry Source",
        options=["Simulation Mode", "Live ESP32-S3 Serial Mode"],
        key="data_source",
    )
    is_serial_mode = st.session_state.data_source == "Live ESP32-S3 Serial Mode"

    if not is_serial_mode:
        st.markdown(
            '<div class="side-badge sb-ok">'
            '<b>● ZERO-BLINK ENGINE ACTIVE</b><br>'
            'All live controls are inside the main console bar:<br>'
            '• <b>[S]</b> Inject Spoofing (5 km + Alt)<br>'
            '• <b>[J]</b> Inject GPS Jamming<br>'
            '• <b>[N]</b> Inject Noisy GPS<br>'
            '• <b>[E]</b> EMCON Stealth Mode<br>'
            '• <b>[Space]</b> Pause / Resume<br>'
            '• <b>⬇ Download Black-Box (.csv)</b>'
            "</div>",
            unsafe_allow_html=True,
        )
        st.caption(
            "Seeded directly from `simulator.py` and rendered on pure offline "
            "HiDPI HTML5 Canvas + SVG — zero Streamlit reruns, zero blink."
        )
    else:
        if not PYSERIAL_AVAILABLE:
            st.error("`pyserial` not installed. Run: `python -m pip install pyserial`")

        p_col, r_col = st.columns([3.2, 1.0], gap="small")
        with r_col:
            st.markdown("<div style='height:26px'></div>", unsafe_allow_html=True)
            if st.button("🔄", help="Refresh COM ports", width="stretch"):
                st.session_state.serial_ports_cache = list_serial_ports()

        ports = st.session_state.serial_ports_cache
        if ports:
            port_opts = [p[0] for p in ports]
            port_lbls = {p[0]: p[1] for p in ports}
        else:
            port_opts = ["COM3", "COM4", "COM5", "COM6"]
            port_lbls = {p: f"{p} (no device detected)" for p in port_opts}

        with p_col:
            sel_port = st.selectbox(
                "COM Port",
                options=port_opts,
                format_func=lambda p: port_lbls.get(p, p),
                key="selected_com_port",
            )
        sel_baud = st.selectbox(
            "Baud Rate",
            options=[115200, 9600, 57600, 230400, 921600],
            index=0,
            key="serial_baud",
        )

        c1, c2 = st.columns(2, gap="small")
        with c1:
            if st.button("Connect", width="stretch", disabled=bridge.connected or not PYSERIAL_AVAILABLE):
                ok, msg = bridge.connect(sel_port, int(sel_baud))
                if ok:
                    st.session_state.serial_inject_ms = None
                    _log_serial_event("OK", "LINK", msg)
                else:
                    _log_serial_event("CRIT", "LINK", msg)
                st.rerun()
        with c2:
            if st.button("Disconnect", width="stretch", disabled=not bridge.connected):
                old_p = bridge.port
                bridge.disconnect()
                _log_serial_event("SYS", "LINK", f"Disconnected from {old_p}")
                st.rerun()

        if bridge.connected:
            raw_prev = html.escape(bridge.last_raw_line[:48]) if bridge.last_raw_line else "Awaiting telemetry..."
            st.markdown(
                f'<div class="side-badge sb-ok">● <b>CONNECTED</b>: {html.escape(bridge.port)} @ {bridge.baudrate}<br>'
                f'RX: {bridge.rx_count} | TX: {bridge.tx_count}<br>'
                f'<span style="opacity:0.85;">{raw_prev}</span></div>',
                unsafe_allow_html=True,
            )
        else:
            err_prev = html.escape(bridge.last_error) if bridge.last_error else "Select COM port and click Connect"
            st.markdown(
                f'<div class="side-badge sb-off">○ <b>DISCONNECTED</b><br>{err_prev}</div>',
                unsafe_allow_html=True,
            )

        st.markdown("**Send Serial Command (ESP32-S3)**")
        b1, b2, b3 = st.columns(3, gap="small")
        with b1:
            if st.button("S", width="stretch", help="Send 'S' — Spoof", disabled=not bridge.connected):
                _send_serial_cmd("S", "Spoof")
        with b2:
            if st.button("J", width="stretch", help="Send 'J' — Jam", disabled=not bridge.connected):
                _send_serial_cmd("J", "Jam")
        with b3:
            if st.button("N", width="stretch", help="Send 'N' — Noise", disabled=not bridge.connected):
                _send_serial_cmd("N", "Noise")

        st.toggle("EMCON Stealth Mode", key="serial_emcon")
        if st.session_state.serial_emcon:
            st.markdown(
                '<div class="side-badge sb-emcon">🔇 <b>EMCON ACTIVE</b> — RF/Wi-Fi TX OFF</div>',
                unsafe_allow_html=True,
            )

        st.divider()
        bb_bytes = _rows_to_csv_bytes(st.session_state.serial_blackbox)
        st.download_button(
            label=f"⬇ Download ESP32 Log ({len(st.session_state.serial_blackbox)})",
            data=bb_bytes,
            file_name=f"navstra_esp32_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            mime="text/csv",
            disabled=(len(st.session_state.serial_blackbox) == 0),
            width="stretch",
        )


# ---------------------------------------------------------------------------
# Main View
# ---------------------------------------------------------------------------
@st.fragment(run_every=1.5)
def render_serial_console() -> None:
    new_items = bridge.pop_records() if bridge.connected else []
    for item in new_items:
        st.session_state.serial_history.append(item)
        t_ms = int(item["Time_ms"])
        trust = float(item["TrustScore"])
        raw_alert = str(bridge.last_alert)

        row = dict(item)
        row.update(
            Source=f"ESP32:{bridge.port}" if bridge.port else "ESP32",
            Alert=raw_alert,
            Residual_m=bridge.last_residual_m,
            Alt_Diff_m=bridge.last_alt_diff_m,
            Spoof_Flag=0,
            Jam_Flag=0,
            Noise_Flag=0,
            EMCON=int(bool(st.session_state.serial_emcon)),
        )
        if len(st.session_state.serial_blackbox) >= MAX_BLACKBOX:
            st.session_state.serial_blackbox.pop(0)
        st.session_state.serial_blackbox.append(row)

        if item["Mode"] != st.session_state.serial_last_mode:
            lvl = "OK" if item["Mode"] == "GPS" else ("WARN" if item["Mode"] == "HYBRID" else "CRIT")
            _log_serial_event(lvl, "MODE", f"{st.session_state.serial_last_mode} → {item['Mode']} (Trust {trust:.1f})", t_ms)
            st.session_state.serial_last_mode = item["Mode"]

        cur_a = "SPOOF" if raw_alert.startswith("SPOOF") else ("JAM" if raw_alert.startswith("JAMMING") else ("NOISE" if raw_alert.startswith("DEGRADED") else "NONE"))
        if cur_a != st.session_state.serial_last_alert_state:
            if cur_a == "SPOOF":
                _log_serial_event("CRIT", "ALERT", raw_alert, t_ms)
            elif cur_a == "JAM":
                _log_serial_event("CRIT", "ALERT", raw_alert, t_ms)
            elif cur_a == "NOISE":
                _log_serial_event("WARN", "ALERT", raw_alert, t_ms)
            else:
                _log_serial_event("OK", "CLEAR", "GNSS anomaly cleared", t_ms)
            st.session_state.serial_last_alert_state = cur_a

        is_sp = cur_a == "SPOOF"
        if is_sp and not st.session_state.serial_prev_spoof:
            st.session_state.serial_spoof_count += 1
        st.session_state.serial_prev_spoof = is_sp

        if trust < 40.0 and st.session_state.serial_inject_ms is not None:
            tta = round(max(0.0, (t_ms - int(st.session_state.serial_inject_ms)) / 1000.0), 2)
            st.session_state.serial_tta_s = tta
            st.session_state.serial_inject_ms = None
            _log_serial_event("CRIT", "TTA", f"Time-to-Alert measured: {tta:.2f} s", t_ms)

    hist_list = list(st.session_state.serial_history)
    if not hist_list:
        hist_list = [
            {
                "Time_ms": 0,
                "Mode": "GPS",
                "TrustScore": 0.0,
                "Raw_Lat": None,
                "Raw_Lon": None,
                "Trusted_Lat": bridge.start_lat,
                "Trusted_Lon": bridge.start_lon,
                "GPS_Alt": None,
                "Baro_Alt": 0.0,
                "Kalman_Gain": 0.0,
                "Bubble_P": 0.0,
            }
        ]
    last_r = hist_list[-1]
    payload: Dict[str, Any] = {
        "mode_type": "snapshot",
        "connected": bridge.connected,
        "port": bridge.port or "UNCONNECTED",
        "baudrate": bridge.baudrate,
        "sim_config": {
            "start_lat": bridge.start_lat,
            "start_lon": bridge.start_lon,
            "heading_deg": 45.0,
            "speed_mps": 6.2,
            "dt_s": 0.5,
            "baro_base_alt_m": 2.5,
            "spoof_jump_m": 5000.0,
            "spoof_alt_spike_m": 180.0,
        },
        "phys": {
            "tick": len(hist_list),
            "time_ms": int(last_r["Time_ms"]),
            "true_lat": float(last_r["Trusted_Lat"]),
            "true_lon": float(last_r["Trusted_Lon"]),
            "trusted_lat": float(last_r["Trusted_Lat"]),
            "trusted_lon": float(last_r["Trusted_Lon"]),
            "heading_deg": 45.0,
            "dr_bn": 0.0,
            "dr_be": 0.0,
            "p_cov": float(last_r["Bubble_P"]),
            "k_gain": float(last_r["Kalman_Gain"]),
            "trust": float(last_r["TrustScore"]),
            "mode": str(last_r["Mode"]),
        },
        "flags": {
            "spoof": False,
            "jam": False,
            "noise": False,
            "emcon": bool(st.session_state.serial_emcon),
        },
        "history": hist_list,
        "blackbox": st.session_state.serial_blackbox,
        "events": list(st.session_state.serial_events),
        "last_alert": bridge.last_alert if bridge.connected else "AWAITING ESP32-S3 SERIAL STREAM — OPEN SIDEBAR TO CONNECT",
        "last_residual_m": bridge.last_residual_m,
        "last_alt_diff_m": bridge.last_alt_diff_m,
        "prev_spoof_detected": st.session_state.serial_prev_spoof,
        "spoof_event_count": st.session_state.serial_spoof_count,
        "time_to_alert_s": st.session_state.serial_tta_s,
        "attack_inject_ms": st.session_state.serial_inject_ms,
    }
    st.iframe(build_console_html(payload), width="stretch", height=1440)


if st.session_state.data_source == "Live ESP32-S3 Serial Mode":
    render_serial_console()
else:
    # Single static iframe — zero Streamlit reruns, zero blink, zero stretch!
    st.iframe(build_console_html(st.session_state.sim_payload), width="stretch", height=1440)
