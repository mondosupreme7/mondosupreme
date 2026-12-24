export const DPR_STEPS = [2, 1.5, 1];
export const DPR_P95_MS = 33;
export const DPR_HOLD_MS = 2000;
export const DPR_WINDOW = 60;
export const DPR_MIN_SAMPLES = 24;

export function clampForcedDpr(raw) {
  if (raw == null || raw === '') return null;
  const n = Number(raw);
  if (!Number.isFinite(n)) return null;
  return Math.min(3, Math.max(0.5, n));
}

export function startDpr(deviceDpr, forced) {
  if (forced != null) return forced;
  const device = deviceDpr > 0 ? deviceDpr : 1;
  return Math.min(device, 2);
}

export function nextDprStep(current, deviceDpr) {
  const device = deviceDpr > 0 ? deviceDpr : 1;
  for (let i = 0; i < DPR_STEPS.length; i++) {
    const step = DPR_STEPS[i];
    if (step < current - 1e-6 && step + 1e-6 >= 1 && step <= device + 1e-6) return step;
  }
  return Math.max(1, Math.min(current, device));
}

export function percentile95(samples, count, scratch) {
  const n = Math.min(count, samples.length);
  if (n <= 0) return 0;
  for (let i = 0; i < n; i++) scratch[i] = samples[i];
  for (let i = 1; i < n; i++) {
    const v = scratch[i];
    let j = i - 1;
    while (j >= 0 && scratch[j] > v) {
      scratch[j + 1] = scratch[j];
      j -= 1;
    }
    scratch[j + 1] = v;
  }
  return scratch[Math.min(n - 1, Math.max(0, Math.round(0.95 * (n - 1))))];
}

export function createDprAdapter(opts) {
  const deviceDpr = opts && opts.deviceDpr > 0 ? opts.deviceDpr : 1;
  const forced = opts && opts.forced != null ? opts.forced : null;
  const samples = new Float32Array(DPR_WINDOW);
  const scratch = new Float32Array(DPR_WINDOW);
  const history = [];
  let dpr = startDpr(deviceDpr, forced);
  let count = 0;
  let cursor = 0;
  let filled = 0;
  let overloadSince = 0;
  history.push({ dpr: dpr, reason: forced != null ? 'forced' : 'start' });

  function resetWindow() {
    count = 0;
    cursor = 0;
    filled = 0;
    overloadSince = 0;
  }

  function noteFrame(intervalMs, nowMs) {
    if (forced != null) return dpr;
    if (!(intervalMs > 0) || intervalMs > 250) return dpr;
    samples[cursor] = intervalMs;
    cursor = (cursor + 1) % DPR_WINDOW;
    if (filled < DPR_WINDOW) filled += 1;
    count += 1;
    if (filled < DPR_MIN_SAMPLES) return dpr;
    const p95 = percentile95(samples, filled, scratch);
    if (p95 > DPR_P95_MS) {
      if (!overloadSince) overloadSince = nowMs;
      else if (nowMs - overloadSince >= DPR_HOLD_MS) {
        const next = nextDprStep(dpr, deviceDpr);
        if (next < dpr - 1e-6) {
          history.push({ dpr: next, from: dpr, p95: p95, reason: 'p95' });
          dpr = next;
          resetWindow();
        } else {
          overloadSince = nowMs;
        }
      }
    } else {
      overloadSince = 0;
    }
    return dpr;
  }

  return {
    dpr: function () { return dpr; },
    history: history,
    forced: forced != null,
    noteFrame: noteFrame
  };
}
