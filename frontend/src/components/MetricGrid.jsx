import React from "react";

const ACCENT_MAP = {
  green: "border-t-emerald-500",
  amber: "border-t-amber-500",
  red: "border-t-red-500",
  cyan: "border-t-naval-cyan",
};

function MetricCard({ label, children, subLeft, subRight, subLeftClass = "", accent = "cyan" }) {
  return (
    <div
      className={`flex h-[127px] flex-col justify-between overflow-hidden rounded-xl border border-naval-border border-t-[3px] bg-gradient-to-b from-naval-panelAlt to-naval-panel px-4 py-3 shadow-panel ${
        ACCENT_MAP[accent] || ACCENT_MAP.cyan
      }`}
    >
      <div className="truncate font-mono text-[11px] font-bold uppercase tracking-[0.11em] text-naval-muted">
        {label}
      </div>
      <div className="min-w-0">{children}</div>
      <div className="tabular flex items-center justify-between gap-2 overflow-hidden whitespace-nowrap font-mono text-[11px] text-slate-400">
        <span className={`truncate ${subLeftClass}`}>{subLeft}</span>
        <span className="shrink-0">{subRight}</span>
      </div>
    </div>
  );
}

export default function MetricGrid({
  latest,
  prev,
  timeToAlertS,
  spoofEventCount = 0,
  isMeasuringTta = false,
}) {
  // Safe defaults before first packet arrives
  const trustedLat = latest ? Number(latest.Trusted_Lat) : null;
  const trustedLon = latest ? Number(latest.Trusted_Lon) : null;
  const rawLat = latest ? latest.Raw_Lat : null;
  const residualM = latest ? Number(latest.Residual_m || 0) : 0;

  const kGain = latest ? Number(latest.Kalman_Gain) : null;
  const prevK = prev ? Number(prev.Kalman_Gain) : kGain;
  const dk = kGain !== null && prevK !== null ? kGain - prevK : 0;

  const bubbleP = latest ? Number(latest.Bubble_P) : null;
  const bubbleR = bubbleP !== null ? Math.sqrt(Math.max(0, bubbleP)) : 0;

  const baroAlt = latest ? Number(latest.Baro_Alt) : null;
  const gpsAlt = latest ? latest.GPS_Alt : null;
  const altDiff =
    gpsAlt !== null && baroAlt !== null ? Number(gpsAlt) - baroAlt : null;

  // Card 1: Trusted Lat / Lon styling
  let posAccent = "green";
  let posSubL = "ΔRAW: 0.0 m";
  let posSubLCls = "font-bold text-emerald-400";
  let posSubR = "WGS84";
  if (!latest) {
    posAccent = "cyan";
    posSubL = "WAITING";
    posSubLCls = "text-naval-muted";
    posSubR = "—";
  } else if (rawLat === null) {
    posAccent = "red";
    posSubL = "RAW: SIGNAL LOST";
    posSubLCls = "font-bold text-red-400";
    posSubR = "DR HOLD";
  } else if (residualM > 120) {
    posAccent = "red";
    posSubL = `ΔRAW: ${Math.round(residualM).toLocaleString()} m`;
    posSubLCls = "font-bold text-red-400";
    posSubR = "REJECTED";
  } else if (latest.Noise_Flag || latest.Mode === "HYBRID") {
    posAccent = "amber";
    posSubL = `ΔRAW: ${residualM.toFixed(1)} m`;
    posSubLCls = "font-bold text-amber-400";
    posSubR = "FILTERED";
  } else {
    posSubL = `ΔRAW: ${residualM.toFixed(1)} m`;
  }

  // Card 2: Kalman Gain (K) styling
  let kAccent = "green";
  let kSubL = "HIGH WEIGHT";
  let kSubLCls = "font-bold text-emerald-400";
  if (kGain === null) {
    kAccent = "cyan";
    kSubL = "WAITING";
    kSubLCls = "text-naval-muted";
  } else if (kGain === 0) {
    kAccent = "red";
    kSubL = "GATED (0.000)";
    kSubLCls = "font-bold text-red-400";
  } else if (kGain < 0.45) {
    kAccent = "amber";
    kSubL = "LOW WEIGHT";
    kSubLCls = "font-bold text-amber-400";
  }

  // Card 3: Bubble P (m²) styling
  let pAccent = "green";
  let pSubL = "TIGHT LOCK";
  let pSubLCls = "font-bold text-emerald-400";
  if (bubbleP === null) {
    pAccent = "cyan";
    pSubL = "WAITING";
    pSubLCls = "text-naval-muted";
  } else if (bubbleP >= 45) {
    pAccent = "red";
    pSubL = "EXPANDING DRIFT";
    pSubLCls = "font-bold text-red-400";
  } else if (bubbleP >= 12) {
    pAccent = "amber";
    pSubL = "ELEVATED";
    pSubLCls = "font-bold text-amber-400";
  }

  // Card 4: Baro Altitude vs GPS Alt styling
  let baroAccent = "cyan";
  let baroSubL = "GPS: —";
  let baroSubLCls = "text-naval-muted";
  let baroSubR = "BARO REF";
  if (latest) {
    if (gpsAlt === null) {
      baroAccent = "cyan";
      baroSubL = "GPS ALT: LOST";
      baroSubLCls = "font-bold text-red-400";
      baroSubR = "BARO REF";
    } else if (altDiff !== null) {
      baroSubL = `GPS: ${Number(gpsAlt).toFixed(1)} m`;
      baroSubR = `Δ ${altDiff >= 0 ? "+" : ""}${altDiff.toFixed(1)} m`;
      if (Math.abs(altDiff) > 40) {
        baroAccent = "red";
        baroSubLCls = "font-bold text-red-400";
      } else if (Math.abs(altDiff) > 8) {
        baroAccent = "amber";
        baroSubLCls = "font-bold text-amber-400";
      } else {
        baroAccent = "cyan";
        baroSubLCls = "font-bold text-emerald-400";
      }
    }
  }

  // Card 5: Time-to-Alert (s)
  let ttaDisplay = "—";
  let ttaAccent = "cyan";
  let ttaSubL = "Trigger S or J";
  let ttaSubLCls = "";
  if (timeToAlertS !== null && timeToAlertS !== undefined) {
    ttaDisplay = `${Number(timeToAlertS).toFixed(2)} s`;
    ttaAccent = timeToAlertS > 1.5 ? "amber" : "green";
    ttaSubL = "LAST DETECTION";
    ttaSubLCls = "font-bold text-emerald-400";
  } else if (isMeasuringTta) {
    ttaDisplay = "MEASURING";
    ttaAccent = "amber";
    ttaSubL = "AWAITING TRUST < 40";
    ttaSubLCls = "font-bold text-amber-400";
  }

  // Card 6: Total Spoofing Events Detected
  const spAccent = spoofEventCount > 0 ? "red" : "cyan";
  const spSubL = spoofEventCount > 0 ? "ANOMALIES LOGGED" : "MONITORING";
  const spSubLCls =
    spoofEventCount > 0 ? "font-bold text-red-400" : "font-bold text-emerald-400";

  return (
    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 lg:grid-rows-2">
      {/* 1. Trusted Lat / Lon */}
      <MetricCard
        label="Trusted Lat / Lon"
        subLeft={posSubL}
        subLeftClass={posSubLCls}
        subRight={posSubR}
        accent={posAccent}
      >
        <div className="tabular font-mono text-[1.08rem] font-extrabold leading-[1.35] text-slate-100">
          {trustedLat !== null && trustedLon !== null ? (
            <>
              <div>{trustedLat.toFixed(6)}° N</div>
              <div>{trustedLon.toFixed(6)}° E</div>
            </>
          ) : (
            "—"
          )}
        </div>
      </MetricCard>

      {/* 2. Kalman Gain (K) */}
      <MetricCard
        label="Kalman Gain (K)"
        subLeft={kSubL}
        subLeftClass={kSubLCls}
        subRight={kGain !== null ? `Δ ${dk >= 0 ? "+" : ""}${dk.toFixed(3)}` : "—"}
        accent={kAccent}
      >
        <div className="tabular truncate font-mono text-[1.72rem] font-extrabold leading-tight text-slate-100">
          {kGain !== null ? kGain.toFixed(3) : "—"}
        </div>
      </MetricCard>

      {/* 3. Uncertainty Bubble (P in m²) */}
      <MetricCard
        label="Uncertainty Bubble (P)"
        subLeft={pSubL}
        subLeftClass={pSubLCls}
        subRight={bubbleP !== null ? `1σ: ${bubbleR.toFixed(2)} m` : "—"}
        accent={pAccent}
      >
        <div className="tabular truncate font-mono text-[1.72rem] font-extrabold leading-tight text-slate-100">
          {bubbleP !== null ? (
            <>
              {bubbleP.toFixed(2)}
              <span className="ml-1 text-sm font-semibold text-sky-300/80">m²</span>
            </>
          ) : (
            "—"
          )}
        </div>
      </MetricCard>

      {/* 4. Baro Altitude (BaroAlt vs GPS Alt) */}
      <MetricCard
        label="Baro Altitude (BaroAlt)"
        subLeft={baroSubL}
        subLeftClass={baroSubLCls}
        subRight={baroSubR}
        accent={baroAccent}
      >
        <div className="tabular truncate font-mono text-[1.72rem] font-extrabold leading-tight text-slate-100">
          {baroAlt !== null ? (
            <>
              {baroAlt.toFixed(2)}
              <span className="ml-1 text-sm font-semibold text-sky-300/80">m</span>
            </>
          ) : (
            "—"
          )}
        </div>
      </MetricCard>

      {/* 5. Time-to-Alert (s) */}
      <MetricCard
        label="Time-to-Alert (s)"
        subLeft={ttaSubL}
        subLeftClass={ttaSubLCls}
        subRight="Trust < 40"
        accent={ttaAccent}
      >
        <div className="tabular truncate font-mono text-[1.72rem] font-extrabold leading-tight text-slate-100">
          {ttaDisplay}
        </div>
      </MetricCard>

      {/* 6. Spoofing Events Detected */}
      <MetricCard
        label="Spoofing Events Detected"
        subLeft={spSubL}
        subLeftClass={spSubLCls}
        subRight="EDGE-TRIGGER"
        accent={spAccent}
      >
        <div className="tabular truncate font-mono text-[1.72rem] font-extrabold leading-tight text-slate-100">
          {spoofEventCount}
        </div>
      </MetricCard>
    </div>
  );
}
