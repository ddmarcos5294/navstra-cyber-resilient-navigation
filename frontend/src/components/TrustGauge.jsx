import React, { useMemo } from "react";

const CX = 160;
const CY = 162;
const R = 118;
const TICKS = [0, 20, 40, 60, 75, 100];

function polar(cx, cy, radius, deg) {
  const rad = (deg * Math.PI) / 180;
  return [cx + radius * Math.cos(rad), cy + radius * Math.sin(rad)];
}

function buildArc(startVal, endVal) {
  const clampedStart = Math.max(0, Math.min(100, startVal));
  const clampedEnd = Math.max(0, Math.min(100, endVal));
  const a0 = 180 + (clampedStart / 100) * 180;
  const a1 = 180 + (clampedEnd / 100) * 180;
  const [x0, y0] = polar(CX, CY, R, a0);
  const [x1, y1] = polar(CX, CY, R, a1);
  const large = a1 - a0 > 180 ? 1 : 0;
  return `M ${x0.toFixed(2)} ${y0.toFixed(2)} A ${R} ${R} 0 ${large} 1 ${x1.toFixed(2)} ${y1.toFixed(2)}`;
}

export default function TrustGauge({ value = 0, prevValue = null }) {
  const trust = Math.max(0, Math.min(100, Number(value) || 0));
  const prev = prevValue !== null && prevValue !== undefined ? Math.max(0, Math.min(100, Number(prevValue))) : trust;
  const delta = trust - prev;

  const { stroke, zoneLabel, deltaColor } = useMemo(() => {
    const color =
      trust < 40 ? "#ef4444" : trust < 75 ? "#f59e0b" : "#10b981";
    const zone =
      trust < 40
        ? "CRITICAL — UNTRUSTED GNSS"
        : trust < 75
        ? "DEGRADED — HYBRID FUSION"
        : "HIGH INTEGRITY — NOMINAL";
    const dCol =
      delta > 0.05 ? "#34d399" : delta < -0.05 ? "#f87171" : "#8fb0d3";
    return { stroke: color, zoneLabel: zone, deltaColor: dCol };
  }, [trust, delta]);

  const staticPaths = useMemo(() => {
    const [tx1, ty1] = polar(CX, CY, R - 16, 180 + 0.4 * 180);
    const [tx2, ty2] = polar(CX, CY, R + 16, 180 + 0.4 * 180);
    return {
      red: buildArc(0, 40),
      amber: buildArc(40, 75),
      green: buildArc(75, 100),
      thresh: { x1: tx1, y1: ty1, x2: tx2, y2: ty2 },
      ticks: TICKS.map((v) => {
        const [x, y] = polar(CX, CY, R + 24, 180 + (v / 100) * 180);
        return { v, x, y: y + 4 };
      }),
    };
  }, []);

  const valueArc = buildArc(0, Math.max(0.5, trust));

  return (
    <div className="flex h-[266px] flex-col items-center justify-center overflow-hidden rounded-xl border border-naval-border border-t-[3px] border-t-naval-cyan bg-gradient-to-b from-naval-panelAlt to-naval-panel px-3 py-2.5 shadow-panel">
      <div className="font-mono text-[11px] font-extrabold uppercase tracking-[0.14em] text-sky-200/90">
        Navigation Trust Score
      </div>
      <div
        className="mt-0.5 whitespace-nowrap font-mono text-[10px] font-bold tracking-[0.12em]"
        style={{ color: stroke }}
      >
        {zoneLabel}
      </div>

      <svg
        viewBox="0 0 320 206"
        className="h-[206px] w-full max-w-[330px]"
        role="img"
        aria-label={`Navigation Trust Score ${trust.toFixed(1)} out of 100`}
      >
        {/* Background Color Zones */}
        <path d={staticPaths.red} fill="none" stroke="rgba(239, 68, 68, 0.34)" strokeWidth="22" />
        <path d={staticPaths.amber} fill="none" stroke="rgba(245, 158, 11, 0.30)" strokeWidth="22" />
        <path d={staticPaths.green} fill="none" stroke="rgba(16, 185, 129, 0.30)" strokeWidth="22" />

        {/* Live Value Arc */}
        <path
          d={valueArc}
          fill="none"
          stroke={stroke}
          strokeWidth="14"
          strokeLinecap="round"
        />

        {/* Threshold Line at 40 */}
        <line
          x1={staticPaths.thresh.x1}
          y1={staticPaths.thresh.y1}
          x2={staticPaths.thresh.x2}
          y2={staticPaths.thresh.y2}
          stroke="#ff4d4f"
          strokeWidth="3"
        />

        {/* Scale Ticks */}
        <g fontFamily="Consolas, monospace" fontSize="11" fill="#8fb0d3">
          {staticPaths.ticks.map((t) => (
            <text
              key={t.v}
              x={t.x.toFixed(1)}
              y={t.y.toFixed(1)}
              textAnchor="middle"
            >
              {t.v}
            </text>
          ))}
        </g>

        {/* Center Readout */}
        <text
          x={CX}
          y="148"
          textAnchor="middle"
          fontFamily="Consolas, monospace"
          fontSize="44"
          fontWeight="800"
          fill="#f1f5f9"
          style={{ fontVariantNumeric: "tabular-nums" }}
        >
          {trust.toFixed(1)}
        </text>
        <text
          x={CX}
          y="169"
          textAnchor="middle"
          fontFamily="Consolas, monospace"
          fontSize="10.5"
          fill="#7ea0c4"
          letterSpacing="1.6"
        >
          OUT OF 100
        </text>
        <text
          x={CX}
          y="191"
          textAnchor="middle"
          fontFamily="Consolas, monospace"
          fontSize="13"
          fontWeight="700"
          fill={deltaColor}
          style={{ fontVariantNumeric: "tabular-nums" }}
        >
          {`Δ ${delta >= 0 ? "+" : ""}${delta.toFixed(1)}`}
        </text>
      </svg>
    </div>
  );
}
