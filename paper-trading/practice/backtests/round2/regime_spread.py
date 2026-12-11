"""Round 2 tasks 2 and 3 on the existing test-window trade streams (studies 1, 2, 4) at 0.05% per side.
Task 2: descriptive regime breakdown (SPY prior close vs 200-day SMA; SPY 20-day realized-vol tercile on the window).
Task 3: Corwin-Schultz spread proxy, half the rolling spread added per side on top of the 0.05% slippage.
No variant is chosen or tuned here. Paper only, not advice.
    python3 regime_spread.py   -> regime_breakdown.json, spread_costs.json"""
import json, os
import numpy as np, pandas as pd
import r2lib as L

HERE = os.path.dirname(os.path.abspath(__file__))
T = L.load_streams()
T = T[(T.date >= L.TEST[0]) & (T.date <= L.TEST[1])].copy()
panel = L.load_panel(set(T.symbol) | {'SPY'})
reg = L.spy_regime(panel)
cuts = L.vol_terciles(reg, *L.TEST)
T['spyTrend'] = T.date.map(lambda d: None if pd.isna(reg.prevSma200.get(d)) else ('above200' if reg.above200.get(d) else 'below200'))
T['volTercile'] = T.date.map(lambda d: L.tercile_label(reg.prevRv20.get(d), cuts))

# ---- task 2
win_days = reg.loc[L.TEST[0]:L.TEST[1]]
day_mix = {'above200': int(win_days.above200.sum()), 'below200': int((~win_days.above200).sum())}
regime = {'window': L.TEST, 'cost': '0.05% per side', 'volTercileCutsAnnualized': [round(c, 4) for c in cuts],
          'sessionsByTrend': day_mix, 'note': 'Descriptive only. Buckets were not used to pick or tune anything.', 'studies': {}}
for (st, vn), g in T.groupby(['study', 'variant']):
    rec = {'all': L.clustered_ci(g.date, g.r)}
    for col in ('spyTrend', 'volTercile'):
        for b, gb in g.groupby(col):
            rec[f'{col}={b}'] = L.clustered_ci(gb.date, gb.r)
    untagged = int(g.spyTrend.isna().sum() + g.volTercile.isna().sum())
    rec['untagged'] = untagged
    regime['studies'].setdefault(st, {})[vn] = rec
json.dump(regime, open(f'{HERE}/regime_breakdown.json', 'w'), indent=1)

# ---- task 3
sp = L.rolling_spread(panel).rename(columns={'sym': 'symbol'})
T = T.merge(sp, on=['symbol', 'date'], how='left')
risk = (T.entry - T.stop).abs()
T['dR'] = (T.spread / 2) * (T.entry + T.exit) / risk           # half spread on entry and on exit, in R
T.loc[~np.isfinite(T.dR), 'dR'] = np.nan
cov = T.dR.notna()
T['rSpread'] = T.r - T.dR
spread = {'window': L.TEST, 'method': 'Corwin-Schultz (2012) two-day high/low estimator with overnight adjustment, negative pairs set to 0, '
          'rolling mean of 21 pairs ending the session before entry (min 10), SIP daily bars adjustment=all. '
          'Extra cost per trade = spread/2 x (entry + exit) / |entry - stop| in R, on top of the 0.05% per side already in r.',
          'studies': {}}
for (st, vn), g in T.groupby(['study', 'variant']):
    gc = g[g.dR.notna()]
    base = L.clustered_ci(gc.date, gc.r); new = L.clustered_ci(gc.date, gc.rSpread)
    spread['studies'].setdefault(st, {})[vn] = {
        'n': int(len(g)), 'nWithSpread': int(len(gc)),
        'medianSpreadPct': round(float(gc.spread.median() * 100), 4) if len(gc) else None,
        'medianExtraR': round(float(gc.dR.median()), 4) if len(gc) else None,
        'meanExtraR': round(float(gc.dR.mean()), 4) if len(gc) else None,
        'expR_0.05pct': base['meanR'], 'ci95_0.05pct': base['ci95'],
        'expR_0.05pct_plus_spread': new['meanR'], 'ci95_plus_spread': new['ci95'],
        'deltaExpR': round(new['meanR'] - base['meanR'], 4) if len(gc) else None}
json.dump(spread, open(f'{HERE}/spread_costs.json', 'w'), indent=1)
print('cuts', cuts, 'days', day_mix, 'coverage', round(cov.mean(), 4))
for st, vs in spread['studies'].items():
    for vn, x in vs.items():
        rr = regime['studies'][st][vn]
        print(st, vn, x['n'], x['medianSpreadPct'], x['expR_0.05pct'], '->', x['expR_0.05pct_plus_spread'], x['ci95_plus_spread'],
              '| ', {k: (v['n'], v['meanR'], v['ci95']) for k, v in rr.items() if k not in ('all', 'untagged')})
