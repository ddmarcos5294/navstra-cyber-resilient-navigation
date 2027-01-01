"""
NAVSTRA v3.0 — Mock Telemetry Simulator
=======================================
Generates realistic live telemetry every 0.5 seconds without requiring a
physical ESP32 / NEO-M8N GNSS receiver connected over USB-Serial.

Uses only the Python standard library so it runs standalone immediately and
can be imported directly into the Streamlit Naval Command Console dashboard.

Telemetry Fields:
    Time_ms      : Elapsed simulation timestamp (milliseconds)
    Mode         : Navigation mode ("GPS" | "HYBRID" | "DEAD RECKON")
    TrustScore   : Navigation trust score (0.0 - 100.0)
    Raw_Lat      : Raw GNSS latitude in degrees (None during jam_active)
    Raw_Lon      : Raw GNSS longitude in degrees (None during jam_active)
    Trusted_Lat  : Kalman/DR-fused trusted latitude in degrees
    Trusted_Lon  : Kalman/DR-fused trusted longitude in degrees
    GPS_Alt      : Raw GNSS altitude in meters (None during jam_active)
    Baro_Alt     : Independent barometric altitude in meters
    Kalman_Gain  : Scalar Kalman gain K (0.000 - 1.000)
    Bubble_P     : Uncertainty covariance bubble P (m^2)

Test Flags (toggle live via attributes or CLI --scenario):
    spoof_active : Injects a sudden 5 km horizontal jump + GPS altitude spike
    jam_active   : Simulates complete GPS signal loss (RF jamming / blackout)
    noise_active : Injects heavy multipath / jitter noise into GPS readings
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import random
import time
from typing import Dict, Generator, Optional, Union

EARTH_RADIUS_M = 6_371_000.0

TELEMETRY_FIELDS = [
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
]


def meters_to_lat_deg(north_m: float) -> float:
    return math.degrees(north_m / EARTH_RADIUS_M)


def meters_to_lon_deg(east_m: float, ref_lat_deg: float) -> float:
    cos_lat = max(math.cos(math.radians(ref_lat_deg)), 1e-6)
    return math.degrees(east_m / (EARTH_RADIUS_M * cos_lat))


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in meters between two WGS84 coordinates."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2.0) ** 2
    )
    return 2.0 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(a)))


class NavstraSimulator:
    """Stateful NAVSTRA v3.0 telemetry generator with Kalman & Trust Engine."""

    def __init__(
        self,
        start_lat: float = 18.8850,
        start_lon: float = 72.7500,
        heading_deg: float = 45.0,
        speed_mps: float = 6.2,
        dt_s: float = 0.5,
        baro_base_alt_m: float = 2.5,
        spoof_jump_m: float = 5000.0,
        spoof_alt_spike_m: float = 180.0,
        seed: Optional[int] = None,
    ) -> None:
        self.start_lat = start_lat
        self.start_lon = start_lon
        self.base_heading_deg = heading_deg
        self.speed_mps = speed_mps
        self.dt_s = dt_s
        self.baro_base_alt_m = baro_base_alt_m
        self.spoof_jump_m = spoof_jump_m
        self.spoof_alt_spike_m = spoof_alt_spike_m
        self._rng = random.Random(seed)

        # Live fault-injection flags (safe to toggle anytime between step() calls)
        self.spoof_active: bool = False
        self.jam_active: bool = False
        self.noise_active: bool = False

        # Diagnostics exposed for downstream dashboards / alert panels
        self.last_alert: str = "NONE"
        self.last_residual_m: float = 0.0
        self.last_alt_diff_m: float = 0.0
        self.last_record: Optional[Dict[str, Union[int, float, str, None]]] = None

        # Kalman & Trust Engine tuning constants
        self._q_nominal = 15.0        # Process variance per tick in normal fusion (m^2)
        self._q_dr_spoof = 5.0        # Covariance growth per tick during spoof rejection (m^2)
        self._q_dr_jam = 6.5          # Covariance growth per tick during total GPS blackout (m^2)
        self._r_nominal = 6.0         # Nominal NEO-M8N measurement variance (m^2)
        self._p_max = 500.0           # Upper cap on uncertainty bubble P (m^2)
        self._p_min = 2.5             # Lower floor on uncertainty bubble P (m^2)

        # Innovation / anti-spoof gate thresholds
        self._spoof_pos_gate_m = 120.0
        self._spoof_alt_gate_m = 40.0

        self.reset()

    def reset(self) -> None:
        """Reset vessel kinematics, Kalman filter state, and Trust Engine."""
        self.tick_count = 0
        self.time_ms = 0

        # Ground-truth vessel position & heading
        self._true_lat = self.start_lat
        self._true_lon = self.start_lon
        self._heading_deg = self.base_heading_deg

        # Fused / trusted position estimate
        self._trusted_lat = self.start_lat
        self._trusted_lon = self.start_lon

        # Dead-reckoning drift accumulator (slow random walk in m/s)
        self._dr_bias_n_mps = 0.0
        self._dr_bias_e_mps = 0.0

        # Filter & Trust Engine state
        self._p_cov = 4.6             # Steady-state nominal Bubble_P (m^2)
        self._kalman_gain = 0.766
        self._trust_score = 96.0
        self._mode = "GPS"

        self.last_alert = "NONE"
        self.last_residual_m = 0.0
        self.last_alt_diff_m = 0.0
        self.last_record = None

    def _update_mode_with_hysteresis(self) -> str:
        """Apply hysteresis thresholds to avoid mode chatter."""
        t = self._trust_score
        if self._mode == "GPS":
            if t < 35.0:
                return "DEAD RECKON"
            if t < 72.0:
                return "HYBRID"
            return "GPS"
        elif self._mode == "HYBRID":
            if t >= 80.0:
                return "GPS"
            if t < 35.0:
                return "DEAD RECKON"
            return "HYBRID"
        else:  # DEAD RECKON
            if t >= 80.0:
                return "GPS"
            if t >= 42.0:
                return "HYBRID"
            return "DEAD RECKON"

    def step(self) -> Dict[str, Union[int, float, str, None]]:
        """Advance simulation by one tick (default 0.5 s) and return telemetry."""
        self.tick_count += 1
        self.time_ms = int(round(self.tick_count * self.dt_s * 1000))
        t_sec = self.time_ms / 1000.0

        # 1. Advance true vessel trajectory (smooth maritime cruise + gentle turn)
        self._heading_deg = (
            self.base_heading_deg + 10.0 * math.sin(t_sec / 25.0)
        ) % 360.0
        hdg_rad = math.radians(self._heading_deg)
        step_dist_m = self.speed_mps * self.dt_s
        dn_true = step_dist_m * math.cos(hdg_rad)
        de_true = step_dist_m * math.sin(hdg_rad)

        self._true_lat += meters_to_lat_deg(dn_true)
        self._true_lon += meters_to_lon_deg(de_true, self._true_lat)

        # 2. Independent barometric altitude (unaffected by GPS spoofing/jamming)
        wave_heave_m = 0.35 * math.sin(t_sec * 1.1)
        baro_alt = self.baro_base_alt_m + wave_heave_m + self._rng.gauss(0.0, 0.12)

        # 3. IMU / Dead-Reckoning prediction step from last trusted position
        if self._mode == "DEAD RECKON":
            # Mild uncalibrated INS drift while GNSS is unavailable/rejected
            self._dr_bias_n_mps = max(-0.25, min(0.25, self._dr_bias_n_mps + self._rng.gauss(0.0, 0.015)))
            self._dr_bias_e_mps = max(-0.25, min(0.25, self._dr_bias_e_mps + self._rng.gauss(0.0, 0.015)))
        else:
            # Bias stays closely calibrated during active fusion
            self._dr_bias_n_mps *= 0.7
            self._dr_bias_e_mps *= 0.7

        dr_dn = dn_true + self._dr_bias_n_mps * self.dt_s
        dr_de = de_true + self._dr_bias_e_mps * self.dt_s
        dr_lat = self._trusted_lat + meters_to_lat_deg(dr_dn)
        dr_lon = self._trusted_lon + meters_to_lon_deg(dr_de, dr_lat)

        # 4. Generate raw GNSS observation based on active fault flags
        raw_lat: Optional[float]
        raw_lon: Optional[float]
        gps_alt: Optional[float]

        if self.jam_active:
            # Priority 1: RF jamming / complete GNSS loss
            raw_lat = None
            raw_lon = None
            gps_alt = None
            res_m = float("nan")
            alt_diff_m = float("nan")

            target_trust = 0.0
            self._trust_score += 0.50 * (target_trust - self._trust_score)
            self._kalman_gain = 0.0
            self._p_cov = min(self._p_max, self._p_cov + self._q_dr_jam)
            self._trusted_lat = dr_lat
            self._trusted_lon = dr_lon
            self.last_alert = "JAMMING: GPS SIGNAL LOSS — DEAD RECKONING ACTIVE"

        else:
            # Base clean GPS noise (NEO-M8N ~1.5-2.0 m 1-sigma horizontal)
            noise_xy_sigma = 1.6
            noise_alt_sigma = 0.6

            if self.noise_active:
                noise_xy_sigma = 28.0
                noise_alt_sigma = 7.5

            err_n = self._rng.gauss(0.0, noise_xy_sigma)
            err_e = self._rng.gauss(0.0, noise_xy_sigma)
            err_alt = self._rng.gauss(0.0, noise_alt_sigma)

            # Priority 2: GPS spoofing (sudden 5 km horizontal jump + altitude spike)
            if self.spoof_active:
                jump_component = self.spoof_jump_m / math.sqrt(2.0)  # Exact 5 km NE jump
                err_n += jump_component
                err_e += jump_component
                err_alt += self.spoof_alt_spike_m + self._rng.uniform(-8.0, 12.0)

            raw_lat = self._true_lat + meters_to_lat_deg(err_n)
            raw_lon = self._true_lon + meters_to_lon_deg(err_e, self._true_lat)
            gps_alt = baro_alt + err_alt

            # 5. Trust Engine innovation checks (GPS vs DR position, GPS vs Baro altitude)
            res_m = haversine_m(dr_lat, dr_lon, raw_lat, raw_lon)
            alt_diff_m = abs(gps_alt - baro_alt)

            is_spoof_detected = (
                res_m > self._spoof_pos_gate_m or alt_diff_m > self._spoof_alt_gate_m
            )

            if is_spoof_detected:
                # Hard-gate / quarantine suspicious GNSS fix immediately
                target_trust = max(2.0, 14.0 - min(12.0, alt_diff_m / 20.0))
                self._trust_score += 0.58 * (target_trust - self._trust_score)
                self._kalman_gain = 0.0
                self._p_cov = min(self._p_max, self._p_cov + self._q_dr_spoof)
                self._trusted_lat = dr_lat
                self._trusted_lon = dr_lon
                self.last_alert = (
                    f"SPOOF DETECTED: {res_m:.0f} m jump | ΔAlt {alt_diff_m:.1f} m — FIX REJECTED"
                )
            else:
                # Valid or noisy fix — compute adaptive measurement variance R
                pos_penalty = min(40.0, max(0.0, (res_m - 4.0) * 0.72))
                alt_penalty = min(15.0, max(0.0, (alt_diff_m - 1.5) * 0.75))
                if self.noise_active:
                    # Keep degraded trust firmly inside HYBRID band during active jitter
                    target_trust = max(44.0, min(68.0, 92.0 - pos_penalty - alt_penalty - 24.0))
                    r_eff = max(self._r_nominal, 110.0 + (res_m ** 2) * 0.12)
                    q_eff = 9.0
                    self.last_alert = (
                        f"NOISE DEGRADATION: GPS jitter ±{res_m:.1f} m — HYBRID FUSION"
                    )
                else:
                    target_trust = max(84.0, min(99.0, 98.5 - pos_penalty * 0.5 - alt_penalty * 0.5))
                    r_eff = self._r_nominal + (res_m ** 2) * 0.05
                    q_eff = self._q_nominal
                    self.last_alert = "NONE"

                # Smooth asymmetric trust filter (fast drop, cautious recovery)
                alpha = 0.45 if target_trust < self._trust_score else 0.22
                self._trust_score += alpha * (target_trust - self._trust_score)

                # Standard 1D Kalman covariance & gain update
                p_pred = self._p_cov + q_eff
                k_gain = p_pred / (p_pred + r_eff)
                self._kalman_gain = max(0.0, min(1.0, k_gain))
                self._p_cov = max(self._p_min, min(self._p_max, (1.0 - self._kalman_gain) * p_pred))

                # Fuse raw GNSS with DR prediction using Kalman Gain K
                self._trusted_lat = dr_lat + self._kalman_gain * (raw_lat - dr_lat)
                self._trusted_lon = dr_lon + self._kalman_gain * (raw_lon - dr_lon)

        self._trust_score = max(0.0, min(100.0, self._trust_score))
        self._mode = self._update_mode_with_hysteresis()
        self.last_residual_m = 0.0 if math.isnan(res_m) else round(res_m, 2)
        self.last_alt_diff_m = 0.0 if math.isnan(alt_diff_m) else round(alt_diff_m, 2)

        record: Dict[str, Union[int, float, str, None]] = {
            "Time_ms": self.time_ms,
            "Mode": self._mode,
            "TrustScore": round(self._trust_score, 1),
            "Raw_Lat": round(raw_lat, 6) if raw_lat is not None else None,
            "Raw_Lon": round(raw_lon, 6) if raw_lon is not None else None,
            "Trusted_Lat": round(self._trusted_lat, 6),
            "Trusted_Lon": round(self._trusted_lon, 6),
            "GPS_Alt": round(gps_alt, 2) if gps_alt is not None else None,
            "Baro_Alt": round(baro_alt, 2),
            "Kalman_Gain": round(self._kalman_gain, 3),
            "Bubble_P": round(self._p_cov, 2),
        }
        self.last_record = record
        return record

    def to_csv_line(self, record: Dict[str, Union[int, float, str, None]]) -> str:
        """Format a telemetry record as an ESP32-style CSV string."""
        return ",".join("" if record[k] is None else str(record[k]) for k in TELEMETRY_FIELDS)

    def stream(
        self,
        steps: Optional[int] = None,
        interval_s: Optional[float] = None,
    ) -> Generator[Dict[str, Union[int, float, str, None]], None, None]:
        """Yield live telemetry records at the configured interval (default 0.5 s)."""
        delay = self.dt_s if interval_s is None else interval_s
        produced = 0
        while steps is None or produced < steps:
            t0 = time.monotonic()
            yield self.step()
            produced += 1
            if steps is None or produced < steps:
                elapsed = time.monotonic() - t0
                sleep_for = max(0.0, delay - elapsed)
                if sleep_for > 0:
                    time.sleep(sleep_for)


def _apply_demo_scenario(sim: NavstraSimulator, tick: int) -> None:
    """Automated demo cycle showcasing normal, noise, spoof, jam & recovery."""
    phase = tick % 64  # 32-second full cycle at 0.5 s/tick
    if phase < 10:
        sim.spoof_active = False
        sim.jam_active = False
        sim.noise_active = False
    elif phase < 22:
        sim.spoof_active = False
        sim.jam_active = False
        sim.noise_active = True
    elif phase < 30:
        sim.spoof_active = False
        sim.jam_active = False
        sim.noise_active = False
    elif phase < 42:
        sim.spoof_active = True
        sim.jam_active = False
        sim.noise_active = False
    elif phase < 54:
        sim.spoof_active = False
        sim.jam_active = True
        sim.noise_active = False
    else:
        sim.spoof_active = False
        sim.jam_active = False
        sim.noise_active = False


def _format_table_row(rec: Dict[str, Union[int, float, str, None]], alert: str) -> str:
    raw_pos = (
        "   SIGNAL LOST   "
        if rec["Raw_Lat"] is None
        else f"{rec['Raw_Lat']:.5f},{rec['Raw_Lon']:.5f}"
    )
    gps_alt = "  LOST" if rec["GPS_Alt"] is None else f"{rec['GPS_Alt']:6.2f}"
    trust_pos = f"{rec['Trusted_Lat']:.5f},{rec['Trusted_Lon']:.5f}"
    suffix = f"  [{alert}]" if alert != "NONE" else ""
    return (
        f"{rec['Time_ms']:7d} | "
        f"{rec['Mode']:<11} | "
        f"{rec['TrustScore']:5.1f} | "
        f"{raw_pos} | "
        f"{trust_pos} | "
        f"{gps_alt} | "
        f"{rec['Baro_Alt']:5.2f} | "
        f"{rec['Kalman_Gain']:5.3f} | "
        f"{rec['Bubble_P']:6.2f}"
        f"{suffix}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="NAVSTRA v3.0 Mock Telemetry Simulator (0.5 s live feed)"
    )
    parser.add_argument(
        "--scenario",
        choices=["normal", "spoof", "jam", "noise", "demo"],
        default="demo",
        help="Fault injection scenario (default: demo cycles all modes)",
    )
    parser.add_argument(
        "--format",
        dest="output_format",
        choices=["table", "csv", "json"],
        default="table",
        help="Console output format (default: table)",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=0.5,
        help="Wall-clock sleep interval between samples in seconds (default: 0.5)",
    )
    parser.add_argument(
        "--dt",
        type=float,
        default=0.5,
        help="Simulated physics timestep per sample in seconds (default: 0.5)",
    )
    parser.add_argument(
        "--steps",
        type=int,
        default=None,
        help="Number of samples to emit (default: run indefinitely until Ctrl+C)",
    )
    parser.add_argument(
        "--log",
        type=str,
        default=None,
        help="Optional CSV file path to record generated telemetry (e.g. logs/run.csv)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Optional RNG seed for reproducible output",
    )
    args = parser.parse_args()

    sim = NavstraSimulator(dt_s=args.dt, seed=args.seed)
    if args.scenario == "spoof":
        sim.spoof_active = True
    elif args.scenario == "jam":
        sim.jam_active = True
    elif args.scenario == "noise":
        sim.noise_active = True

    csv_file = None
    csv_writer = None
    if args.log:
        log_dir = os.path.dirname(args.log)
        if log_dir:
            os.makedirs(log_dir, exist_ok=True)
        csv_file = open(args.log, "w", newline="", encoding="utf-8")
        csv_writer = csv.DictWriter(csv_file, fieldnames=TELEMETRY_FIELDS)
        csv_writer.writeheader()

    if args.output_format == "table":
        print(
            "Time_ms | Mode        | Trust | Raw_Lat,Raw_Lon   | Trusted_Lat,Lon   | "
            "GPSAlt | Baro  |   K   | P (m²)"
        )
        print("-" * 102)
    elif args.output_format == "csv":
        print(",".join(TELEMETRY_FIELDS))

    try:
        for tick, rec in enumerate(sim.stream(steps=args.steps, interval_s=args.interval)):
            if args.scenario == "demo":
                # Update flags right after each tick so the next tick reflects the phase cleanly
                _apply_demo_scenario(sim, tick + 1)

            if csv_writer:
                csv_writer.writerow(rec)
                csv_file.flush()

            if args.output_format == "table":
                print(_format_table_row(rec, sim.last_alert), flush=True)
            elif args.output_format == "csv":
                print(sim.to_csv_line(rec), flush=True)
            else:
                print(json.dumps(rec), flush=True)
    except KeyboardInterrupt:
        print("\nSimulator stopped by user.")
    finally:
        if csv_file:
            csv_file.close()


if __name__ == "__main__":
    main()
