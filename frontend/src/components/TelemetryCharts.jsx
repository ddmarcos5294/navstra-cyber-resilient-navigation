import React, { useEffect, useRef } from "react";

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

function get60sWindow(history) {
  if (!history.length) return [];
  const latestMs = Number(history[history.length - 1].Time_ms) || 0;
  const cutoff = Math.max(0, latestMs - 60000);
  return history.filter((r) => (Number(r.Time_ms) || 0) >= cutoff);
}

function nearestSample(meta, mouseX) {
  if (!meta || !meta.rows.length) return null;
  const t = meta.tMin + ((mouseX - meta.padL) / meta.pw) * (meta.tMax - meta.tMin);
  let best = meta.rows[0];
  let bestD = Infinity;
  for (const r of meta.rows) {
    const d = Math.abs((Number(r.Time_ms) || 0) / 1000 - t);
    if (d < bestD) {
      bestD = d;
      best = r;
    }
  }
  return best;
}

function updateTooltipContent(el, heading, rows) {
  el.replaceChildren();
  const titleEl = document.createElement("div");
  titleEl.style.fontWeight = "700";
  titleEl.textContent = heading;
  el.appendChild(titleEl);
  for (const row of rows) {
    const line = document.createElement("div");
    line.style.color = row.color;
    line.textContent = row.text;
    el.appendChild(line);
  }
}

export default function TelemetryCharts({ history = [], latest = null }) {
  const kalmanCanvasRef = useRef(null);
  const baroCanvasRef = useRef(null);
  const kalmanTtRef = useRef(null);
  const baroTtRef = useRef(null);

  const dataRef = useRef(history);
  const kalmanHoverRef = useRef(null);
  const baroHoverRef = useRef(null);
  const kalmanMetaRef = useRef(null);
  const baroMetaRef = useRef(null);

  useEffect(() => {
    dataRef.current = history;
  }, [history]);

  useEffect(() => {
    const kCanvas = kalmanCanvasRef.current;
    const bCanvas = baroCanvasRef.current;
    if (!kCanvas || !bCanvas) return;

    let rafId = 0;

    const drawKalman = () => {
      const { ctx, w, h } = fitHiDpi(kCanvas);
      ctx.fillStyle = "#060f1e";
      ctx.fillRect(0, 0, w, h);

      const rows = get60sWindow(dataRef.current);
      const padL = 46;
      const padR = 48;
      const padT = 18;
      const padB = 34;
      const pw = Math.max(10, w - padL - padR);
      const ph = Math.max(10, h - padT - padB);

      const tMin = rows.length ? Number(rows[0].Time_ms) / 1000 : 0;
      const tMax = rows.length
        ? Math.max(tMin + 5, Number(rows[rows.length - 1].Time_ms) / 1000 + 0.5)
        : 60;
      const pMax = rows.length
        ? Math.max(60, Math.max(...rows.map((r) => Number(r.Bubble_P) || 0)) * 1.18)
        : 60;

      const xOf = (t) => padL + ((t - tMin) / (tMax - tMin)) * pw;
      const yK = (k) => padT + ph - ((k + 0.05) / 1.13) * ph;
      const yP = (p) => padT + ph - (p / pMax) * ph;
      kalmanMetaRef.current = { rows, padL, padT, pw, ph, tMin, tMax };

      // Merged shaded HYBRID / DEAD RECKON bands
      if (rows.length) {
        let sIdx = 0;
        for (let i = 1; i <= rows.length; i++) {
          if (i === rows.length || rows[i].Mode !== rows[sIdx].Mode) {
            const m = rows[sIdx].Mode;
            if (m === "HYBRID" || m === "DEAD RECKON") {
              const x0 = xOf(Number(rows[sIdx].Time_ms) / 1000);
              const x1 = xOf(Number(rows[i - 1].Time_ms) / 1000 + 0.5);
              ctx.fillStyle =
                m === "HYBRID"
                  ? "rgba(245, 158, 11, 0.13)"
                  : "rgba(239, 68, 68, 0.17)";
              ctx.fillRect(x0, padT, Math.max(2, x1 - x0), ph);
            }
            sIdx = i;
          }
        }
      }

      // Grid & Dual Y-Axis Labels
      ctx.strokeStyle = "#132944";
      ctx.lineWidth = 1;
      ctx.font = "10px Consolas, monospace";
      for (let k = 0; k <= 1.001; k += 0.2) {
        const y = yK(k);
        ctx.beginPath();
        ctx.moveTo(padL, y);
        ctx.lineTo(padL + pw, y);
        ctx.stroke();

        ctx.fillStyle = "#7dd3fc";
        ctx.textAlign = "right";
        ctx.fillText(k.toFixed(1), padL - 6, y + 3);

        ctx.fillStyle = "#fdba74";
        ctx.textAlign = "left";
        ctx.fillText(String(Math.round(k * pMax)), padL + pw + 6, y + 3);
      }

      // X-Axis Time Labels
      ctx.fillStyle = "#7ea0c4";
      ctx.textAlign = "center";
      for (let i = 0; i <= 4; i++) {
        const tv = tMin + (tMax - tMin) * (i / 4);
        ctx.fillText(`${tv.toFixed(0)}s`, xOf(tv), h - 14);
      }
      ctx.fillText("Mission Time (s)", padL + pw / 2, h - 2);

      // K = 0.00 reference floor line
      ctx.strokeStyle = "rgba(248, 113, 113, 0.55)";
      ctx.setLineDash([4, 4]);
      ctx.beginPath();
      ctx.moveTo(padL, yK(0));
      ctx.lineTo(padL + pw, yK(0));
      ctx.stroke();
      ctx.setLineDash([]);

      if (rows.length > 1) {
        // Bubble P (m²) curve + translucent area
        ctx.beginPath();
        rows.forEach((r, i) => {
          const x = xOf(Number(r.Time_ms) / 1000);
          const y = yP(Number(r.Bubble_P) || 0);
          if (i === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        });
        ctx.strokeStyle = "#fb923c";
        ctx.lineWidth = 2.2;
        ctx.stroke();
        ctx.lineTo(xOf(Number(rows[rows.length - 1].Time_ms) / 1000), padT + ph);
        ctx.lineTo(xOf(Number(rows[0].Time_ms) / 1000), padT + ph);
        ctx.closePath();
        ctx.fillStyle = "rgba(251, 146, 60, 0.14)";
        ctx.fill();

        // Kalman Gain K curve
        ctx.beginPath();
        rows.forEach((r, i) => {
          const x = xOf(Number(r.Time_ms) / 1000);
          const y = yK(Number(r.Kalman_Gain) || 0);
          if (i === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        });
        ctx.strokeStyle = "#38bdf8";
        ctx.lineWidth = 2.6;
        ctx.stroke();
      } else if (rows.length === 1) {
        const r = rows[0];
        const x = xOf(Number(r.Time_ms) / 1000);
        ctx.fillStyle = "#fb923c";
        ctx.beginPath(); ctx.arc(x, yP(Number(r.Bubble_P) || 0), 4, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = "#38bdf8";
        ctx.beginPath(); ctx.arc(x, yK(Number(r.Kalman_Gain) || 0), 4, 0, Math.PI * 2); ctx.fill();
      }

      // Hover crosshair
      const hx = kalmanHoverRef.current;
      if (hx !== null && hx >= padL && hx <= padL + pw && rows.length) {
        ctx.strokeStyle = "rgba(255, 255, 255, 0.30)";
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(hx, padT);
        ctx.lineTo(hx, padT + ph);
        ctx.stroke();
      }
    };

    const drawBaro = () => {
      const { ctx, w, h } = fitHiDpi(bCanvas);
      ctx.fillStyle = "#060f1e";
      ctx.fillRect(0, 0, w, h);

      const rows = get60sWindow(dataRef.current);
      const padL = 46;
      const padR = 18;
      const padT = 18;
      const padB = 34;
      const pw = Math.max(10, w - padL - padR);
      const ph = Math.max(10, h - padT - padB);

      const tMin = rows.length ? Number(rows[0].Time_ms) / 1000 : 0;
      const tMax = rows.length
        ? Math.max(tMin + 5, Number(rows[rows.length - 1].Time_ms) / 1000 + 0.5)
        : 60;

      const alts = [];
      for (const r of rows) {
        alts.push(Number(r.Baro_Alt) || 0);
        if (r.GPS_Alt !== null && r.GPS_Alt !== undefined) alts.push(Number(r.GPS_Alt));
      }

      // Locked nominal range [-1, 6 m] to prevent tick jitter; expands in 5 m steps on spoof
      let yMin = -1;
      let yMax = 6;
      if (alts.length) {
        const lo = Math.min(...alts);
        const hi = Math.max(...alts);
        if (lo < -1 || hi > 6) {
          const pad = Math.max(3, (hi - lo) * 0.14);
          yMin = Math.floor((lo - pad) / 5) * 5;
          yMax = Math.ceil((hi + pad) / 5) * 5;
        }
      }

      const xOf = (t) => padL + ((t - tMin) / (tMax - tMin)) * pw;
      const yOf = (a) => padT + ph - ((a - yMin) / Math.max(0.1, yMax - yMin)) * ph;
      baroMetaRef.current = { rows, padL, padT, pw, ph, tMin, tMax };

      // Crimson ALT SPOOF highlight bands (|GPS_Alt - Baro_Alt| > 40 m)
      if (rows.length) {
        let inSp = false;
        let sX = 0;
        for (const r of rows) {
          const mm =
            r.GPS_Alt !== null &&
            r.GPS_Alt !== undefined &&
            Math.abs(Number(r.GPS_Alt) - Number(r.Baro_Alt)) > 40;
          if (mm && !inSp) {
            inSp = true;
            sX = xOf(Number(r.Time_ms) / 1000);
          } else if (!mm && inSp) {
            inSp = false;
            ctx.fillStyle = "rgba(239, 68, 68, 0.17)";
            ctx.fillRect(sX, padT, Math.max(2, xOf(Number(r.Time_ms) / 1000) - sX), ph);
          }
        }
        if (inSp) {
          const ex = xOf(Number(rows[rows.length - 1].Time_ms) / 1000 + 0.5);
          ctx.fillStyle = "rgba(239, 68, 68, 0.17)";
          ctx.fillRect(sX, padT, Math.max(2, ex - sX), ph);
          ctx.fillStyle = "#fca5a5";
          ctx.font = "bold 10px Consolas, monospace";
          ctx.textAlign = "left";
          ctx.fillText("ALT SPOOF", sX + 4, padT + 12);
        }
      }

      // Grid & Axis Labels
      ctx.strokeStyle = "#132944";
      ctx.lineWidth = 1;
      ctx.font = "10px Consolas, monospace";
      for (let i = 0; i <= 4; i++) {
        const val = yMin + (yMax - yMin) * (i / 4);
        const y = yOf(val);
        ctx.beginPath();
        ctx.moveTo(padL, y);
        ctx.lineTo(padL + pw, y);
        ctx.stroke();

        ctx.fillStyle = "#9ec5e8";
        ctx.textAlign = "right";
        ctx.fillText(`${val.toFixed(0)}m`, padL - 6, y + 3);
      }
      ctx.fillStyle = "#7ea0c4";
      ctx.textAlign = "center";
      for (let i = 0; i <= 4; i++) {
        const tv = tMin + (tMax - tMin) * (i / 4);
        ctx.fillText(`${tv.toFixed(0)}s`, xOf(tv), h - 14);
      }
      ctx.fillText("Mission Time (s)", padL + pw / 2, h - 2);

      if (rows.length > 1) {
        // BME280 Barometric Altitude (steady emerald green)
        ctx.beginPath();
        rows.forEach((r, i) => {
          const x = xOf(Number(r.Time_ms) / 1000);
          const y = yOf(Number(r.Baro_Alt) || 0);
          if (i === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        });
        ctx.strokeStyle = "#00e5a0";
        ctx.lineWidth = 2.5;
        ctx.stroke();

        // GPS Altitude (breaks cleanly on null during jam_active)
        ctx.beginPath();
        let started = false;
        for (const r of rows) {
          if (r.GPS_Alt === null || r.GPS_Alt === undefined) {
            started = false;
            continue;
          }
          const x = xOf(Number(r.Time_ms) / 1000);
          const y = yOf(Number(r.GPS_Alt));
          if (!started) {
            ctx.moveTo(x, y);
            started = true;
          } else {
            ctx.lineTo(x, y);
          }
        }
        ctx.strokeStyle = "#f87171";
        ctx.lineWidth = 2.2;
        ctx.stroke();
      } else if (rows.length === 1) {
        const r = rows[0];
        const x = xOf(Number(r.Time_ms) / 1000);
        ctx.fillStyle = "#00e5a0";
        ctx.beginPath(); ctx.arc(x, yOf(Number(r.Baro_Alt) || 0), 4, 0, Math.PI * 2); ctx.fill();
        if (r.GPS_Alt !== null && r.GPS_Alt !== undefined) {
          ctx.fillStyle = "#f87171";
          ctx.beginPath(); ctx.arc(x, yOf(Number(r.GPS_Alt)), 4, 0, Math.PI * 2); ctx.fill();
        }
      }

      // Hover crosshair
      const hx = baroHoverRef.current;
      if (hx !== null && hx >= padL && hx <= padL + pw && rows.length) {
        ctx.strokeStyle = "rgba(255, 255, 255, 0.30)";
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(hx, padT);
        ctx.lineTo(hx, padT + ph);
        ctx.stroke();
      }
    };

    const tick = () => {
      drawKalman();
      drawBaro();
      rafId = requestAnimationFrame(tick);
    };
    rafId = requestAnimationFrame(tick);

    // Direct DOM hover listeners (zero React re-renders!)
    const onKalmanMove = (e) => {
      const meta = kalmanMetaRef.current;
      const tt = kalmanTtRef.current;
      if (!meta || !tt) return;
      const rect = kCanvas.getBoundingClientRect();
      const mx = e.clientX - rect.left;
      if (mx < meta.padL || mx > meta.padL + meta.pw || !meta.rows.length) {
        kalmanHoverRef.current = null;
        tt.style.display = "none";
        return;
      }
      kalmanHoverRef.current = mx;
      const r = nearestSample(meta, mx);
      if (!r) return;
      updateTooltipContent(
        tt,
        `${(Number(r.Time_ms) / 1000).toFixed(1)}s (${r.Mode})`,
        [
          { color: "#38bdf8", text: `K: ${Number(r.Kalman_Gain).toFixed(3)}` },
          { color: "#fb923c", text: `P: ${Number(r.Bubble_P).toFixed(2)} m²` },
        ]
      );
      tt.style.display = "block";
      tt.style.left = `${Math.max(8, mx + 12 + 150 > rect.width ? mx - 154 : mx + 12)}px`;
      tt.style.top = "12px";
    };
    const onKalmanLeave = () => {
      kalmanHoverRef.current = null;
      if (kalmanTtRef.current) kalmanTtRef.current.style.display = "none";
    };

    const onBaroMove = (e) => {
      const meta = baroMetaRef.current;
      const tt = baroTtRef.current;
      if (!meta || !tt) return;
      const rect = bCanvas.getBoundingClientRect();
      const mx = e.clientX - rect.left;
      if (mx < meta.padL || mx > meta.padL + meta.pw || !meta.rows.length) {
        baroHoverRef.current = null;
        tt.style.display = "none";
        return;
      }
      baroHoverRef.current = mx;
      const r = nearestSample(meta, mx);
      if (!r) return;
      const gStr =
        r.GPS_Alt === null || r.GPS_Alt === undefined
          ? "LOST"
          : `${Number(r.GPS_Alt).toFixed(2)} m`;
      const dStr =
        r.GPS_Alt === null || r.GPS_Alt === undefined
          ? "—"
          : `${(Number(r.GPS_Alt) - Number(r.Baro_Alt)).toFixed(1)} m`;
      updateTooltipContent(tt, `${(Number(r.Time_ms) / 1000).toFixed(1)}s`, [
        { color: "#00e5a0", text: `Baro: ${Number(r.Baro_Alt).toFixed(2)} m` },
        { color: "#f87171", text: `GPS: ${gStr}` },
        { color: "#9ec5e8", text: `ΔAlt: ${dStr}` },
      ]);
      tt.style.display = "block";
      tt.style.left = `${Math.max(8, mx + 12 + 150 > rect.width ? mx - 154 : mx + 12)}px`;
      tt.style.top = "12px";
    };
    const onBaroLeave = () => {
      baroHoverRef.current = null;
      if (baroTtRef.current) baroTtRef.current.style.display = "none";
    };

    kCanvas.addEventListener("mousemove", onKalmanMove);
    kCanvas.addEventListener("mouseleave", onKalmanLeave);
    bCanvas.addEventListener("mousemove", onBaroMove);
    bCanvas.addEventListener("mouseleave", onBaroLeave);

    return () => {
      cancelAnimationFrame(rafId);
      kCanvas.removeEventListener("mousemove", onKalmanMove);
      kCanvas.removeEventListener("mouseleave", onKalmanLeave);
      bCanvas.removeEventListener("mousemove", onBaroMove);
      bCanvas.removeEventListener("mouseleave", onBaroLeave);
    };
  }, []);

  // Header status chip for Barometric Cross-Check
  let baroChipText = "Δ 0.0 m";
  let baroChipCls = "text-emerald-400";
  if (latest) {
    if (latest.GPS_Alt === null || latest.GPS_Alt === undefined) {
      baroChipText = "GPS LOST";
      baroChipCls = "text-red-400 font-bold";
    } else {
      const ad = Math.abs(Number(latest.GPS_Alt) - Number(latest.Baro_Alt));
      baroChipText = `Δ ${ad.toFixed(1)} m`;
      if (ad > 40) baroChipCls = "text-red-400 font-bold";
      else if (ad > 8) baroChipCls = "text-amber-400 font-bold";
    }
  }

  return (
    <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
      {/* Kalman Filter Dynamics */}
      <div className="overflow-hidden rounded-xl border border-naval-border border-t-[3px] border-t-naval-cyan bg-naval-panel shadow-panel">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-naval-border bg-naval-bg px-4 py-2 font-mono">
          <span className="text-xs font-extrabold uppercase tracking-[0.10em] text-slate-200">
            📈 Kalman Filter Dynamics (60s)
          </span>
          <div className="flex items-center gap-3 text-[11px] text-slate-300">
            <span className="inline-flex items-center gap-1.5">
              <span className="inline-block h-[3px] w-3 rounded bg-naval-cyan" />
              Kalman K
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="inline-block h-[3px] w-3 rounded bg-naval-coral" />
              Bubble P (m²)
            </span>
          </div>
        </div>
        <div className="relative h-[270px] w-full bg-[#060f1e]">
          <canvas ref={kalmanCanvasRef} className="block h-full w-full cursor-crosshair" />
          <div
            ref={kalmanTtRef}
            className="pointer-events-none absolute z-10 hidden whitespace-nowrap rounded-md border border-naval-borderBright bg-naval-bg/95 px-2.5 py-1.5 font-mono text-[11px] leading-snug text-slate-100 shadow-lg"
          />
        </div>
      </div>

      {/* Barometric Cross-Check */}
      <div className="overflow-hidden rounded-xl border border-naval-border border-t-[3px] border-t-naval-cyan bg-naval-panel shadow-panel">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-naval-border bg-naval-bg px-4 py-2 font-mono">
          <span className="text-xs font-extrabold uppercase tracking-[0.10em] text-slate-200">
            🌡️ Barometric Cross-Check (60s)
          </span>
          <div className="flex items-center gap-3 text-[11px] text-slate-300">
            <span className="inline-flex items-center gap-1.5">
              <span className="inline-block h-[3px] w-3 rounded bg-naval-green" />
              BME280 Baro
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="inline-block h-[3px] w-3 rounded bg-red-400" />
              GPS Alt
            </span>
            <span className={`tabular ${baroChipCls}`}>{baroChipText}</span>
          </div>
        </div>
        <div className="relative h-[270px] w-full bg-[#060f1e]">
          <canvas ref={baroCanvasRef} className="block h-full w-full cursor-crosshair" />
          <div
            ref={baroTtRef}
            className="pointer-events-none absolute z-10 hidden whitespace-nowrap rounded-md border border-naval-borderBright bg-naval-bg/95 px-2.5 py-1.5 font-mono text-[11px] leading-snug text-slate-100 shadow-lg"
          />
        </div>
      </div>
    </div>
  );
}
