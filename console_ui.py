"""
NAVSTRA v3.0 — Zero-Blink Naval CIC Console (HTML5 HiDPI Canvas + SVG)
======================================================================
Renders the entire Naval Command Console inside ONE self-contained, 100%
offline HTML/CSS/JS panel using crisp SVG gauges and Retina HiDPI <canvas>
charts/radar — eliminating Streamlit's Plotly ResizeObserver stretch/blink
loops completely.

Modes:
    - mode="live_sim"  : Runs exact NAVSTRA v3.0 kinematics, Kalman filter,
                         Trust Engine, Attack Controls (S/J/N/EMCON), Event
                         Log, and Black-Box CSV download entirely in-browser
                         at exact 500 ms (2 Hz) with 0.0% blink & 0.0% lag.
    - mode="snapshot"  : Renders externally supplied telemetry records from
                         the live ESP32-S3 PySerial bridge (serial_reader.py).
"""

from __future__ import annotations

import json
from typing import Any, Dict, List


def build_console_html(payload: Dict[str, Any]) -> str:
    """Return the complete self-contained HTML string for components.html()."""
    data_json = json.dumps(payload, separators=(",", ":"))
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>NAVSTRA v3.0 Naval Command Console</title>
<style>
  :root {{
    --bg: #050c17;
    --panel: #0a1628;
    --panel-2: #0d1c33;
    --border: #1a3352;
    --cyan: #38bdf8;
    --green: #00e5a0;
    --amber: #f59e0b;
    --red: #ef4444;
    --coral: #fb923c;
    --text: #e6eef8;
    --muted: #7c97b8;
    --mono: "Consolas", "JetBrains Mono", "Courier New", ui-monospace, monospace;
    --sans: "Segoe UI", system-ui, -apple-system, sans-serif;
  }}
  * {{
    box-sizing: border-box;
    margin: 0;
    padding: 0;
  }}
  html, body {{
    background: transparent;
    color: var(--text);
    font-family: var(--sans);
    overflow-x: hidden;
    -webkit-font-smoothing: antialiased;
  }}
  .console {{
    background: radial-gradient(circle at 18% 0%, #0b1c36 0%, #050c17 55%, #040911 100%);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 14px 16px 16px 16px;
    display: flex;
    flex-direction: column;
    gap: 11px;
  }}
  /* Top Command Bar */
  .topbar {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;
    background: linear-gradient(90deg, #091528 0%, #0e213d 100%);
    border: 1px solid #1e3a5f;
    border-left: 4px solid var(--cyan);
    border-radius: 10px;
    padding: 11px 16px;
    min-height: 58px;
  }}
  .brand-title {{
    font-size: 1.18rem;
    font-weight: 800;
    letter-spacing: 0.08em;
    color: #f4f8fc;
    line-height: 1.15;
  }}
  .brand-sub {{
    font-family: var(--mono);
    font-size: 0.70rem;
    letter-spacing: 0.14em;
    color: #7ea0c4;
    text-transform: uppercase;
    margin-top: 2px;
  }}
  .top-chips {{
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }}
  .chip {{
    font-family: var(--mono);
    font-size: 0.74rem;
    padding: 5px 10px;
    border-radius: 6px;
    border: 1px solid #214066;
    background: rgba(11, 27, 50, 0.9);
    color: #9ec5e8;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }}
  .chip.emcon-on {{
    color: #fbbf24;
    border-color: #f59e0b;
    background: rgba(245, 158, 11, 0.16);
    font-weight: 800;
  }}
  .chip.live-on {{ color: #34d399; border-color: rgba(16, 185, 129, 0.45); }}
  .chip.live-off {{ color: #fbbf24; border-color: rgba(245, 158, 11, 0.45); }}
  .mode-pill {{
    display: inline-flex;
    align-items: center;
    gap: 7px;
    font-family: var(--mono);
    font-size: 0.84rem;
    font-weight: 800;
    letter-spacing: 0.09em;
    padding: 6px 15px;
    border-radius: 999px;
    border: 1.5px solid transparent;
    white-space: nowrap;
    min-width: 110px;
    justify-content: center;
  }}
  .mode-dot {{
    width: 9px;
    height: 9px;
    border-radius: 50%;
  }}
  .mode-GPS {{ color: #34d399; background: rgba(16,185,129,0.14); border-color: #10b981; }}
  .mode-GPS .mode-dot {{ background: #10b981; box-shadow: 0 0 8px #10b981; }}
  .mode-HYBRID {{ color: #fbbf24; background: rgba(245,158,11,0.15); border-color: #f59e0b; }}
  .mode-HYBRID .mode-dot {{ background: #f59e0b; box-shadow: 0 0 8px #f59e0b; }}
  .mode-DEAD {{ color: #f87171; background: rgba(239,68,68,0.18); border-color: #ef4444; }}
  .mode-DEAD .mode-dot {{ background: #ef4444; box-shadow: 0 0 10px #ef4444; }}

  /* Fixed-Height Alert Banner */
  @keyframes critPulse {{
    0%, 100% {{ border-color: #ef4444; box-shadow: 0 0 8px rgba(239,68,68,0.3); }}
    50% {{ border-color: #fca5a5; box-shadow: 0 0 18px rgba(239,68,68,0.65); }}
  }}
  .banner {{
    height: 44px;
    border-radius: 8px;
    padding: 0 16px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    font-family: var(--mono);
    overflow: hidden;
  }}
  .banner-ok {{
    background: rgba(16,185,129,0.08);
    border: 1px solid rgba(16,185,129,0.35);
    color: #6ee7b7;
  }}
  .banner-warn {{
    background: rgba(245,158,11,0.12);
    border: 1px solid rgba(245,158,11,0.55);
    color: #fcd34d;
  }}
  .banner-crit {{
    background: linear-gradient(90deg, rgba(127,29,29,0.92), rgba(185,28,28,0.88), rgba(127,29,29,0.92));
    border: 1.5px solid #ef4444;
    color: #fef2f2;
    animation: critPulse 1.2s ease-in-out infinite;
  }}
  .banner-main {{
    font-size: 0.90rem;
    font-weight: 800;
    letter-spacing: 0.08em;
    white-space: nowrap;
  }}
  .banner-detail {{
    font-size: 0.75rem;
    opacity: 0.92;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }}

  /* Interactive Tactical Action Strip */
  .ctrl-bar {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    background: #081222;
    border: 1px solid #18304d;
    border-radius: 9px;
    padding: 8px 10px;
  }}
  .ctrl-group {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 7px;
  }}
  .tbtn {{
    font-family: var(--mono);
    font-size: 0.74rem;
    font-weight: 700;
    letter-spacing: 0.04em;
    padding: 6px 12px;
    border-radius: 7px;
    border: 1px solid #244369;
    background: #0d1d34;
    color: #c8dcf0;
    cursor: pointer;
    user-select: none;
    white-space: nowrap;
  }}
  .tbtn:hover {{ background: #142a49; border-color: #38bdf8; }}
  .tbtn.active-spoof {{ background: rgba(239,68,68,0.22); border-color: #ef4444; color: #fecaca; box-shadow: 0 0 12px rgba(239,68,68,0.25); }}
  .tbtn.active-jam {{ background: rgba(220,38,38,0.24); border-color: #f87171; color: #fee2e2; box-shadow: 0 0 12px rgba(239,68,68,0.25); }}
  .tbtn.active-noise {{ background: rgba(245,158,11,0.20); border-color: #f59e0b; color: #fde68a; box-shadow: 0 0 10px rgba(245,158,11,0.22); }}
  .tbtn.active-emcon {{ background: rgba(217,119,6,0.24); border-color: #fbbf24; color: #fef3c7; box-shadow: 0 0 10px rgba(245,158,11,0.22); }}
  .tbtn.active-pause {{ background: rgba(56,189,248,0.18); border-color: #38bdf8; color: #e0f2fe; }}
  .tbtn.btn-dl {{ background: rgba(16,185,129,0.14); border-color: #10b981; color: #6ee7b7; }}
  .tbtn.btn-dl:hover {{ background: rgba(16,185,129,0.24); }}
  .tbtn kbd {{
    font-size: 0.66rem;
    padding: 1px 4px;
    border-radius: 3px;
    background: rgba(255,255,255,0.08);
    margin-right: 4px;
  }}
  .ctrl-note {{
    font-family: var(--mono);
    font-size: 0.72rem;
    color: var(--muted);
    padding: 0 6px;
  }}

  /* Row 4: Gauge + 3x2 Fixed Cards */
  .hero-grid {{
    display: grid;
    grid-template-columns: 350px 1fr;
    gap: 12px;
    align-items: stretch;
  }}
  .gauge-card {{
    background: linear-gradient(180deg, #0d1c33 0%, #091425 100%);
    border: 1px solid var(--border);
    border-top: 3px solid var(--cyan);
    border-radius: 11px;
    padding: 10px 12px 6px 12px;
    height: 266px;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    overflow: hidden;
  }}
  .gauge-title {{
    font-family: var(--mono);
    font-size: 0.76rem;
    font-weight: 800;
    letter-spacing: 0.14em;
    color: #9ec5e8;
    margin-bottom: 2px;
  }}
  .gauge-zone {{
    font-family: var(--mono);
    font-size: 0.68rem;
    font-weight: 700;
    letter-spacing: 0.12em;
    margin-bottom: 2px;
  }}
  .metrics-grid {{
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    grid-template-rows: repeat(2, 127px);
    gap: 12px;
  }}
  .mcard {{
    background: linear-gradient(180deg, #0d1c33 0%, #091425 100%);
    border: 1px solid var(--border);
    border-top: 3px solid var(--cyan);
    border-radius: 10px;
    padding: 13px 15px;
    height: 127px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    overflow: hidden;
  }}
  .mcard.acc-green {{ border-top-color: #10b981; }}
  .mcard.acc-amber {{ border-top-color: #f59e0b; }}
  .mcard.acc-red {{ border-top-color: #ef4444; }}
  .mcard.acc-cyan {{ border-top-color: #38bdf8; }}
  .m-label {{
    font-family: var(--mono);
    font-size: 0.68rem;
    font-weight: 700;
    letter-spacing: 0.11em;
    color: #7ea0c4;
    text-transform: uppercase;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }}
  .m-val {{
    font-family: var(--mono);
    font-size: 1.62rem;
    font-weight: 800;
    color: #f1f5f9;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    line-height: 1.15;
  }}
  .m-val.coord {{
    font-size: 1.08rem;
    line-height: 1.38;
    white-space: normal;
  }}
  .m-unit {{
    font-size: 0.84rem;
    color: #93b4d8;
    font-weight: 600;
    margin-left: 3px;
  }}
  .m-sub {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 6px;
    font-family: var(--mono);
    font-size: 0.70rem;
    color: #8aa5c4;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
    overflow: hidden;
  }}
  .t-ok {{ color: #34d399; font-weight: 700; }}
  .t-warn {{ color: #fbbf24; font-weight: 700; }}
  .t-crit {{ color: #f87171; font-weight: 700; }}

  /* Section Panels */
  .panel {{
    background: var(--panel);
    border: 1px solid var(--border);
    border-top: 3px solid var(--cyan);
    border-radius: 11px;
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }}
  .panel-hdr {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
    padding: 8px 14px;
    background: #081222;
    border-bottom: 1px solid #172e4a;
    font-family: var(--mono);
  }}
  .panel-title {{
    font-size: 0.76rem;
    font-weight: 800;
    letter-spacing: 0.11em;
    color: #e2e8f0;
    text-transform: uppercase;
  }}
  .panel-meta {{
    display: flex;
    align-items: center;
    gap: 12px;
    font-size: 0.72rem;
    color: #8fb0d3;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }}
  .radar-wrap {{
    position: relative;
    width: 100%;
    height: 410px;
    background: #040b16;
  }}
  .charts-grid {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
  }}
  .chart-wrap {{
    position: relative;
    width: 100%;
    height: 270px;
    background: #060f1e;
  }}
  canvas {{
    display: block;
    width: 100%;
    height: 100%;
  }}
  .legend-inline {{
    display: flex;
    align-items: center;
    gap: 12px;
    font-size: 0.68rem;
    color: #cbd5e1;
    font-family: var(--mono);
  }}
  .leg-dot {{
    display: inline-block;
    width: 10px;
    height: 3px;
    border-radius: 2px;
    margin-right: 4px;
    vertical-align: middle;
  }}
  .leg-dot.dash {{
    border-top: 2px dashed #ef4444;
    background: transparent;
    height: 0;
  }}

  /* Hover tooltip for charts */
  .tt {{
    position: absolute;
    pointer-events: none;
    background: rgba(5, 12, 23, 0.94);
    border: 1px solid #2b507c;
    border-radius: 6px;
    padding: 6px 9px;
    font-family: var(--mono);
    font-size: 0.69rem;
    color: #e2e8f0;
    line-height: 1.45;
    display: none;
    z-index: 10;
    white-space: nowrap;
  }}

  /* Event Log */
  .log-box {{
    height: 154px;
    overflow-y: auto;
    background: #040912;
    padding: 6px 12px;
    font-family: var(--mono);
    font-size: 0.72rem;
    line-height: 1.45;
  }}
  .log-row {{
    display: grid;
    grid-template-columns: 150px 64px 1fr;
    gap: 8px;
    padding: 3px 0;
    border-bottom: 1px solid rgba(26, 51, 82, 0.45);
    align-items: baseline;
  }}
  .log-row:last-child {{ border-bottom: none; }}
  .log-ts {{ color: #6481a3; font-variant-numeric: tabular-nums; white-space: nowrap; }}
  .log-tag {{
    font-size: 0.64rem;
    font-weight: 800;
    text-align: center;
    padding: 1px 4px;
    border-radius: 3px;
    letter-spacing: 0.05em;
  }}
  .tag-CRIT {{ color: #fca5a5; background: rgba(239,68,68,0.22); }}
  .tag-WARN {{ color: #fcd34d; background: rgba(245,158,11,0.20); }}
  .tag-OK {{ color: #6ee7b7; background: rgba(16,185,129,0.18); }}
  .tag-EMCON {{ color: #fbbf24; background: rgba(217,119,6,0.28); }}
  .tag-SYS {{ color: #7dd3fc; background: rgba(56,189,248,0.18); }}
  .log-msg {{ color: #dbeafe; }}

  /* Subtle footer */
  .footer {{
    display: flex;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 8px;
    font-family: var(--mono);
    font-size: 0.70rem;
    color: #6481a3;
    padding: 4px 4px 0 4px;
  }}

  @media (max-width: 1080px) {{
    .hero-grid {{ grid-template-columns: 1fr; }}
    .metrics-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); grid-template-rows: repeat(3, 122px); }}
    .charts-grid {{ grid-template-columns: 1fr; }}
  }}
</style>
</head>
<body>
<div class="console">

  <!-- Row 1: Top Command Bar -->
  <div class="topbar">
    <div>
      <div class="brand-title">⚓ NAVSTRA NAVAL COMMAND CONSOLE</div>
      <div class="brand-sub">Cyber-Resilient Hybrid Navigation System • v3.0 CIC Display</div>
    </div>
    <div class="top-chips">
      <div id="chip-emcon" class="chip">📡 RF TX: STANDBY</div>
      <div id="chip-live" class="chip live-on">● LIVE • 0.5s</div>
      <div id="chip-clock" class="chip">T+00:00.0</div>
      <div id="chip-count" class="chip">SAMPLE #000</div>
      <div id="mode-badge" class="mode-pill mode-GPS"><span class="mode-dot"></span><span id="mode-text">GPS</span></div>
    </div>
  </div>

  <!-- Row 2: Alert Banner -->
  <div id="alert-banner" class="banner banner-ok">
    <span id="banner-main" class="banner-main">✔ ALL SYSTEMS NOMINAL — GNSS INTEGRITY VERIFIED</span>
    <span id="banner-detail" class="banner-detail">No active spoofing or jamming anomalies detected</span>
  </div>

  <!-- Row 3: Interactive Tactical Controls -->
  <div class="ctrl-bar" id="ctrl-bar">
    <div class="ctrl-group" id="ctrl-sim-btns">
      <button class="tbtn" id="btn-spoof" type="button"><kbd>S</kbd>Inject Spoofing</button>
      <button class="tbtn" id="btn-jam" type="button"><kbd>J</kbd>Inject Jamming</button>
      <button class="tbtn" id="btn-noise" type="button"><kbd>N</kbd>Inject Noisy GPS</button>
      <button class="tbtn" id="btn-emcon" type="button"><kbd>E</kbd>EMCON Stealth</button>
      <button class="tbtn" id="btn-pause" type="button"><kbd>Space</kbd>Pause</button>
      <button class="tbtn" id="btn-reset" type="button">↺ Reset</button>
    </div>
    <div class="ctrl-group">
      <span id="ctrl-note" class="ctrl-note">ZERO-BLINK 2 Hz ENGINE</span>
      <button class="tbtn btn-dl" id="btn-dl" type="button">⬇ Download Black-Box (.csv)</button>
    </div>
  </div>

  <!-- Row 4: Trust Score SVG Gauge + 3x2 Fixed Metric Cards -->
  <div class="hero-grid">
    <div class="gauge-card">
      <div class="gauge-title">NAVIGATION TRUST SCORE</div>
      <div id="gauge-zone" class="gauge-zone" style="color:#10b981;">HIGH INTEGRITY — NOMINAL</div>
      <svg id="gauge-svg" viewBox="0 0 320 206" width="100%" height="206" aria-label="Trust Score Gauge">
        <!-- Background zones (0-40 Red, 40-75 Amber, 75-100 Green) -->
        <path id="arc-red" fill="none" stroke="rgba(239,68,68,0.34)" stroke-width="22" stroke-linecap="butt" />
        <path id="arc-amb" fill="none" stroke="rgba(245,158,11,0.32)" stroke-width="22" stroke-linecap="butt" />
        <path id="arc-grn" fill="none" stroke="rgba(16,185,129,0.32)" stroke-width="22" stroke-linecap="butt" />
        <!-- Active filled value arc -->
        <path id="arc-val" fill="none" stroke="#10b981" stroke-width="14" stroke-linecap="round" />
        <!-- Threshold line at 40 -->
        <line id="thresh-40" stroke="#ff4d4f" stroke-width="3" />
        <!-- Tick labels -->
        <g id="gauge-ticks" font-family="Consolas, monospace" font-size="11" fill="#8fb0d3"></g>
        <!-- Center readout -->
        <text id="gauge-num" x="160" y="148" text-anchor="middle" font-family="Consolas, monospace" font-size="44" font-weight="800" fill="#f1f5f9">96.5</text>
        <text x="160" y="170" text-anchor="middle" font-family="Consolas, monospace" font-size="11" fill="#7ea0c4">OUT OF 100</text>
        <text id="gauge-delta" x="160" y="191" text-anchor="middle" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="#34d399">Δ +0.0</text>
      </svg>
    </div>

    <div class="metrics-grid">
      <div id="card-pos" class="mcard acc-green">
        <div class="m-label">Trusted Lat / Lon</div>
        <div id="val-pos" class="m-val coord">18.885000° N<br>72.750000° E</div>
        <div class="m-sub"><span id="sub-pos-l" class="t-ok">ΔRAW: 0.0 m</span><span id="sub-pos-r">WGS84</span></div>
      </div>

      <div id="card-k" class="mcard acc-green">
        <div class="m-label">Kalman Gain (K)</div>
        <div id="val-k" class="m-val">0.765</div>
        <div class="m-sub"><span id="sub-k-l" class="t-ok">HIGH WEIGHT</span><span id="sub-k-r">Δ +0.000</span></div>
      </div>

      <div id="card-p" class="mcard acc-green">
        <div class="m-label">Uncertainty Bubble (P)</div>
        <div class="m-val"><span id="val-p">4.60</span><span class="m-unit">m²</span></div>
        <div class="m-sub"><span id="sub-p-l" class="t-ok">TIGHT LOCK</span><span id="sub-p-r">1σ: 2.14 m</span></div>
      </div>

      <div id="card-baro" class="mcard acc-cyan">
        <div class="m-label">Baro Altitude (BaroAlt)</div>
        <div class="m-val"><span id="val-baro">2.50</span><span class="m-unit">m</span></div>
        <div class="m-sub"><span id="sub-baro-l" class="t-ok">GPS: 2.5 m</span><span id="sub-baro-r">Δ +0.0 m</span></div>
      </div>

      <div id="card-tta" class="mcard acc-cyan">
        <div class="m-label">Time-to-Alert</div>
        <div id="val-tta" class="m-val">—</div>
        <div class="m-sub"><span id="sub-tta-l">Trigger S or J</span><span id="sub-tta-r">Trust &lt; 40</span></div>
      </div>

      <div id="card-spcnt" class="mcard acc-cyan">
        <div class="m-label">Spoofing Events Detected</div>
        <div id="val-spcnt" class="m-val">0</div>
        <div class="m-sub"><span id="sub-spcnt-l" class="t-ok">MONITORING</span><span id="sub-spcnt-r">EDGE-TRIGGER</span></div>
      </div>
    </div>
  </div>

  <!-- Row 5: Full-Width HiDPI Dual-Path Tactical Radar Canvas -->
  <div class="panel">
    <div class="panel-hdr">
      <span class="panel-title">🛰️ Live Dual-Path Tactical Radar — Raw GPS vs. NAVSTRA Trusted</span>
      <div class="legend-inline">
        <span><span class="leg-dot dash"></span>Raw GPS</span>
        <span><span class="leg-dot" style="background:#00e5a0;"></span>NAVSTRA Trusted</span>
        <span><span class="leg-dot" style="background:#38bdf8;"></span>Bubble P</span>
        <span><span class="leg-dot" style="background:#fbbf24;"></span>Spoof Vector</span>
      </div>
      <div class="panel-meta">
        <span id="radar-delta" class="t-ok">DELTA: 0.0 m</span>
        <span id="radar-hdg">HDG: 045°</span>
        <span id="radar-trail">TRAIL: 0 pts</span>
      </div>
    </div>
    <div class="radar-wrap">
      <canvas id="radar-canvas"></canvas>
      <div id="radar-tt" class="tt"></div>
    </div>
  </div>

  <!-- Row 6: Side-by-Side 60 s HiDPI Technical Charts -->
  <div class="charts-grid">
    <div class="panel">
      <div class="panel-hdr">
        <span class="panel-title">📈 Kalman Filter Dynamics (60s)</span>
        <div class="legend-inline">
          <span><span class="leg-dot" style="background:#38bdf8;"></span>Kalman K</span>
          <span><span class="leg-dot" style="background:#fb923c;"></span>Bubble P (m²)</span>
        </div>
      </div>
      <div class="chart-wrap">
        <canvas id="kalman-canvas"></canvas>
        <div id="kalman-tt" class="tt"></div>
      </div>
    </div>

    <div class="panel">
      <div class="panel-hdr">
        <span class="panel-title">🌡️ Barometric Cross-Check (60s)</span>
        <div class="legend-inline">
          <span><span class="leg-dot" style="background:#00e5a0;"></span>BME280 Baro</span>
          <span><span class="leg-dot" style="background:#f87171;"></span>GPS Alt</span>
          <span id="baro-chip" class="t-ok">Δ 0.0 m</span>
        </div>
      </div>
      <div class="chart-wrap">
        <canvas id="baro-canvas"></canvas>
        <div id="baro-tt" class="tt"></div>
      </div>
    </div>
  </div>

  <!-- Row 7: Live Timestamped Event Log -->
  <div class="panel">
    <div class="panel-hdr">
      <span class="panel-title">📜 Live Tactical Event Log</span>
      <div class="panel-meta">
        <span id="log-count">0 events</span>
        <button class="tbtn" id="btn-clear-log" type="button" style="padding:2px 9px;font-size:0.68rem;">Clear Log</button>
      </div>
    </div>
    <div id="log-box" class="log-box"></div>
  </div>

  <div class="footer">
    <span id="foot-left">LINK: MOCK ENGINE (simulator.py parity • 500 ms)</span>
    <span id="foot-right">FLAGS: NONE | BLACK-BOX: 0 rows</span>
  </div>
</div>

<script>
(() => {{
  "use strict";
  const PAYLOAD = {data_json};
  const MODE_TYPE = PAYLOAD.mode_type; // "live_sim" or "snapshot"
  const EARTH_R = 6371000.0;
  const MAX_HISTORY = 240;
  const MAX_BLACKBOX = 50000;
  const MAX_EVENTS = 80;

  // Helpers
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}}[c]));
  const fmtElapsed = (ms) => {{
    const s = Math.max(0, ms) / 1000.0;
    const m = Math.floor(s / 60);
    const rem = s % 60;
    return `T+${{String(m).padStart(2,"0")}}:${{rem.toFixed(1).padStart(4,"0")}}`;
  }};
  const nowWall = () => new Date().toTimeString().slice(0, 8);
  const toLatDeg = (n) => (n / EARTH_R) * (180 / Math.PI);
  const toLonDeg = (e, refLat) => (e / (EARTH_R * Math.max(Math.cos(refLat * Math.PI / 180), 1e-6))) * (180 / Math.PI);
  const latlonToLocal = (lat, lon, refLat, refLon) => {{
    const c = Math.max(Math.cos(refLat * Math.PI / 180), 1e-6);
    return [
      ((lon - refLon) * Math.PI / 180) * EARTH_R * c,
      ((lat - refLat) * Math.PI / 180) * EARTH_R
    ];
  }};
  const haversine = (lat1, lon1, lat2, lon2) => {{
    const r = Math.PI / 180;
    const p1 = lat1 * r, p2 = lat2 * r;
    const dp = (lat2 - lat1) * r, dl = (lon2 - lon1) * r;
    const a = Math.sin(dp/2)**2 + Math.cos(p1)*Math.cos(p2)*Math.sin(dl/2)**2;
    return 2 * EARTH_R * Math.asin(Math.min(1, Math.sqrt(a)));
  }};
  const randn = () => {{
    let u = 0, v = 0;
    while (u === 0) u = Math.random();
    while (v === 0) v = Math.random();
    return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v);
  }};

  // -------------------------------------------------------------------------
  // State
  // -------------------------------------------------------------------------
  const cfg = PAYLOAD.sim_config;
  let history = (PAYLOAD.history || []).slice(-MAX_HISTORY);
  let blackbox = (PAYLOAD.blackbox || []).slice();
  let events = (PAYLOAD.events || []).slice();
  let running = true;
  let flags = {{
    spoof: !!PAYLOAD.flags.spoof,
    jam: !!PAYLOAD.flags.jam,
    noise: !!PAYLOAD.flags.noise,
    emcon: !!PAYLOAD.flags.emcon,
  }};
  let lastAlert = PAYLOAD.last_alert || "NONE";
  let lastResidual = PAYLOAD.last_residual_m || 0.0;
  let lastAltDiff = PAYLOAD.last_alt_diff_m || 0.0;
  let lastLoggedMode = history.length ? history[history.length - 1].Mode : "GPS";
  let lastAlertState = "NONE";
  let prevSpoofDetected = !!PAYLOAD.prev_spoof_detected;
  let spoofEventCount = PAYLOAD.spoof_event_count || 0;
  let timeToAlertS = PAYLOAD.time_to_alert_s ?? null;
  let attackInjectMs = PAYLOAD.attack_inject_ms ?? null;
  let sweepAngle = 0;

  // Physics state matching simulator.py exactly
  const phys = {{
    tick: PAYLOAD.phys.tick,
    time_ms: PAYLOAD.phys.time_ms,
    true_lat: PAYLOAD.phys.true_lat,
    true_lon: PAYLOAD.phys.true_lon,
    trusted_lat: PAYLOAD.phys.trusted_lat,
    trusted_lon: PAYLOAD.phys.trusted_lon,
    heading_deg: PAYLOAD.phys.heading_deg,
    dr_bn: PAYLOAD.phys.dr_bn,
    dr_be: PAYLOAD.phys.dr_be,
    p_cov: PAYLOAD.phys.p_cov,
    k_gain: PAYLOAD.phys.k_gain,
    trust: PAYLOAD.phys.trust,
    mode: PAYLOAD.phys.mode,
  }};

  function logEvent(level, tag, msg, timeMs) {{
    const tMs = timeMs != null ? timeMs : (history.length ? history[history.length - 1].Time_ms : 0);
    events.unshift({{ wall_ts: nowWall(), mission_ts: fmtElapsed(tMs), level, tag, msg }});
    if (events.length > MAX_EVENTS) events.length = MAX_EVENTS;
    renderLog();
  }}

  function modeHysteresis(curMode, t) {{
    if (curMode === "GPS") return t < 35 ? "DEAD RECKON" : (t < 72 ? "HYBRID" : "GPS");
    if (curMode === "HYBRID") return t >= 80 ? "GPS" : (t < 35 ? "DEAD RECKON" : "HYBRID");
    return t >= 80 ? "GPS" : (t >= 42 ? "HYBRID" : "DEAD RECKON");
  }}

  function simStep() {{
    phys.tick += 1;
    phys.time_ms = Math.round(phys.tick * cfg.dt_s * 1000);
    const tSec = phys.time_ms / 1000.0;

    phys.heading_deg = (cfg.heading_deg + 10.0 * Math.sin(tSec / 25.0) + 360.0) % 360.0;
    const hRad = phys.heading_deg * Math.PI / 180;
    const dist = cfg.speed_mps * cfg.dt_s;
    const dn = dist * Math.cos(hRad);
    const de = dist * Math.sin(hRad);

    phys.true_lat += toLatDeg(dn);
    phys.true_lon += toLonDeg(de, phys.true_lat);

    const baroAlt = cfg.baro_base_alt_m + 0.35 * Math.sin(tSec * 1.1) + randn() * 0.12;

    if (phys.mode === "DEAD RECKON") {{
      phys.dr_bn = Math.max(-0.25, Math.min(0.25, phys.dr_bn + randn() * 0.015));
      phys.dr_be = Math.max(-0.25, Math.min(0.25, phys.dr_be + randn() * 0.015));
    }} else {{
      phys.dr_bn *= 0.7;
      phys.dr_be *= 0.7;
    }}
    const drLat = phys.trusted_lat + toLatDeg(dn + phys.dr_bn * cfg.dt_s);
    const drLon = phys.trusted_lon + toLonDeg(de + phys.dr_be * cfg.dt_s, drLat);

    let rawLat = null, rawLon = null, gpsAlt = null;
    let resM = NaN, altDiffM = NaN;

    if (flags.jam) {{
      phys.trust += 0.50 * (0.0 - phys.trust);
      phys.k_gain = 0.0;
      phys.p_cov = Math.min(500.0, phys.p_cov + 6.5);
      phys.trusted_lat = drLat;
      phys.trusted_lon = drLon;
      lastAlert = "JAMMING: GPS SIGNAL LOSS — DEAD RECKONING ACTIVE";
    }} else {{
      const xySig = flags.noise ? 28.0 : 1.6;
      const altSig = flags.noise ? 7.5 : 0.6;
      let errN = randn() * xySig;
      let errE = randn() * xySig;
      let errAlt = randn() * altSig;
      if (flags.spoof) {{
        const jc = cfg.spoof_jump_m / Math.SQRT2;
        errN += jc;
        errE += jc;
        errAlt += cfg.spoof_alt_spike_m + (-8.0 + Math.random() * 20.0);
      }}
      rawLat = phys.true_lat + toLatDeg(errN);
      rawLon = phys.true_lon + toLonDeg(errE, phys.true_lat);
      gpsAlt = baroAlt + errAlt;

      resM = haversine(drLat, drLon, rawLat, rawLon);
      altDiffM = Math.abs(gpsAlt - baroAlt);
      const isSpoof = resM > 120.0 || altDiffM > 40.0;

      if (isSpoof) {{
        const tgt = Math.max(2.0, 14.0 - Math.min(12.0, altDiffM / 20.0));
        phys.trust += 0.58 * (tgt - phys.trust);
        phys.k_gain = 0.0;
        phys.p_cov = Math.min(500.0, phys.p_cov + 5.0);
        phys.trusted_lat = drLat;
        phys.trusted_lon = drLon;
        lastAlert = `SPOOF DETECTED: ${{Math.round(resM)}} m jump | ΔAlt ${{altDiffM.toFixed(1)}} m — FIX REJECTED`;
      }} else {{
        const posPen = Math.min(40.0, Math.max(0.0, (resM - 4.0) * 0.72));
        const altPen = Math.min(15.0, Math.max(0.0, (altDiffM - 1.5) * 0.75));
        let tgt, rEff, qEff;
        if (flags.noise) {{
          tgt = Math.max(44.0, Math.min(68.0, 92.0 - posPen - altPen - 24.0));
          rEff = Math.max(6.0, 110.0 + resM * resM * 0.12);
          qEff = 9.0;
          lastAlert = `NOISE DEGRADATION: GPS jitter ±${{resM.toFixed(1)}} m — HYBRID FUSION`;
        }} else {{
          tgt = Math.max(84.0, Math.min(99.0, 98.5 - posPen * 0.5 - altPen * 0.5));
          rEff = 6.0 + resM * resM * 0.05;
          qEff = 15.0;
          lastAlert = "NONE";
        }}
        const alpha = tgt < phys.trust ? 0.45 : 0.22;
        phys.trust += alpha * (tgt - phys.trust);
        const pPred = phys.p_cov + qEff;
        phys.k_gain = Math.max(0, Math.min(1, pPred / (pPred + rEff)));
        phys.p_cov = Math.max(2.5, Math.min(500.0, (1.0 - phys.k_gain) * pPred));
        phys.trusted_lat = drLat + phys.k_gain * (rawLat - drLat);
        phys.trusted_lon = drLon + phys.k_gain * (rawLon - drLon);
      }}
    }}

    phys.trust = Math.max(0, Math.min(100, phys.trust));
    phys.mode = modeHysteresis(phys.mode, phys.trust);
    lastResidual = Number.isNaN(resM) ? 0.0 : Number(resM.toFixed(2));
    lastAltDiff = Number.isNaN(altDiffM) ? 0.0 : Number(altDiffM.toFixed(2));

    const rec = {{
      Time_ms: phys.time_ms,
      Mode: phys.mode,
      TrustScore: Number(phys.trust.toFixed(1)),
      Raw_Lat: rawLat !== null ? Number(rawLat.toFixed(6)) : null,
      Raw_Lon: rawLon !== null ? Number(rawLon.toFixed(6)) : null,
      Trusted_Lat: Number(phys.trusted_lat.toFixed(6)),
      Trusted_Lon: Number(phys.trusted_lon.toFixed(6)),
      GPS_Alt: gpsAlt !== null ? Number(gpsAlt.toFixed(2)) : null,
      Baro_Alt: Number(baroAlt.toFixed(2)),
      Kalman_Gain: Number(phys.k_gain.toFixed(3)),
      Bubble_P: Number(phys.p_cov.toFixed(2)),
    }};

    history.push(rec);
    if (history.length > MAX_HISTORY) history.shift();

    // Black-Box row
    blackbox.push({{
      ...rec,
      Source: "SIM",
      Alert: lastAlert,
      Residual_m: lastResidual,
      Alt_Diff_m: lastAltDiff,
      Spoof_Flag: flags.spoof ? 1 : 0,
      Jam_Flag: flags.jam ? 1 : 0,
      Noise_Flag: flags.noise ? 1 : 0,
      EMCON: flags.emcon ? 1 : 0,
    }});
    if (blackbox.length > MAX_BLACKBOX) blackbox.shift();

    // Mode change log
    if (rec.Mode !== lastLoggedMode) {{
      const lvl = rec.Mode === "GPS" ? "OK" : (rec.Mode === "HYBRID" ? "WARN" : "CRIT");
      logEvent(lvl, "MODE", `${{lastLoggedMode}} → ${{rec.Mode}} (Trust ${{rec.TrustScore.toFixed(1)}})`, rec.Time_ms);
      lastLoggedMode = rec.Mode;
    }}

    // Alert transition log
    const curA = lastAlert.startsWith("SPOOF") ? "SPOOF" : (lastAlert.startsWith("JAMMING") ? "JAM" : (lastAlert.startsWith("NOISE") ? "NOISE" : "NONE"));
    if (curA !== lastAlertState) {{
      if (curA === "SPOOF") logEvent("CRIT", "ALERT", `SPOOF DETECTED (${{Math.round(lastResidual)}} m jump | ΔAlt ${{lastAltDiff.toFixed(1)}} m)`, rec.Time_ms);
      else if (curA === "JAM") logEvent("CRIT", "ALERT", "GPS SIGNAL LOST — Dead Reckoning engaged", rec.Time_ms);
      else if (curA === "NOISE") logEvent("WARN", "ALERT", "High GPS multipath noise — Dynamic R elevated", rec.Time_ms);
      else logEvent("OK", "CLEAR", "GNSS anomaly cleared — signal integrity returning", rec.Time_ms);
      lastAlertState = curA;
    }}

    // Edge-triggered Spoof Counter
    const isSpoofNow = curA === "SPOOF";
    if (isSpoofNow && !prevSpoofDetected) spoofEventCount += 1;
    prevSpoofDetected = isSpoofNow;

    // Time-to-Alert
    if (rec.TrustScore < 40.0 && attackInjectMs !== null) {{
      timeToAlertS = Number(Math.max(0, (rec.Time_ms - attackInjectMs) / 1000.0).toFixed(2));
      logEvent("CRIT", "TTA", `Time-to-Alert measured: ${{timeToAlertS.toFixed(2)}} s`, rec.Time_ms);
      attackInjectMs = null;
    }}
  }}

  // -------------------------------------------------------------------------
  // SVG Gauge Geometry
  // -------------------------------------------------------------------------
  const polar = (cx, cy, r, deg) => {{
    const rad = (deg * Math.PI) / 180;
    return [cx + r * Math.cos(rad), cy + r * Math.sin(rad)];
  }};
  const arcPath = (cx, cy, r, valStart, valEnd) => {{
    const a0 = 180 + (valStart / 100) * 180;
    const a1 = 180 + (valEnd / 100) * 180;
    const [x0, y0] = polar(cx, cy, r, a0);
    const [x1, y1] = polar(cx, cy, r, a1);
    const large = (a1 - a0) > 180 ? 1 : 0;
    return `M ${{x0.toFixed(2)}} ${{y0.toFixed(2)}} A ${{r}} ${{r}} 0 ${{large}} 1 ${{x1.toFixed(2)}} ${{y1.toFixed(2)}}`;
  }};
  function initGauge() {{
    $("arc-red").setAttribute("d", arcPath(160, 162, 118, 0, 40));
    $("arc-amb").setAttribute("d", arcPath(160, 162, 118, 40, 75));
    $("arc-grn").setAttribute("d", arcPath(160, 162, 118, 75, 100));
    const [tx1, ty1] = polar(160, 162, 102, 180 + 0.4 * 180);
    const [tx2, ty2] = polar(160, 162, 134, 180 + 0.4 * 180);
    const th = $("thresh-40");
    th.setAttribute("x1", tx1); th.setAttribute("y1", ty1);
    th.setAttribute("x2", tx2); th.setAttribute("y2", ty2);
    const g = $("gauge-ticks");
    g.innerHTML = "";
    [0, 20, 40, 60, 75, 100].forEach((v) => {{
      const [x, y] = polar(160, 162, 141, 180 + (v / 100) * 180);
      const t = document.createElementNS("http://www.w3.org/2000/svg", "text");
      t.setAttribute("x", x.toFixed(1));
      t.setAttribute("y", (y + 4).toFixed(1));
      t.setAttribute("text-anchor", "middle");
      t.textContent = v;
      g.appendChild(t);
    }});
  }}

  // -------------------------------------------------------------------------
  // HiDPI Canvas Utility
  // -------------------------------------------------------------------------
  function fitCanvas(canvas) {{
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const rect = canvas.getBoundingClientRect();
    const w = Math.max(10, Math.round(rect.width));
    const h = Math.max(10, Math.round(rect.height));
    if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {{
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
    }}
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    return {{ ctx, w, h }};
  }}

  // -------------------------------------------------------------------------
  // Render DOM Cards & Gauge (zero layout shift!)
  // -------------------------------------------------------------------------
  function renderDOM() {{
    const n = history.length;
    if (!n) return;
    const rec = history[n - 1];
    const prev = n > 1 ? history[n - 2] : rec;
    const trust = rec.TrustScore;
    const dTrust = trust - prev.TrustScore;

    // Top chips
    const emconChip = $("chip-emcon");
    if (flags.emcon) {{
      emconChip.textContent = "🔇 EMCON: SILENT (RF/Wi-Fi OFF)";
      emconChip.className = "chip emcon-on";
    }} else {{
      emconChip.textContent = "📡 RF TX: STANDBY";
      emconChip.className = "chip";
    }}
    const liveChip = $("chip-live");
    if (MODE_TYPE === "snapshot") {{
      liveChip.textContent = PAYLOAD.connected ? `● ESP32 • ${{PAYLOAD.port}}` : "○ ESP32 DISCONNECTED";
      liveChip.className = PAYLOAD.connected ? "chip live-on" : "chip live-off";
    }} else {{
      liveChip.textContent = running ? "● LIVE • 0.5s" : "❚❚ PAUSED";
      liveChip.className = running ? "chip live-on" : "chip live-off";
    }}
    $("chip-clock").textContent = fmtElapsed(rec.Time_ms);
    $("chip-count").textContent = `SAMPLE #${{String(blackbox.length).padStart(3, "0")}}`;

    const badge = $("mode-badge");
    badge.className = "mode-pill " + (rec.Mode === "GPS" ? "mode-GPS" : (rec.Mode === "HYBRID" ? "mode-HYBRID" : "mode-DEAD"));
    $("mode-text").textContent = rec.Mode;

    // Alert Banner
    const banner = $("alert-banner");
    if (trust < 40) {{
      banner.className = "banner banner-crit";
      $("banner-main").textContent = "!! SPOOF / JAM DETECTED !!";
      $("banner-detail").textContent = lastAlert !== "NONE" ? lastAlert : "LOW TRUST SCORE — DEAD RECKONING ENGAGED";
    }} else if (trust < 75) {{
      banner.className = "banner banner-warn";
      $("banner-main").textContent = "▲ CAUTION: GNSS INTEGRITY DEGRADED";
      $("banner-detail").textContent = lastAlert !== "NONE" ? lastAlert : "HYBRID SENSOR FUSION ACTIVE";
    }} else {{
      banner.className = "banner banner-ok";
      $("banner-main").textContent = "✔ ALL SYSTEMS NOMINAL — GNSS INTEGRITY VERIFIED";
      $("banner-detail").textContent = "No active spoofing or jamming anomalies detected";
    }}

    // Buttons active state
    $("btn-spoof").className = "tbtn" + (flags.spoof ? " active-spoof" : "");
    $("btn-jam").className = "tbtn" + (flags.jam ? " active-jam" : "");
    $("btn-noise").className = "tbtn" + (flags.noise ? " active-noise" : "");
    $("btn-emcon").className = "tbtn" + (flags.emcon ? " active-emcon" : "");
    $("btn-pause").className = "tbtn" + (!running ? " active-pause" : "");
    $("btn-pause").innerHTML = running ? "<kbd>Space</kbd>Pause" : "<kbd>Space</kbd>Resume";

    // Gauge
    const gColor = trust < 40 ? "#ef4444" : (trust < 75 ? "#f59e0b" : "#10b981");
    const gZone = trust < 40 ? "CRITICAL — UNTRUSTED GNSS" : (trust < 75 ? "DEGRADED — HYBRID FUSION" : "HIGH INTEGRITY — NOMINAL");
    $("arc-val").setAttribute("d", arcPath(160, 162, 118, 0, Math.max(0.5, trust)));
    $("arc-val").setAttribute("stroke", gColor);
    $("gauge-zone").textContent = gZone;
    $("gauge-zone").style.color = gColor;
    $("gauge-num").textContent = trust.toFixed(1);
    const gd = $("gauge-delta");
    gd.textContent = `Δ ${{dTrust >= 0 ? "+" : ""}}${{dTrust.toFixed(1)}}`;
    gd.setAttribute("fill", dTrust > 0.05 ? "#34d399" : (dTrust < -0.05 ? "#f87171" : "#8fb0d3"));

    // Card 1: Trusted Lat / Lon
    $("val-pos").innerHTML = `${{rec.Trusted_Lat.toFixed(6)}}° N<br>${{rec.Trusted_Lon.toFixed(6)}}° E`;
    if (rec.Raw_Lat === null) {{
      $("card-pos").className = "mcard acc-red";
      $("sub-pos-l").className = "t-crit"; $("sub-pos-l").textContent = "RAW: SIGNAL LOST";
      $("sub-pos-r").textContent = "DR HOLD";
    }} else if (lastResidual > 120) {{
      $("card-pos").className = "mcard acc-red";
      $("sub-pos-l").className = "t-crit"; $("sub-pos-l").textContent = `ΔRAW: ${{Math.round(lastResidual).toLocaleString()}} m`;
      $("sub-pos-r").textContent = "REJECTED";
    }} else if (flags.noise || rec.Mode === "HYBRID") {{
      $("card-pos").className = "mcard acc-amber";
      $("sub-pos-l").className = "t-warn"; $("sub-pos-l").textContent = `ΔRAW: ${{lastResidual.toFixed(1)}} m`;
      $("sub-pos-r").textContent = "FILTERED";
    }} else {{
      $("card-pos").className = "mcard acc-green";
      $("sub-pos-l").className = "t-ok"; $("sub-pos-l").textContent = `ΔRAW: ${{lastResidual.toFixed(1)}} m`;
      $("sub-pos-r").textContent = "WGS84";
    }}

    // Card 2: Kalman Gain
    const dk = rec.Kalman_Gain - prev.Kalman_Gain;
    $("val-k").textContent = rec.Kalman_Gain.toFixed(3);
    $("sub-k-r").textContent = `Δ ${{dk >= 0 ? "+" : ""}}${{dk.toFixed(3)}}`;
    if (rec.Kalman_Gain === 0) {{
      $("card-k").className = "mcard acc-red";
      $("sub-k-l").className = "t-crit"; $("sub-k-l").textContent = "GATED (0.000)";
    }} else if (rec.Kalman_Gain < 0.45) {{
      $("card-k").className = "mcard acc-amber";
      $("sub-k-l").className = "t-warn"; $("sub-k-l").textContent = "LOW WEIGHT";
    }} else {{
      $("card-k").className = "mcard acc-green";
      $("sub-k-l").className = "t-ok"; $("sub-k-l").textContent = "HIGH WEIGHT";
    }}

    // Card 3: Bubble P
    const br = Math.sqrt(Math.max(0, rec.Bubble_P));
    $("val-p").textContent = rec.Bubble_P.toFixed(2);
    $("sub-p-r").textContent = `1σ: ${{br.toFixed(2)}} m`;
    if (rec.Bubble_P >= 45) {{
      $("card-p").className = "mcard acc-red";
      $("sub-p-l").className = "t-crit"; $("sub-p-l").textContent = "EXPANDING DRIFT";
    }} else if (rec.Bubble_P >= 12) {{
      $("card-p").className = "mcard acc-amber";
      $("sub-p-l").className = "t-warn"; $("sub-p-l").textContent = "ELEVATED";
    }} else {{
      $("card-p").className = "mcard acc-green";
      $("sub-p-l").className = "t-ok"; $("sub-p-l").textContent = "TIGHT LOCK";
    }}

    // Card 4: Baro Alt
    $("val-baro").textContent = rec.Baro_Alt.toFixed(2);
    if (rec.GPS_Alt === null) {{
      $("card-baro").className = "mcard acc-cyan";
      $("sub-baro-l").className = "t-crit"; $("sub-baro-l").textContent = "GPS ALT: LOST";
      $("sub-baro-r").textContent = "BARO REF";
      $("baro-chip").className = "t-crit"; $("baro-chip").textContent = "GPS LOST";
    }} else {{
      const ad = rec.GPS_Alt - rec.Baro_Alt;
      $("sub-baro-r").textContent = `Δ ${{ad >= 0 ? "+" : ""}}${{ad.toFixed(1)}} m`;
      $("baro-chip").textContent = `Δ ${{Math.abs(ad).toFixed(1)}} m`;
      if (Math.abs(ad) > 40) {{
        $("card-baro").className = "mcard acc-red";
        $("sub-baro-l").className = "t-crit"; $("sub-baro-l").textContent = `GPS: ${{rec.GPS_Alt.toFixed(1)}} m`;
        $("baro-chip").className = "t-crit";
      }} else if (Math.abs(ad) > 8) {{
        $("card-baro").className = "mcard acc-amber";
        $("sub-baro-l").className = "t-warn"; $("sub-baro-l").textContent = `GPS: ${{rec.GPS_Alt.toFixed(1)}} m`;
        $("baro-chip").className = "t-warn";
      }} else {{
        $("card-baro").className = "mcard acc-cyan";
        $("sub-baro-l").className = "t-ok"; $("sub-baro-l").textContent = `GPS: ${{rec.GPS_Alt.toFixed(1)}} m`;
        $("baro-chip").className = "t-ok";
      }}
    }}

    // Card 5: Time-to-Alert
    if (timeToAlertS !== null) {{
      $("val-tta").textContent = `${{timeToAlertS.toFixed(2)}} s`;
      $("card-tta").className = timeToAlertS > 1.5 ? "mcard acc-amber" : "mcard acc-green";
      $("sub-tta-l").className = "t-ok"; $("sub-tta-l").textContent = "LAST DETECTION";
    }} else if (attackInjectMs !== null) {{
      $("val-tta").textContent = "MEASURING";
      $("card-tta").className = "mcard acc-amber";
      $("sub-tta-l").className = "t-warn"; $("sub-tta-l").textContent = "AWAITING TRUST<40";
    }} else {{
      $("val-tta").textContent = "—";
      $("card-tta").className = "mcard acc-cyan";
      $("sub-tta-l").className = ""; $("sub-tta-l").textContent = "Trigger S or J";
    }}

    // Card 6: Spoofing Events Detected
    $("val-spcnt").textContent = String(spoofEventCount);
    $("card-spcnt").className = spoofEventCount > 0 ? "mcard acc-red" : "mcard acc-cyan";
    $("sub-spcnt-l").className = spoofEventCount > 0 ? "t-crit" : "t-ok";
    $("sub-spcnt-l").textContent = spoofEventCount > 0 ? "ANOMALIES LOGGED" : "MONITORING";

    // Radar header chips
    const rd = $("radar-delta");
    if (rec.Raw_Lat === null) {{ rd.className = "t-crit"; rd.textContent = "RAW GPS: LOST"; }}
    else if (lastResidual > 120) {{ rd.className = "t-crit"; rd.textContent = `SPOOF: ${{Math.round(lastResidual).toLocaleString()}} m`; }}
    else if (flags.noise) {{ rd.className = "t-warn"; rd.textContent = `JITTER: ${{lastResidual.toFixed(1)}} m`; }}
    else {{ rd.className = "t-ok"; rd.textContent = `DELTA: ${{lastResidual.toFixed(1)}} m`; }}
    $("radar-hdg").textContent = `HDG: ${{String(Math.round(phys.heading_deg)).padStart(3, "0")}}°`;
    $("radar-trail").textContent = `TRAIL: ${{Math.min(history.length, 100)}} pts`;

    // Footer
    const af = [];
    if (flags.spoof) af.push("SPOOF(S)");
    if (flags.jam) af.push("JAM(J)");
    if (flags.noise) af.push("NOISE(N)");
    if (flags.emcon) af.push("EMCON");
    $("foot-left").textContent = MODE_TYPE === "snapshot"
      ? `LINK: ESP32-S3 (${{PAYLOAD.port || "UNCONNECTED"}} @ ${{PAYLOAD.baudrate || 115200}}) | TIME_MS: ${{rec.Time_ms}}`
      : `LINK: MOCK ENGINE (simulator.py parity • 500 ms) | TIME_MS: ${{rec.Time_ms}}`;
    $("foot-right").textContent = `FLAGS: ${{af.length ? af.join(" | ") : "NONE"}} | BLACK-BOX: ${{blackbox.length}} rows`;
  }}

  function renderLog() {{
    $("log-count").textContent = `${{events.length}} events`;
    const box = $("log-box");
    if (!events.length) {{
      box.innerHTML = `<div class="log-ts" style="padding:8px 0;">No events logged yet.</div>`;
      return;
    }}
    box.innerHTML = events.map((ev) =>
      `<div class="log-row">` +
      `<span class="log-ts">[${{esc(ev.wall_ts)}} | ${{esc(ev.mission_ts)}}]</span>` +
      `<span class="log-tag tag-${{esc(ev.level)}}">${{esc(ev.tag)}}</span>` +
      `<span class="log-msg">${{esc(ev.msg)}}</span>` +
      `</div>`
    ).join("");
  }}

  // -------------------------------------------------------------------------
  // HiDPI Canvas 1: Live Dual-Path Tactical Radar Map
  // -------------------------------------------------------------------------
  function drawRadar() {{
    const canvas = $("radar-canvas");
    const {{ ctx, w, h }} = fitCanvas(canvas);
    ctx.clearRect(0, 0, w, h);

    // Subtle deep naval background
    const bg = ctx.createRadialGradient(w/2, h/2, 20, w/2, h/2, Math.max(w, h)*0.65);
    bg.addColorStop(0, "#08192e");
    bg.addColorStop(1, "#040b16");
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, w, h);

    if (!history.length) return;
    const trail = history.slice(-100);
    const cur = trail[trail.length - 1];
    const refLat = cfg.start_lat, refLon = cfg.start_lon;

    const [curE, curN] = latlonToLocal(cur.Trusted_Lat, cur.Trusted_Lon, refLat, refLon);
    let maxDist = 110;
    const trPts = [];
    const rawPts = [];
    for (const r of trail) {{
      const [te, tn] = latlonToLocal(r.Trusted_Lat, r.Trusted_Lon, refLat, refLon);
      trPts.push([te, tn]);
      maxDist = Math.max(maxDist, Math.hypot(te - curE, tn - curN));
      if (r.Raw_Lat !== null && r.Raw_Lon !== null) {{
        const [re, rn] = latlonToLocal(r.Raw_Lat, r.Raw_Lon, refLat, refLon);
        rawPts.push([re, rn]);
        maxDist = Math.max(maxDist, Math.hypot(re - curE, rn - curN));
      }} else {{
        rawPts.push(null);
      }}
    }}

    // Nice auto-scaled radar rings
    let ringStep = 50, nRings = 3;
    if (maxDist >= 2800) {{ ringStep = 2000; nRings = 3; }}
    else if (maxDist >= 1100) {{ ringStep = 1000; nRings = 3; }}
    else if (maxDist >= 320) {{ ringStep = 250; nRings = 4; }}
    else if (maxDist >= 140) {{ ringStep = 100; nRings = 4; }}
    const outerM = ringStep * nRings;
    const cx = w / 2, cy = h / 2;
    const outerPx = Math.min(w, h) * 0.42;
    const scale = outerPx / outerM; // px per meter
    const toXY = (e, n) => [cx + (e - curE) * scale, cy - (n - curN) * scale];

    // Background square grid
    ctx.strokeStyle = "rgba(30, 60, 96, 0.25)";
    ctx.lineWidth = 1;
    for (let x = cx % 48; x < w; x += 48) {{ ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h); ctx.stroke(); }}
    for (let y = cy % 48; y < h; y += 48) {{ ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke(); }}

    // Subtle rotating radar sweep cone (live sim only)
    if (MODE_TYPE === "live_sim" && running) {{
      sweepAngle = (sweepAngle + 0.032) % (Math.PI * 2);
    }}
    ctx.save();
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.arc(cx, cy, outerPx, sweepAngle - 0.36, sweepAngle);
    ctx.closePath();
    const sw = ctx.createRadialGradient(cx, cy, 4, cx, cy, outerPx);
    sw.addColorStop(0, "rgba(0, 229, 160, 0.14)");
    sw.addColorStop(1, "rgba(0, 229, 160, 0.015)");
    ctx.fillStyle = sw;
    ctx.fill();
    ctx.restore();

    // Concentric range rings
    ctx.font = "10px Consolas, monospace";
    for (let k = 1; k <= nRings; k++) {{
      const rPx = (ringStep * k) * scale;
      ctx.beginPath();
      ctx.arc(cx, cy, rPx, 0, Math.PI * 2);
      ctx.strokeStyle = k === nRings ? "rgba(56, 189, 248, 0.34)" : "rgba(56, 189, 248, 0.18)";
      ctx.setLineDash(k === nRings ? [] : [3, 5]);
      ctx.lineWidth = 1;
      ctx.stroke();
      ctx.setLineDash([]);
      const lbl = ringStep * k >= 1000 ? `${{(ringStep * k / 1000).toFixed(0)}} km` : `${{Math.round(ringStep * k)}} m`;
      ctx.fillStyle = "rgba(125, 211, 252, 0.72)";
      ctx.fillText(lbl, cx + rPx * 0.707 + 4, cy - rPx * 0.707 - 3);
    }}

    // Compass crosshairs
    ctx.strokeStyle = "rgba(56, 189, 248, 0.16)";
    ctx.beginPath();
    ctx.moveTo(cx - outerPx, cy); ctx.lineTo(cx + outerPx, cy);
    ctx.moveTo(cx, cy - outerPx); ctx.lineTo(cx, cy + outerPx);
    ctx.stroke();
    ctx.fillStyle = "#7ea0c4";
    ctx.textAlign = "center";
    ctx.fillText("N 000°", cx, cy - outerPx - 8);
    ctx.fillText("S 180°", cx, cy + outerPx + 15);
    ctx.textAlign = "left";
    ctx.fillText("E 090°", cx + outerPx + 8, cy + 4);
    ctx.textAlign = "right";
    ctx.fillText("W 270°", cx - outerPx - 8, cy + 4);
    ctx.textAlign = "left";

    // Raw GPS Path (Red DASHED line — breaks on null during jam)
    ctx.beginPath();
    let started = false;
    for (const p of rawPts) {{
      if (p === null) {{ started = false; continue; }}
      const [px, py] = toXY(p[0], p[1]);
      if (!started) {{ ctx.moveTo(px, py); started = true; }}
      else ctx.lineTo(px, py);
    }}
    ctx.strokeStyle = "#ef4444";
    ctx.lineWidth = 2.1;
    ctx.setLineDash([6, 5]);
    ctx.stroke();
    ctx.setLineDash([]);

    // Small red X markers on raw GPS points
    ctx.strokeStyle = "rgba(248, 113, 113, 0.72)";
    ctx.lineWidth = 1.2;
    for (let i = 0; i < rawPts.length; i += 2) {{
      const p = rawPts[i];
      if (!p) continue;
      const [px, py] = toXY(p[0], p[1]);
      ctx.beginPath();
      ctx.moveTo(px - 2.5, py - 2.5); ctx.lineTo(px + 2.5, py + 2.5);
      ctx.moveTo(px + 2.5, py - 2.5); ctx.lineTo(px - 2.5, py + 2.5);
      ctx.stroke();
    }}

    // NAVSTRA Trusted Path (Bright Green/Cyan solid glowing line)
    if (trPts.length > 1) {{
      ctx.beginPath();
      trPts.forEach((p, idx) => {{
        const [px, py] = toXY(p[0], p[1]);
        if (idx === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
      }});
      ctx.strokeStyle = "rgba(0, 229, 160, 0.28)";
      ctx.lineWidth = 7.5;
      ctx.stroke();
      ctx.strokeStyle = "#00e5a0";
      ctx.lineWidth = 3.2;
      ctx.stroke();
    }}

    // Dynamic Uncertainty Bubble (P)
    const bubbleColor = cur.Mode === "GPS" ? "#38bdf8" : (cur.Mode === "HYBRID" ? "#f59e0b" : "#ef4444");
    const bubbleFill = cur.Mode === "GPS" ? "rgba(56,189,248,0.18)" : (cur.Mode === "HYBRID" ? "rgba(245,158,11,0.20)" : "rgba(239,68,68,0.22)");
    const trueRPx = Math.sqrt(Math.max(0, cur.Bubble_P)) * scale;
    const drawRPx = Math.max(12, Math.min(68, Math.max(trueRPx, 9 + Math.sqrt(Math.max(0, cur.Bubble_P)) * 2.5)));
    ctx.beginPath();
    ctx.arc(cx, cy, drawRPx, 0, Math.PI * 2);
    ctx.fillStyle = bubbleFill;
    ctx.fill();
    ctx.strokeStyle = bubbleColor;
    ctx.lineWidth = 1.8;
    ctx.stroke();

    // Spoof Divergence Vector + Current Raw Marker
    if (cur.Raw_Lat !== null && cur.Raw_Lon !== null) {{
      const [re, rn] = latlonToLocal(cur.Raw_Lat, cur.Raw_Lon, refLat, refLon);
      const [rx, ry] = toXY(re, rn);
      if (lastResidual > 40) {{
        ctx.beginPath();
        ctx.moveTo(cx, cy);
        ctx.lineTo(rx, ry);
        ctx.strokeStyle = "#fbbf24";
        ctx.lineWidth = 1.8;
        ctx.setLineDash([4, 4]);
        ctx.stroke();
        ctx.setLineDash([]);
        const mx = (cx + rx) / 2, my = (cy + ry) / 2;
        ctx.fillStyle = "rgba(5,12,23,0.86)";
        const dTxt = lastResidual >= 1000 ? `${{(lastResidual/1000).toFixed(2)}} km JUMP` : `${{Math.round(lastResidual)}} m`;
        const tw = ctx.measureText(dTxt).width + 10;
        ctx.fillRect(mx - tw/2, my - 9, tw, 17);
        ctx.fillStyle = "#fde68a";
        ctx.textAlign = "center";
        ctx.fillText(dTxt, mx, my + 3);
        ctx.textAlign = "left";
      }}
      ctx.strokeStyle = "#ef4444";
      ctx.lineWidth = 2.4;
      ctx.beginPath();
      ctx.moveTo(rx - 6, ry - 6); ctx.lineTo(rx + 6, ry + 6);
      ctx.moveTo(rx + 6, ry - 6); ctx.lineTo(rx - 6, ry + 6);
      ctx.stroke();
      if (lastResidual > 20) {{
        ctx.fillStyle = "#fca5a5";
        ctx.font = "bold 10.5px Consolas, monospace";
        ctx.fillText(lastResidual > 120 ? "SPOOFED GPS" : "RAW GPS", rx + 9, ry - 7);
      }}
    }}

    // Current NAVSTRA vessel dot
    ctx.beginPath();
    ctx.arc(cx, cy, 6.2, 0, Math.PI * 2);
    ctx.fillStyle = "#00e5a0";
    ctx.fill();
    ctx.lineWidth = 2;
    ctx.strokeStyle = "#04251d";
    ctx.stroke();
    ctx.fillStyle = "#7fffe0";
    ctx.font = "bold 11px Consolas, monospace";
    ctx.fillText("NAVSTRA", cx + 11, cy + 15);

    // Corner HUD box
    ctx.fillStyle = "rgba(5,12,23,0.82)";
    ctx.fillRect(12, 12, 186, 56);
    ctx.strokeStyle = "#1c3657";
    ctx.lineWidth = 1;
    ctx.strokeRect(12, 12, 186, 56);
    ctx.fillStyle = "#7ea0c4";
    ctx.font = "10px Consolas, monospace";
    ctx.fillText(`ORIGIN: ${{refLat.toFixed(4)}}°N, ${{refLon.toFixed(4)}}°E`, 20, 29);
    ctx.fillText(`BUBBLE: ${{cur.Bubble_P.toFixed(2)}} m² (1σ ${{Math.sqrt(cur.Bubble_P).toFixed(2)}} m)`, 20, 44);
    ctx.fillStyle = "#9ec5e8";
    ctx.fillText(`RANGE RING: ${{ringStep >= 1000 ? (ringStep/1000)+" km" : ringStep+" m"}} / step`, 20, 59);
  }}

  // -------------------------------------------------------------------------
  // HiDPI Canvas 2: Kalman Filter Dynamics (60s Dual Y-Axis)
  // -------------------------------------------------------------------------
  let kalmanMeta = null;
  function get60s() {{
    if (!history.length) return [];
    const cutoff = Math.max(0, history[history.length - 1].Time_ms - 60000);
    return history.filter((r) => r.Time_ms >= cutoff);
  }}

  function drawKalman(hoverX = null) {{
    const canvas = $("kalman-canvas");
    const {{ ctx, w, h }} = fitCanvas(canvas);
    ctx.clearRect(0, 0, w, h);
    ctx.fillStyle = "#060f1e";
    ctx.fillRect(0, 0, w, h);

    const rows = get60s();
    const padL = 46, padR = 48, padT = 18, padB = 34;
    const pw = Math.max(10, w - padL - padR), ph = Math.max(10, h - padT - padB);
    const tMin = rows.length ? rows[0].Time_ms / 1000 : 0;
    const tMax = rows.length ? Math.max(tMin + 5, rows[rows.length - 1].Time_ms / 1000 + 0.5) : 60;
    const pMax = rows.length ? Math.max(60, Math.max(...rows.map((r) => r.Bubble_P)) * 1.18) : 60;
    const xOf = (t) => padL + ((t - tMin) / (tMax - tMin)) * pw;
    const yK = (k) => padT + ph - ((k + 0.05) / 1.13) * ph;
    const yP = (p) => padT + ph - (p / pMax) * ph;
    kalmanMeta = {{ rows, padL, padT, pw, ph, tMin, tMax }};

    // Mode shading bands
    if (rows.length) {{
      let sIdx = 0;
      for (let i = 1; i <= rows.length; i++) {{
        if (i === rows.length || rows[i].Mode !== rows[sIdx].Mode) {{
          const m = rows[sIdx].Mode;
          if (m === "HYBRID" || m === "DEAD RECKON") {{
            const x0 = xOf(rows[sIdx].Time_ms / 1000);
            const x1 = xOf(rows[i - 1].Time_ms / 1000 + 0.5);
            ctx.fillStyle = m === "HYBRID" ? "rgba(245,158,11,0.13)" : "rgba(239,68,68,0.16)";
            ctx.fillRect(x0, padT, Math.max(2, x1 - x0), ph);
          }}
          sIdx = i;
        }}
      }}
    }}

    // Gridlines
    ctx.strokeStyle = "#132944"; ctx.lineWidth = 1;
    ctx.font = "10px Consolas, monospace";
    for (let k = 0; k <= 1.001; k += 0.2) {{
      const y = yK(k);
      ctx.beginPath(); ctx.moveTo(padL, y); ctx.lineTo(padL + pw, y); ctx.stroke();
      ctx.fillStyle = "#7dd3fc"; ctx.textAlign = "right";
      ctx.fillText(k.toFixed(1), padL - 6, y + 3);
      ctx.fillStyle = "#fdba74"; ctx.textAlign = "left";
      ctx.fillText(Math.round((k) * pMax), padL + pw + 6, y + 3);
    }}
    ctx.fillStyle = "#7ea0c4"; ctx.textAlign = "center";
    for (let i = 0; i <= 4; i++) {{
      const tv = tMin + (tMax - tMin) * (i / 4);
      ctx.fillText(`${{tv.toFixed(0)}}s`, xOf(tv), h - 14);
    }}
    ctx.fillText("Mission Time (s)", padL + pw / 2, h - 2);

    // K=0 dotted floor
    ctx.strokeStyle = "rgba(248,113,113,0.55)";
    ctx.setLineDash([4, 4]);
    ctx.beginPath(); ctx.moveTo(padL, yK(0)); ctx.lineTo(padL + pw, yK(0)); ctx.stroke();
    ctx.setLineDash([]);

    if (rows.length > 1) {{
      // Bubble P area + line
      ctx.beginPath();
      rows.forEach((r, i) => {{
        const x = xOf(r.Time_ms / 1000), y = yP(r.Bubble_P);
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }});
      ctx.strokeStyle = "#fb923c"; ctx.lineWidth = 2.2; ctx.stroke();
      ctx.lineTo(xOf(rows[rows.length - 1].Time_ms / 1000), padT + ph);
      ctx.lineTo(xOf(rows[0].Time_ms / 1000), padT + ph);
      ctx.closePath();
      ctx.fillStyle = "rgba(251,146,60,0.13)"; ctx.fill();

      // Kalman K line
      ctx.beginPath();
      rows.forEach((r, i) => {{
        const x = xOf(r.Time_ms / 1000), y = yK(r.Kalman_Gain);
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }});
      ctx.strokeStyle = "#38bdf8"; ctx.lineWidth = 2.6; ctx.stroke();
    }}

    if (hoverX !== null && hoverX >= padL && hoverX <= padL + pw && rows.length) {{
      ctx.strokeStyle = "rgba(255,255,255,0.28)"; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(hoverX, padT); ctx.lineTo(hoverX, padT + ph); ctx.stroke();
    }}
  }}

  // -------------------------------------------------------------------------
  // HiDPI Canvas 3: Barometric Cross-Check (60s)
  // -------------------------------------------------------------------------
  let baroMeta = null;
  function drawBaro(hoverX = null) {{
    const canvas = $("baro-canvas");
    const {{ ctx, w, h }} = fitCanvas(canvas);
    ctx.clearRect(0, 0, w, h);
    ctx.fillStyle = "#060f1e";
    ctx.fillRect(0, 0, w, h);

    const rows = get60s();
    const padL = 46, padR = 18, padT = 18, padB = 34;
    const pw = Math.max(10, w - padL - padR), ph = Math.max(10, h - padT - padB);
    const tMin = rows.length ? rows[0].Time_ms / 1000 : 0;
    const tMax = rows.length ? Math.max(tMin + 5, rows[rows.length - 1].Time_ms / 1000 + 0.5) : 60;
    const alts = [];
    for (const r of rows) {{
      alts.push(r.Baro_Alt);
      if (r.GPS_Alt !== null) alts.push(r.GPS_Alt);
    }}
    let yMin = -1, yMax = 6;
    if (alts.length) {{
      const lo = Math.min(...alts), hi = Math.max(...alts);
      if (lo < -1 || hi > 6) {{
        const pad = Math.max(3, (hi - lo) * 0.14);
        yMin = Math.floor((lo - pad) / 5) * 5;
        yMax = Math.ceil((hi + pad) / 5) * 5;
      }}
    }}
    const xOf = (t) => padL + ((t - tMin) / (tMax - tMin)) * pw;
    const yOf = (a) => padT + ph - ((a - yMin) / Math.max(0.1, yMax - yMin)) * ph;
    baroMeta = {{ rows, padL, padT, pw, ph, tMin, tMax }};

    // Alt spoof shading
    if (rows.length) {{
      let inSp = false, sX = 0;
      for (let i = 0; i < rows.length; i++) {{
        const r = rows[i];
        const mm = r.GPS_Alt !== null && Math.abs(r.GPS_Alt - r.Baro_Alt) > 40;
        if (mm && !inSp) {{ inSp = true; sX = xOf(r.Time_ms / 1000); }}
        else if (!mm && inSp) {{
          inSp = false;
          ctx.fillStyle = "rgba(239,68,68,0.16)";
          ctx.fillRect(sX, padT, Math.max(2, xOf(r.Time_ms / 1000) - sX), ph);
        }}
      }}
      if (inSp) {{
        const ex = xOf(rows[rows.length - 1].Time_ms / 1000 + 0.5);
        ctx.fillStyle = "rgba(239,68,68,0.16)";
        ctx.fillRect(sX, padT, Math.max(2, ex - sX), ph);
        ctx.fillStyle = "#fca5a5";
        ctx.font = "bold 10px Consolas, monospace";
        ctx.textAlign = "left";
        ctx.fillText("ALT SPOOF", sX + 4, padT + 12);
      }}
    }}

    // Grid
    ctx.strokeStyle = "#132944"; ctx.lineWidth = 1;
    ctx.font = "10px Consolas, monospace";
    for (let i = 0; i <= 4; i++) {{
      const val = yMin + (yMax - yMin) * (i / 4);
      const y = yOf(val);
      ctx.beginPath(); ctx.moveTo(padL, y); ctx.lineTo(padL + pw, y); ctx.stroke();
      ctx.fillStyle = "#9ec5e8"; ctx.textAlign = "right";
      ctx.fillText(`${{val.toFixed(0)}}m`, padL - 6, y + 3);
    }}
    ctx.fillStyle = "#7ea0c4"; ctx.textAlign = "center";
    for (let i = 0; i <= 4; i++) {{
      const tv = tMin + (tMax - tMin) * (i / 4);
      ctx.fillText(`${{tv.toFixed(0)}}s`, xOf(tv), h - 14);
    }}
    ctx.fillText("Mission Time (s)", padL + pw / 2, h - 2);

    if (rows.length > 1) {{
      // Baro Alt (green steady)
      ctx.beginPath();
      rows.forEach((r, i) => {{
        const x = xOf(r.Time_ms / 1000), y = yOf(r.Baro_Alt);
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }});
      ctx.strokeStyle = "#00e5a0"; ctx.lineWidth = 2.5; ctx.stroke();

      // GPS Alt (red — breaks cleanly on null)
      ctx.beginPath();
      let started = false;
      for (const r of rows) {{
        if (r.GPS_Alt === null) {{ started = false; continue; }}
        const x = xOf(r.Time_ms / 1000), y = yOf(r.GPS_Alt);
        if (!started) {{ ctx.moveTo(x, y); started = true; }}
        else ctx.lineTo(x, y);
      }}
      ctx.strokeStyle = "#f87171"; ctx.lineWidth = 2.2; ctx.stroke();
    }}

    if (hoverX !== null && hoverX >= padL && hoverX <= padL + pw && rows.length) {{
      ctx.strokeStyle = "rgba(255,255,255,0.28)"; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(hoverX, padT); ctx.lineTo(hoverX, padT + ph); ctx.stroke();
    }}
  }}

  // Interactive hover tooltips
  function bindChartHover(canvasId, ttId, getMeta, drawFn, fmtHtml) {{
    const c = $(canvasId), tt = $(ttId);
    c.addEventListener("mousemove", (e) => {{
      const meta = getMeta();
      if (!meta || !meta.rows.length) return;
      const rect = c.getBoundingClientRect();
      const mx = e.clientX - rect.left;
      if (mx < meta.padL || mx > meta.padL + meta.pw) {{
        tt.style.display = "none"; drawFn(null); return;
      }}
      const t = meta.tMin + ((mx - meta.padL) / meta.pw) * (meta.tMax - meta.tMin);
      let best = meta.rows[0], bestD = Infinity;
      for (const r of meta.rows) {{
        const d = Math.abs(r.Time_ms / 1000 - t);
        if (d < bestD) {{ bestD = d; best = r; }}
      }}
      tt.innerHTML = fmtHtml(best);
      tt.style.display = "block";
      const leftPos = mx + 12 + 150 > rect.width ? mx - 156 : mx + 12;
      tt.style.left = `${{Math.max(8, leftPos)}}px`;
      tt.style.top = "14px";
      drawFn(mx);
    }});
    c.addEventListener("mouseleave", () => {{ tt.style.display = "none"; drawFn(null); }});
  }}

  // -------------------------------------------------------------------------
  // Black-Box CSV Download (instant client-side Blob — zero reload!)
  // -------------------------------------------------------------------------
  function downloadCSV() {{
    if (!blackbox.length) return;
    const cols = ["Time_ms","Mode","TrustScore","Raw_Lat","Raw_Lon","Trusted_Lat","Trusted_Lon","GPS_Alt","Baro_Alt","Kalman_Gain","Bubble_P","Source","Alert","Residual_m","Alt_Diff_m","Spoof_Flag","Jam_Flag","Noise_Flag","EMCON"];
    const lines = [cols.join(",")];
    for (const r of blackbox) {{
      lines.push(cols.map((k) => {{
        const v = r[k];
        if (v === null || v === undefined) return "";
        const s = String(v);
        return s.includes(",") ? `"${{s.replace(/"/g, '""')}}"` : s;
      }}).join(","));
    }}
    const blob = new Blob([lines.join("\\n")], {{ type: "text/csv;charset=utf-8;" }});
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    const stamp = new Date().toISOString().replace(/[:T-]/g, "").slice(0, 15);
    a.href = url;
    a.download = `navstra_blackbox_${{stamp}}.csv`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }}

  // -------------------------------------------------------------------------
  // Controls & Keyboard Shortcuts
  // -------------------------------------------------------------------------
  function toggleFlag(name) {{
    if (MODE_TYPE !== "live_sim") return;
    flags[name] = !flags[name];
    const tMs = history.length ? history[history.length - 1].Time_ms : 0;
    if (name === "spoof") {{
      attackInjectMs = flags.spoof ? tMs : null;
      logEvent(flags.spoof ? "CRIT" : "OK", "SPOOF", flags.spoof ? "Inject Spoofing (S) ENABLED — 5 km jump + Alt spike" : "Inject Spoofing (S) DISABLED", tMs);
    }} else if (name === "jam") {{
      attackInjectMs = flags.jam ? tMs : null;
      logEvent(flags.jam ? "CRIT" : "OK", "JAM", flags.jam ? "Inject GPS Jamming (J) ENABLED — signal blackout" : "Inject GPS Jamming (J) DISABLED", tMs);
    }} else if (name === "noise") {{
      logEvent(flags.noise ? "WARN" : "OK", "NOISE", flags.noise ? "Inject Noisy GPS (N) ENABLED — Dynamic R test" : "Inject Noisy GPS (N) DISABLED", tMs);
    }} else if (name === "emcon") {{
      logEvent(flags.emcon ? "EMCON" : "SYS", "EMCON", flags.emcon ? "EMCON Stealth ENGAGED — RF/Wi-Fi TX DISABLED (Rx-Only)" : "EMCON Stealth RELEASED — RF/Wi-Fi TX STANDBY", tMs);
    }}
    renderDOM();
  }}

  function resetAll() {{
    if (MODE_TYPE !== "live_sim") return;
    flags.spoof = false; flags.jam = false; flags.noise = false; flags.emcon = false;
    phys.tick = 0; phys.time_ms = 0;
    phys.true_lat = cfg.start_lat; phys.true_lon = cfg.start_lon;
    phys.trusted_lat = cfg.start_lat; phys.trusted_lon = cfg.start_lon;
    phys.heading_deg = cfg.heading_deg; phys.dr_bn = 0; phys.dr_be = 0;
    phys.p_cov = 4.6; phys.k_gain = 0.766; phys.trust = 96.0; phys.mode = "GPS";
    history = []; blackbox = []; events = [];
    lastAlert = "NONE"; lastResidual = 0; lastAltDiff = 0;
    lastLoggedMode = "GPS"; lastAlertState = "NONE";
    prevSpoofDetected = false; spoofEventCount = 0;
    timeToAlertS = null; attackInjectMs = null;
    simStep();
    logEvent("SYS", "RESET", "Simulation reset — GPS nominal lock", phys.time_ms);
    renderDOM(); drawAll();
  }}

  function drawAll() {{
    drawRadar();
    drawKalman();
    drawBaro();
  }}

  if (MODE_TYPE === "snapshot") {{
    $("ctrl-sim-btns").style.display = "none";
    $("ctrl-note").textContent = "ESP32-S3 SERIAL MODE — Use sidebar S / J / N / EMCON controls";
  }} else {{
    $("btn-spoof").addEventListener("click", () => toggleFlag("spoof"));
    $("btn-jam").addEventListener("click", () => toggleFlag("jam"));
    $("btn-noise").addEventListener("click", () => toggleFlag("noise"));
    $("btn-emcon").addEventListener("click", () => toggleFlag("emcon"));
    $("btn-pause").addEventListener("click", () => {{ running = !running; renderDOM(); }});
    $("btn-reset").addEventListener("click", resetAll);
    window.addEventListener("keydown", (e) => {{
      if (e.target && (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA")) return;
      const k = e.key.toLowerCase();
      if (k === "s") toggleFlag("spoof");
      else if (k === "j") toggleFlag("jam");
      else if (k === "n") toggleFlag("noise");
      else if (k === "e") toggleFlag("emcon");
      else if (e.code === "Space") {{ e.preventDefault(); running = !running; renderDOM(); }}
    }});
  }}
  $("btn-dl").addEventListener("click", downloadCSV);
  $("btn-clear-log").addEventListener("click", () => {{
    events = [];
    logEvent("SYS", "LOG", "Event log cleared by operator");
  }});

  bindChartHover("kalman-canvas", "kalman-tt", () => kalmanMeta, drawKalman,
    (r) => `<b>${{(r.Time_ms/1000).toFixed(1)}}s</b> (${{r.Mode}})<br><span style="color:#38bdf8">K: ${{r.Kalman_Gain.toFixed(3)}}</span><br><span style="color:#fb923c">P: ${{r.Bubble_P.toFixed(2)}} m²</span>`);
  bindChartHover("baro-canvas", "baro-tt", () => baroMeta, drawBaro,
    (r) => `<b>${{(r.Time_ms/1000).toFixed(1)}}s</b><br><span style="color:#00e5a0">Baro: ${{r.Baro_Alt.toFixed(2)}} m</span><br><span style="color:#f87171">GPS: ${{r.GPS_Alt === null ? "LOST" : r.GPS_Alt.toFixed(2)+" m"}}</span>`);

  window.addEventListener("resize", () => requestAnimationFrame(drawAll));

  // Initial draw
  initGauge();
  renderDOM();
  renderLog();
  drawAll();

  // Smooth zero-blink 500 ms telemetry loop (NO Streamlit reruns!)
  if (MODE_TYPE === "live_sim") {{
    setInterval(() => {{
      if (running) simStep();
      renderDOM();
      drawAll();
    }}, 500);
    // Gentle smooth radar sweep animation
    const sweepTick = () => {{
      if (running) drawRadar();
      requestAnimationFrame(sweepTick);
    }};
    setTimeout(() => requestAnimationFrame(sweepTick), 120);
  }}
}})();
</script>
</body>
</html>
"""
