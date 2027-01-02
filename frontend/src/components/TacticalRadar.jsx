import React, { useEffect, useRef } from "react";
import { playRadarPing } from "../utils/navalAudio";

const EARTH_R = 6371000.0;

function latlonToLocal(lat, lon, refLat, refLon) {
  const cosRef = Math.max(Math.cos((refLat * Math.PI) / 180), 1e-6);
  return [
    (((lon - refLon) * Math.PI) / 180) * EARTH_R * cosRef,
    (((lat - refLat) * Math.PI) / 180) * EARTH_R,
  ];
}

function fitHiDpi(canvas) {
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const rect = canvas.getBoundingClientRect();
  const w = Math.max(10, Math.round(rect.width));
  const h = Math.max(10, Math.round(rect.height));
  const tw = Math.round(w * dpr);
  const th = Math.round(h * dpr);
  if (canvas.width !== tw || canvas.height !== th) {
    canvas.width = tw;
    canvas.height = th;
  }
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return { ctx, w, h };
}

export default function TacticalRadar({ history = [], latest = null, audioEnabled = true }) {
  const canvasRef = useRef(null);
  const dataRef = useRef({ history, latest, audioEnabled });
  const originRef = useRef(null);
  const sweepRef = useRef(0);
  const pingWaveRef = useRef(0); // 0..1 expanding visual ripple synced with sonar ping

  // Sync latest props into ref inside an effect (React concurrent-safe)
  useEffect(() => {
    dataRef.current = { history, latest, audioEnabled };
    if (!originRef.current && latest && latest.Trusted_Lat && latest.Trusted_Lon) {
      originRef.current = {
        lat: Number(latest.Trusted_Lat),
        lon: Number(latest.Trusted_Lon),
      };
    } else if (
      history.length <= 1 &&
      latest &&
      latest.Time_ms <= 1000 &&
      latest.Trusted_Lat
    ) {
      originRef.current = {
        lat: Number(latest.Trusted_Lat),
        lon: Number(latest.Trusted_Lon),
      };
    }
  }, [history, latest, audioEnabled]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    let rafId = 0;

    const drawFrame = () => {
      const { ctx, w, h } = fitHiDpi(canvas);
      const { history: hist, latest: cur } = dataRef.current;

      // Deep naval radial backdrop
      const bg = ctx.createRadialGradient(
        w / 2,
        h / 2,
        24,
        w / 2,
        h / 2,
        Math.max(w, h) * 0.65
      );
      bg.addColorStop(0, "#08192e");
      bg.addColorStop(1, "#040b16");
      ctx.fillStyle = bg;
      ctx.fillRect(0, 0, w, h);

      const cx = w / 2;
      const cy = h / 2;
      const outerPx = Math.min(w, h) * 0.41;

      // Subtle Cartesian background grid
      ctx.strokeStyle = "rgba(30, 60, 96, 0.24)";
      ctx.lineWidth = 1;
      for (let x = cx % 48; x < w; x += 48) {
        ctx.beginPath();
        ctx.moveTo(x, 0);
        ctx.lineTo(x, h);
        ctx.stroke();
      }
      for (let y = cy % 48; y < h; y += 48) {
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(w, y);
        ctx.stroke();
      }

      if (!hist.length || !cur) {
        ctx.fillStyle = "#7c97b8";
        ctx.font = "12px Consolas, monospace";
        ctx.textAlign = "center";
        ctx.fillText("AWAITING TELEMETRY FOR TACTICAL RADAR...", cx, cy);
        rafId = requestAnimationFrame(drawFrame);
        return;
      }

      const trail = hist.slice(-100);
      const refLat = originRef.current?.lat ?? Number(trail[0].Trusted_Lat);
      const refLon = originRef.current?.lon ?? Number(trail[0].Trusted_Lon);
      const [curE, curN] = latlonToLocal(
        Number(cur.Trusted_Lat),
        Number(cur.Trusted_Lon),
        refLat,
        refLon
      );

      let maxDist = 110;
      const trPts = [];
      const rawPts = [];

      for (const r of trail) {
        const [te, tn] = latlonToLocal(
          Number(r.Trusted_Lat),
          Number(r.Trusted_Lon),
          refLat,
          refLon
        );
        trPts.push([te, tn]);
        maxDist = Math.max(maxDist, Math.hypot(te - curE, tn - curN));

        if (r.Raw_Lat !== null && r.Raw_Lon !== null && r.Raw_Lat !== undefined && r.Raw_Lon !== undefined) {
          const [re, rn] = latlonToLocal(
            Number(r.Raw_Lat),
            Number(r.Raw_Lon),
            refLat,
            refLon
          );
          rawPts.push([re, rn]);
          maxDist = Math.max(maxDist, Math.hypot(re - curE, rn - curN));
        } else {
          rawPts.push(null);
        }
      }

      // Auto-scaling range ring intervals
      let ringStep = 50;
      let nRings = 3;
      if (maxDist >= 2800) {
        ringStep = 2000;
        nRings = 3;
      } else if (maxDist >= 1100) {
        ringStep = 1000;
        nRings = 3;
      } else if (maxDist >= 320) {
        ringStep = 250;
        nRings = 4;
      } else if (maxDist >= 140) {
        ringStep = 100;
        nRings = 4;
      }
      const outerM = ringStep * nRings;
      const scale = outerPx / outerM;
      const toXY = (e, n) => [cx + (e - curE) * scale, cy - (n - curN) * scale];

      // Subtle rotating radar sweep cone + synced sonar ping every full revolution
      if (!cur.Paused) {
        const nextAngle = sweepRef.current + 0.022;
        if (nextAngle >= Math.PI * 2) {
          sweepRef.current = nextAngle % (Math.PI * 2);
          pingWaveRef.current = 0.01;
          if (dataRef.current.audioEnabled) {
            playRadarPing();
          }
        } else {
          sweepRef.current = nextAngle;
        }
        if (pingWaveRef.current > 0) {
          pingWaveRef.current += 0.016;
          if (pingWaveRef.current > 1.0) pingWaveRef.current = 0;
        }
      }
      // Expanding visual sonar ping ring synced with audio ping
      if (pingWaveRef.current > 0 && pingWaveRef.current <= 1.0) {
        const pr = pingWaveRef.current * outerPx;
        const alpha = (1.0 - pingWaveRef.current) * 0.45;
        ctx.beginPath();
        ctx.arc(cx, cy, pr, 0, Math.PI * 2);
        ctx.strokeStyle = `rgba(0, 229, 160, ${alpha.toFixed(3)})`;
        ctx.lineWidth = 2.0;
        ctx.stroke();
      }
      ctx.save();
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.arc(cx, cy, outerPx, sweepRef.current - 0.42, sweepRef.current);
      ctx.closePath();
      const sw = ctx.createRadialGradient(cx, cy, 4, cx, cy, outerPx);
      sw.addColorStop(0, "rgba(0, 229, 160, 0.14)");
      sw.addColorStop(1, "rgba(0, 229, 160, 0.015)");
      ctx.fillStyle = sw;
      ctx.fill();
      // Leading sweep edge line
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.lineTo(
        cx + Math.cos(sweepRef.current) * outerPx,
        cy + Math.sin(sweepRef.current) * outerPx
      );
      ctx.strokeStyle = "rgba(0, 229, 160, 0.30)";
      ctx.lineWidth = 1.2;
      ctx.stroke();
      ctx.restore();

      // Concentric range rings
      ctx.font = "10px Consolas, monospace";
      ctx.textAlign = "left";
      for (let k = 1; k <= nRings; k++) {
        const rPx = ringStep * k * scale;
        ctx.beginPath();
        ctx.arc(cx, cy, rPx, 0, Math.PI * 2);
        ctx.strokeStyle =
          k === nRings ? "rgba(56, 189, 248, 0.36)" : "rgba(56, 189, 248, 0.18)";
        ctx.setLineDash(k === nRings ? [] : [3, 5]);
        ctx.lineWidth = 1;
        ctx.stroke();
        ctx.setLineDash([]);
        const lbl =
          ringStep * k >= 1000
            ? `${(ringStep * k) / 1000} km`
            : `${Math.round(ringStep * k)} m`;
        ctx.fillStyle = "rgba(125, 211, 252, 0.72)";
        ctx.fillText(lbl, cx + rPx * 0.7071 + 4, cy - rPx * 0.7071 - 3);
      }

      // Compass bearing crosshairs
      ctx.strokeStyle = "rgba(56, 189, 248, 0.16)";
      ctx.beginPath();
      ctx.moveTo(cx - outerPx, cy);
      ctx.lineTo(cx + outerPx, cy);
      ctx.moveTo(cx, cy - outerPx);
      ctx.lineTo(cx, cy + outerPx);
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

      // 1. Raw GPS Path (Red dashed line — breaks cleanly on null during jam)
      ctx.beginPath();
      let started = false;
      for (const p of rawPts) {
        if (!p) {
          started = false;
          continue;
        }
        const [px, py] = toXY(p[0], p[1]);
        if (!started) {
          ctx.moveTo(px, py);
          started = true;
        } else {
          ctx.lineTo(px, py);
        }
      }
      ctx.strokeStyle = "#ef4444";
      ctx.lineWidth = 2.1;
      ctx.setLineDash([6, 5]);
      ctx.stroke();
      ctx.setLineDash([]);

      // Small X markers on raw GPS fixes
      ctx.strokeStyle = "rgba(248, 113, 113, 0.74)";
      ctx.lineWidth = 1.2;
      for (let i = 0; i < rawPts.length; i += 2) {
        const p = rawPts[i];
        if (!p) continue;
        const [px, py] = toXY(p[0], p[1]);
        ctx.beginPath();
        ctx.moveTo(px - 2.5, py - 2.5);
        ctx.lineTo(px + 2.5, py + 2.5);
        ctx.moveTo(px + 2.5, py - 2.5);
        ctx.lineTo(px - 2.5, py + 2.5);
        ctx.stroke();
      }

      // 2. NAVSTRA Trusted Path (Glowing cyan/green solid line)
      if (trPts.length > 1) {
        ctx.beginPath();
        trPts.forEach((p, idx) => {
          const [px, py] = toXY(p[0], p[1]);
          if (idx === 0) ctx.moveTo(px, py);
          else ctx.lineTo(px, py);
        });
        ctx.strokeStyle = "rgba(0, 229, 160, 0.28)";
        ctx.lineWidth = 7.5;
        ctx.stroke();
        ctx.strokeStyle = "#00e5a0";
        ctx.lineWidth = 3.1;
        ctx.stroke();
      }

      // 3. Dynamic Uncertainty Bubble (P) Halo
      const bubbleP = Math.max(0, Number(cur.Bubble_P) || 0);
      const mode = String(cur.Mode || "GPS");
      const bStroke =
        mode === "GPS" ? "#38bdf8" : mode === "HYBRID" ? "#f59e0b" : "#ef4444";
      const bFill =
        mode === "GPS"
          ? "rgba(56, 189, 248, 0.18)"
          : mode === "HYBRID"
          ? "rgba(245, 158, 11, 0.20)"
          : "rgba(239, 68, 68, 0.22)";
      const trueRPx = Math.sqrt(bubbleP) * scale;
      const drawRPx = Math.max(
        12,
        Math.min(72, Math.max(trueRPx, 9 + Math.sqrt(bubbleP) * 2.5))
      );
      ctx.beginPath();
      ctx.arc(cx, cy, drawRPx, 0, Math.PI * 2);
      ctx.fillStyle = bFill;
      ctx.fill();
      ctx.strokeStyle = bStroke;
      ctx.lineWidth = 1.8;
      ctx.stroke();

      // 4. Spoof Jump Divergence Vector & Current Raw Fix Marker
      const residual = Number(cur.Residual_m) || 0;
      if (cur.Raw_Lat !== null && cur.Raw_Lon !== null && cur.Raw_Lat !== undefined && cur.Raw_Lon !== undefined) {
        const [re, rn] = latlonToLocal(
          Number(cur.Raw_Lat),
          Number(cur.Raw_Lon),
          refLat,
          refLon
        );
        const [rx, ry] = toXY(re, rn);
        if (residual > 40) {
          ctx.beginPath();
          ctx.moveTo(cx, cy);
          ctx.lineTo(rx, ry);
          ctx.strokeStyle = "#fbbf24";
          ctx.lineWidth = 1.9;
          ctx.setLineDash([4, 4]);
          ctx.stroke();
          ctx.setLineDash([]);

          const mx = (cx + rx) / 2;
          const my = (cy + ry) / 2;
          const dTxt =
            residual >= 1000
              ? `${(residual / 1000).toFixed(2)} km JUMP`
              : `${Math.round(residual)} m`;
          ctx.font = "bold 10px Consolas, monospace";
          const tw = ctx.measureText(dTxt).width + 10;
          ctx.fillStyle = "rgba(5, 12, 23, 0.88)";
          ctx.fillRect(mx - tw / 2, my - 9, tw, 17);
          ctx.fillStyle = "#fde68a";
          ctx.textAlign = "center";
          ctx.fillText(dTxt, mx, my + 3);
          ctx.textAlign = "left";
        }

        ctx.strokeStyle = "#ef4444";
        ctx.lineWidth = 2.4;
        ctx.beginPath();
        ctx.moveTo(rx - 6, ry - 6);
        ctx.lineTo(rx + 6, ry + 6);
        ctx.moveTo(rx + 6, ry - 6);
        ctx.lineTo(rx - 6, ry + 6);
        ctx.stroke();

        if (residual > 20) {
          ctx.fillStyle = "#fca5a5";
          ctx.font = "bold 10.5px Consolas, monospace";
          ctx.fillText(residual > 120 ? "SPOOFED GPS" : "RAW GPS", rx + 9, ry - 7);
        }
      }

      // 5. Current Trusted NAVSTRA Vessel Marker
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

      // 6. Corner Tactical HUD
      ctx.fillStyle = "rgba(5, 12, 23, 0.84)";
      ctx.fillRect(12, 12, 206, 56);
      ctx.strokeStyle = "#1c3657";
      ctx.lineWidth = 1;
      ctx.strokeRect(12, 12, 206, 56);
      ctx.fillStyle = "#7ea0c4";
      ctx.font = "10px Consolas, monospace";
      ctx.fillText(`ORIGIN: ${refLat.toFixed(4)}°N, ${refLon.toFixed(4)}°E`, 20, 29);
      ctx.fillText(
        `BUBBLE: ${bubbleP.toFixed(2)} m² (1σ ${Math.sqrt(bubbleP).toFixed(2)} m)`,
        20,
        44
      );
      ctx.fillStyle = "#9ec5e8";
      ctx.fillText(
        `RING: ${ringStep >= 1000 ? `${ringStep / 1000} km` : `${ringStep} m`} / step`,
        20,
        59
      );

      rafId = requestAnimationFrame(drawFrame);
    };

    rafId = requestAnimationFrame(drawFrame);
    return () => cancelAnimationFrame(rafId);
  }, []);

  const residualM = Number(latest?.Residual_m) || 0;
  const rawLost = latest && (latest.Raw_Lat === null || latest.Raw_Lat === undefined);
  let deltaLabel = "DELTA: 0.0 m";
  let deltaCls = "text-emerald-400";
  if (rawLost) {
    deltaLabel = "RAW GPS: LOST";
    deltaCls = "text-red-400 font-bold";
  } else if (residualM > 120) {
    deltaLabel = `SPOOF: ${Math.round(residualM).toLocaleString()} m`;
    deltaCls = "text-red-400 font-bold";
  } else if (latest?.Noise_Flag) {
    deltaLabel = `JITTER: ${residualM.toFixed(1)} m`;
    deltaCls = "text-amber-400 font-bold";
  } else if (latest) {
    deltaLabel = `DELTA: ${residualM.toFixed(1)} m`;
  }

  return (
    <div className="overflow-hidden rounded-xl border border-naval-border border-t-[3px] border-t-naval-cyan bg-naval-panel shadow-panel">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-naval-border bg-naval-bg px-4 py-2 font-mono">
        <span className="text-xs font-extrabold uppercase tracking-[0.11em] text-slate-200">
          🛰️ Live Dual-Path Tactical Radar — Raw GPS vs. NAVSTRA Trusted
        </span>
        <div className="flex flex-wrap items-center gap-3 text-[11px] text-slate-300">
          <span className="inline-flex items-center gap-1.5">
            <span className="inline-block w-3 border-t-2 border-dashed border-red-500" />
            Raw GPS
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="inline-block h-[3px] w-3 rounded bg-naval-green" />
            NAVSTRA
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="inline-block h-[3px] w-3 rounded bg-naval-cyan" />
            Bubble P
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="inline-block h-[3px] w-3 rounded bg-amber-400" />
            Spoof Vector
          </span>
        </div>
        <div className="tabular flex items-center gap-3 whitespace-nowrap text-[11px] text-sky-300/80">
          <span className={deltaCls}>{deltaLabel}</span>
          <span>HDG: {String(Math.round(Number(latest?.Heading_deg ?? 45))).padStart(3, "0")}°</span>
          <span>TRAIL: {Math.min(history.length, 100)} pts</span>
        </div>
      </div>
      <div className="relative h-[410px] w-full bg-[#040b16]">
        <canvas ref={canvasRef} className="block h-full w-full" />
      </div>
    </div>
  );
}
