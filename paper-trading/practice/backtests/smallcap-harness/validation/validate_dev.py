#!/usr/bin/env python3
"""Dev-only validation of the small-cap harness (2016-2020). Never loads 2021+ bars.

(a) pure-random signal: expect ~0 excess vs the same-date random control and negative after costs.
(b) weekly 5-day loser reversal and weekly 20-day loser reversal, compared with the scout screen numbers.
"""
import json, sys, time, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
import smallcap_harness as h

out = {}
t0 = time.time()
P = h.load_panel("dev")
assert P.df.date.max() <= pd.Timestamp("2020-12-31")
out["panel_load_s"] = round(time.time() - t0, 1)
df = P.df

# ---- (a) pure-random signal: 20 random eligible primary names on each dev trading day, long, close entry, 5-day hold
t1 = time.time()
el = h.eligible_universe(P, "primary", *h.WINDOWS["dev"])
rng = np.random.default_rng(20261227)
pools = pd.Series(el).groupby(df.date.to_numpy()[el]).apply(np.asarray)
picks = np.concatenate([rng.choice(pools[d], 20, replace=False) for d in pools.index])
rand = pd.DataFrame({"date": df.date.to_numpy()[picks], "symbol": df.symbol.to_numpy()[picks], "side": "long",
                     "entry": "close", "exit": "hold", "hold_days": 5})
res_a, tr_a = h.run_study(P, rand, arm="primary", n_seeds=200, label="(a) pure-random signal, 20 names/day, close entry, 5-day hold")
out["a_runtime_s"] = round(time.time() - t1, 1)

# ---- (b) weekly reversal signals
t2 = time.time()
B = df[(df.symbol != "SPY")].copy()
g = B.groupby("ep", sort=False)
B["ret5"] = B.a_close / g.a_close.shift(5) - 1
B["ret20"] = B.a_close / g.a_close.shift(20) - 1
B["ret1"] = B.a_close / g.a_close.shift(1) - 1
B["bad"] = (B.ret1.abs() > 0.6) | (B.volume < 1000)
dates = pd.Series(pd.to_datetime(np.sort(df.date.unique())))
wk_end = set(dates.groupby([dates.dt.isocalendar().year, dates.dt.isocalendar().week]).max())
B["weekend"] = B.date.isin(wk_end)
elig_rows = set(el.tolist())
B["elig"] = B.index.isin(elig_rows)

def bottom_decile(col, drop_bad):
    m = B.elig & B.weekend & B[col].notna()
    if drop_bad:
        m &= ~B.bad
    sub = B[m]
    pct = sub.groupby("date")[col].rank(pct=True)
    sel = sub[pct <= 0.10]
    return pd.DataFrame({"date": sel.date.to_numpy(), "symbol": sel.symbol.to_numpy(), "side": "long",
                         "entry": "close", "exit": "hold"})

runs = {}
for name, col, hold, drop_bad in [
    ("(b1) weekly 5-day loser reversal, bottom decile, 5-day hold", "ret5", 5, True),
    ("(b2) weekly 5-day loser reversal, bottom decile, 10-day hold", "ret5", 10, True),
    ("(b3) weekly 20-day loser reversal, bottom decile, 5-day hold", "ret20", 5, True),
    ("(b4) weekly 20-day loser reversal, bottom decile, 10-day hold", "ret20", 10, True),
]:
    ts = time.time()
    c = bottom_decile(col, drop_bad)
    c["hold_days"] = hold
    res, tr = h.run_study(P, c, arm="primary", n_seeds=200, label=name)
    runs[name] = (res, round(time.time() - ts, 1))
out["b_runtime_s"] = round(time.time() - t2, 1)

md = ["# Small-cap harness validation (dev 2016-2020 only)", "",
      f"Panel load {out['panel_load_s']} s. Random-signal study {out['a_runtime_s']} s. Four reversal studies {out['b_runtime_s']} s.", ""]
md.append(h.summary_markdown(res_a)); md.append("")
for name, (res, rt) in runs.items():
    md.append(h.summary_markdown(res)); md.append(f"- runtime {rt} s"); md.append("")
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "validation_dev.md"), "w").write("\n".join(md))
allres = {"a": res_a, **{k: v[0] for k, v in runs.items()}, "timing": out,
          "b_each_runtime_s": {k: v[1] for k, v in runs.items()}}
json.dump(allres, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "validation_dev.json"), "w"), indent=1, default=str)
print("\n".join(md))
