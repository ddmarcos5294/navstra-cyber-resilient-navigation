![NAVSTRA Naval Command Console](console-preview.jpg)

# NAVSTRA v3.0 — Naval Command Console

Mock telemetry simulator and project setup for the **Cyber-Resilient Hybrid Navigation System** (`Streamlit` + `Plotly` + `Pandas` + `PySerial`).

## Folder Structure

```text
navstra_project/
├── app.py              # Zero-blink Naval Command Console host (Streamlit)
├── console_ui.py       # Offline HiDPI HTML5 Canvas + SVG CIC display engine
├── simulator.py        # Step 1: NAVSTRA v3.0 mock telemetry (0.5 s interval)
├── serial_reader.py    # Step 6: Live ESP32-S3 PySerial bridge & regex parser
├── requirements.txt    # streamlit, plotly, pandas, pyserial
├── README.md           # Setup & quickstart instructions
├── .streamlit/         # Dark naval theme config (config.toml)
├── logs/               # Recorded CSV telemetry sessions
└── utils/              # Future helper modules
```

## Setup

```powershell
python -m pip install -r requirements.txt
```

## Dashboard Features

- **Top Status Bar & Alert Banner** — Color-coded `GPS` / `HYBRID` / `DEAD RECKON` badge + critical `!! SPOOF / JAM DETECTED !!` banner when `TrustScore < 40`.
- **Trust Score Gauge (0–100)** — Plotly indicator (`0–40` Red, `40–75` Yellow, `75–100` Green).
- **4 Live Metric Cards** — Trusted Lat/Lon, Kalman Gain (`K`), Uncertainty Bubble (`P`), and Barometric Altitude (`BaroAlt`).
- **Live Dual-Path Map** — Raw GPS path (Red) vs. NAVSTRA Trusted path (Bright Green/Cyan), spoof jump vector, dynamic `Bubble_P` circle around the vessel, plus an **Offline Tactical Grid** mode (zero internet required).
- **Kalman Filter Dynamics Chart (60s)** — Dual-axis live plot of Kalman Gain (`K`) vs. Uncertainty Bubble (`P` in m²) with shaded `HYBRID` / `DEAD RECKON` mode bands.
- **Barometric Cross-Check Chart (60s)** — GPS Altitude vs. BME280 Barometric Altitude with automatic `ALT SPOOF` mismatch highlighting (`|ΔAlt| > 40 m`).
- **Tactical Control & Attack Simulator (Sidebar)** — `Inject Spoofing (S)`, `Inject GPS Jamming (J)`, `Inject Noisy GPS (N)`, `EMCON Stealth Mode` (`RF/Wi-Fi TX: DISABLED` status + topbar badge), and a live timestamped **Event Log** recording every mode switch and alert.
- **Live ESP32-S3 Serial Bridge (`serial_reader.py`)** — Switch between `Simulation Mode` and `Live ESP32-S3 Serial Mode` (COM port dropdown, `115200` baud), regex telemetry parser (`Mode: GPS | Trust: 100 | Lat: ... | Lon: ... | BaroAlt: ...`), and live `S`, `J`, `N` serial TX buttons.
- **Black-Box CSV Export & Metrics** — Download full-session `.csv` log with auto-calculated **Time-to-Alert (s)** and **Total Spoofing Events Detected**.

## Run the React + FastAPI Console (Recommended)

**Terminal 1 — FastAPI WebSocket Backend:**
```powershell
python -m pip install fastapi uvicorn websockets pyserial
python -m uvicorn backend.main:app --reload --port 8000
```

**Terminal 2 — React (Vite + Tailwind) Frontend:**
```powershell
cd frontend
npm install
npm run dev
```

## Run the Streamlit Dashboard (Legacy)

```powershell
streamlit run app.py
```

## Run the Simulator (Step 1)

```powershell
# Automated demo (cycles Normal -> Noise -> Spoof -> Jam -> Recovery)
python simulator.py

# Test a specific attack/fault mode
python simulator.py --scenario spoof --steps 15
python simulator.py --scenario jam --steps 15
python simulator.py --scenario noise --steps 15

# Output JSON or CSV and save a session log
python simulator.py --format csv --steps 40 --log logs/demo_run.csv
python simulator.py --format json --steps 10
```

## Python Import Usage (for Streamlit)

```python
from simulator import NavstraSimulator

sim = NavstraSimulator()
sim.spoof_active = False
sim.jam_active = False
sim.noise_active = False

data = sim.step()  # Dict with Time_ms, Mode, TrustScore, Raw/Trusted coords, Alts, K, Bubble_P
```
