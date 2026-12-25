(function (root, factory) {
  var api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  if (root) root.MONDO_FPS_DPR = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  var DPR_STEPS = [2, 1.5, 1];
  var DPR_P95_MS = 33;
  var DPR_HOLD_MS = 2000;
  var DPR_WARMUP_MS = 1500;
  var DPR_MAX_FRAME_MS = 100;
  var DPR_WINDOW = 60;
  var DPR_MIN_SAMPLES = 24;
  var PERF_WINDOW = 300;

  function clampForcedDpr(raw) {
    if (raw == null || raw === '') return null;
    var n = Number(raw);
    if (!isFinite(n)) return null;
    return Math.min(3, Math.max(0.5, n));
  }

  function startDpr(deviceDpr, forced) {
    if (forced != null) return forced;
    var device = deviceDpr > 0 ? deviceDpr : 1;
    return Math.min(device, 2);
  }

  function nextDprStep(current, deviceDpr) {
    var device = deviceDpr > 0 ? deviceDpr : 1;
    for (var i = 0; i < DPR_STEPS.length; i++) {
      var step = DPR_STEPS[i];
      if (step < current - 1e-6 && step <= device + 1e-6) return step;
    }
    return Math.min(current, device);
  }

  function percentile(samples, count, scratch, p) {
    var n = Math.min(count, samples.length);
    if (n <= 0) return 0;
    for (var i = 0; i < n; i++) scratch[i] = samples[i];
    for (var a = 1; a < n; a++) {
      var v = scratch[a];
      var j = a - 1;
      while (j >= 0 && scratch[j] > v) {
        scratch[j + 1] = scratch[j];
        j -= 1;
      }
      scratch[j + 1] = v;
    }
    var rank = Math.min(n - 1, Math.max(0, Math.round((p / 100) * (n - 1))));
    return scratch[rank];
  }

  function percentile95(samples, count, scratch) {
    return percentile(samples, count, scratch, 95);
  }

  function createDprAdapter(opts) {
    var deviceDpr = opts && opts.deviceDpr > 0 ? opts.deviceDpr : 1;
    var forced = opts && opts.forced != null ? opts.forced : null;
    var samples = new Float32Array(DPR_WINDOW);
    var scratch = new Float32Array(DPR_WINDOW);
    var history = [];
    var dpr = startDpr(deviceDpr, forced);
    var cursor = 0;
    var filled = 0;
    var overloadSince = 0;
    var startedAt = 0;
    history.push({ dpr: dpr, reason: forced != null ? 'forced' : 'start' });

    function resetWindow() {
      cursor = 0;
      filled = 0;
      overloadSince = 0;
    }

    function noteFrame(intervalMs, nowMs) {
      if (forced != null) return dpr;
      if (!startedAt) startedAt = nowMs;
      if (nowMs - startedAt < DPR_WARMUP_MS) return dpr;
      if (!(intervalMs > 0) || intervalMs > DPR_MAX_FRAME_MS) return dpr;
      samples[cursor] = intervalMs;
      cursor = (cursor + 1) % DPR_WINDOW;
      if (filled < DPR_WINDOW) filled += 1;
      if (filled < DPR_MIN_SAMPLES) return dpr;
      var p95 = percentile95(samples, filled, scratch);
      if (p95 > DPR_P95_MS) {
        if (!overloadSince) overloadSince = nowMs;
        else if (nowMs - overloadSince >= DPR_HOLD_MS) {
          var next = nextDprStep(dpr, deviceDpr);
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

  function createPerfSampler() {
    var samples = new Float32Array(PERF_WINDOW);
    var scratch = new Float32Array(PERF_WINDOW);
    var cursor = 0;
    var filled = 0;
    var startedAt = 0;

    function noteFrame(intervalMs, nowMs) {
      if (!startedAt) startedAt = nowMs;
      if (nowMs - startedAt < DPR_WARMUP_MS) return;
      if (!(intervalMs > 0) || intervalMs > DPR_MAX_FRAME_MS) return;
      samples[cursor] = intervalMs;
      cursor = (cursor + 1) % PERF_WINDOW;
      if (filled < PERF_WINDOW) filled += 1;
    }

    function stats() {
      return {
        samples: filled,
        p50: filled ? percentile(samples, filled, scratch, 50) : 0,
        p95: filled ? percentile(samples, filled, scratch, 95) : 0
      };
    }

    return { noteFrame: noteFrame, stats: stats };
  }

  return {
    DPR_STEPS: DPR_STEPS,
    DPR_P95_MS: DPR_P95_MS,
    DPR_HOLD_MS: DPR_HOLD_MS,
    DPR_WARMUP_MS: DPR_WARMUP_MS,
    DPR_MAX_FRAME_MS: DPR_MAX_FRAME_MS,
    DPR_WINDOW: DPR_WINDOW,
    DPR_MIN_SAMPLES: DPR_MIN_SAMPLES,
    PERF_WINDOW: PERF_WINDOW,
    clampForcedDpr: clampForcedDpr,
    startDpr: startDpr,
    nextDprStep: nextDprStep,
    percentile: percentile,
    percentile95: percentile95,
    createDprAdapter: createDprAdapter,
    createPerfSampler: createPerfSampler
  };
});
