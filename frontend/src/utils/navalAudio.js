/**
 * NAVSTRA v3.0 — Web Audio API Naval CIC Sound Synthesizer
 * ========================================================
 * Zero external audio files — 100% offline procedural synthesis:
 *   - playRadarPing()    : Crisp submarine sonar ping (triggered per sweep)
 *   - playAttackBuzzer() : Dual-tone warship bridge klaxon (spoof/jam alert)
 */

let audioCtx = null;

function getContext() {
  if (typeof window === "undefined") return null;
  const Ctx = window.AudioContext || window.webkitAudioContext;
  if (!Ctx) return null;
  if (!audioCtx) {
    try {
      audioCtx = new Ctx();
    } catch {
      return null;
    }
  }
  return audioCtx;
}

/**
 * Unlock/resume AudioContext on first user interaction (browser autoplay policy).
 */
export function unlockAudio() {
  const ctx = getContext();
  if (!ctx) return false;
  if (ctx.state === "suspended") {
    ctx.resume().catch(() => {});
  }
  return ctx.state === "running";
}

/**
 * Play a subtle naval submarine sonar ping when the radar beam completes a sweep.
 */
export function playRadarPing(volume = 0.08) {
  const ctx = getContext();
  if (!ctx || ctx.state !== "running") return;

  const now = ctx.currentTime;

  // Primary sine ping (1180 Hz)
  const osc1 = ctx.createOscillator();
  const gain1 = ctx.createGain();
  osc1.type = "sine";
  osc1.frequency.setValueAtTime(1180, now);
  osc1.frequency.exponentialRampToValueAtTime(1120, now + 0.65);

  gain1.gain.setValueAtTime(0.0001, now);
  gain1.gain.linearRampToValueAtTime(volume, now + 0.008);
  gain1.gain.exponentialRampToValueAtTime(0.0001, now + 0.65);

  osc1.connect(gain1);
  gain1.connect(ctx.destination);
  osc1.start(now);
  osc1.stop(now + 0.68);

  // Subtle harmonic overtone (2360 Hz) for metallic sonar shimmer
  const osc2 = ctx.createOscillator();
  const gain2 = ctx.createGain();
  osc2.type = "sine";
  osc2.frequency.setValueAtTime(2360, now);

  gain2.gain.setValueAtTime(0.0001, now);
  gain2.gain.linearRampToValueAtTime(volume * 0.14, now + 0.006);
  gain2.gain.exponentialRampToValueAtTime(0.0001, now + 0.30);

  osc2.connect(gain2);
  gain2.connect(ctx.destination);
  osc2.start(now);
  osc2.stop(now + 0.32);
}

/**
 * Play a sharp dual-tone naval CIC attack/spoof/jam warning buzzer.
 */
export function playAttackBuzzer(volume = 0.10) {
  const ctx = getContext();
  if (!ctx || ctx.state !== "running") return;

  const now = ctx.currentTime;
  const pulses = [
    { start: 0.0, dur: 0.16 },
    { start: 0.24, dur: 0.18 },
  ];

  for (const p of pulses) {
    const t0 = now + p.start;
    const t1 = t0 + p.dur;

    const filter = ctx.createBiquadFilter();
    filter.type = "lowpass";
    filter.frequency.setValueAtTime(1450, t0);

    const masterGain = ctx.createGain();
    masterGain.gain.setValueAtTime(0.0001, t0);
    masterGain.gain.linearRampToValueAtTime(volume, t0 + 0.012);
    masterGain.gain.setValueAtTime(volume, t1 - 0.02);
    masterGain.gain.exponentialRampToValueAtTime(0.0001, t1);

    // Dissonant dual sawtooth/square blend for authentic bridge alarm buzzer
    const oscA = ctx.createOscillator();
    oscA.type = "sawtooth";
    oscA.frequency.setValueAtTime(440, t0);

    const oscB = ctx.createOscillator();
    oscB.type = "square";
    oscB.frequency.setValueAtTime(468, t0);

    const gA = ctx.createGain();
    const gB = ctx.createGain();
    gA.gain.value = 0.6;
    gB.gain.value = 0.4;

    oscA.connect(gA);
    oscB.connect(gB);
    gA.connect(filter);
    gB.connect(filter);
    filter.connect(masterGain);
    masterGain.connect(ctx.destination);

    oscA.start(t0);
    oscB.start(t0);
    oscA.stop(t1 + 0.02);
    oscB.stop(t1 + 0.02);
  }
}
