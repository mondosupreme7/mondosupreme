"""Main results for the sector-momentum rebuild (paper only)."""
import sm_lib as L, pandas as pd, numpy as np, json, itertools
from scipy.stats import norm, skew, kurtosis

px, op, irx, bil = L.load_yahoo()
cash = L.tbill_daily(px.index, irx, bil, 'irx')
rf_m = L.monthly(cash[cash.index >= px.index[1]])

PERIODS = {'full': ('2001-07-01', None), '2001-2013': ('2001-07-01', '2013-12-31'), '2014+': ('2014-01-01', None)}

def mstats_period(ret, start, end):
    x = ret[ret.index >= pd.Timestamp(start)]
    if end: x = x[x.index <= pd.Timestamp(end)]
    m = L.monthly(x)
    # cash over same months
    return L.stats(x, rf_monthly=rf_m), m

series = {}   # (universe, variant, cost, band_def) -> daily ret
recs_store = {}
for un, U in [('U11', L.U11), ('U10', L.U10)]:
    for cost in [0.0005, 0.001]:
        for v in 'AB':
            r, rc = L.simulate(px, cash, U, v, cost=cost)
            series[(un, v, cost, '')] = r; recs_store[(un, v, cost)] = rc
        for bd in ['hysteresis', 'asym']:
            r, rc = L.simulate(px, cash, U, 'C', cost=cost, band_def=bd)
            series[(un, 'C', cost, bd)] = r
            if bd == 'hysteresis': recs_store[(un, 'C', cost)] = rc
spy = L.spy_bh(px)
series[('SPY', 'SPY', 0.0005, '')] = spy
series[('SPY', 'SPY', 0.001, '')] = spy * 1.0  # buy&hold: one entry cost negligible; reported gross

rows = []
for (un, v, cost, bd), r in series.items():
    for pn, (s, e) in PERIODS.items():
        st, m = mstats_period(r, s, e)
        rows.append(dict(universe=un, variant=v + ((':' + bd) if bd else ''), cost=cost, period=pn, **st))
tab = pd.DataFrame(rows)
tab.to_csv('results_table.csv', index=False)

# first trade dates
for un in ['U11', 'U10']:
    rc = recs_store[(un, 'A', 0.0005)]
    print(un, 'first decision', rc.decision.iloc[0].date(), 'first holding month ends', rc.end.iloc[0].date(), 'last', rc.end.iloc[-1].date(), 'months', len(rc))

pd.set_option('display.width', 250)
t = tab.copy()
for c in ['cagr', 'maxdd_monthly', 'maxdd_daily', 'sharpe', 'vol']:
    t[c] = (t[c] * (100 if c != 'sharpe' else 1)).round(2)
print(t[['universe','variant','cost','period','n_months','first','last','cagr','maxdd_monthly','maxdd_daily','sharpe']].to_string(index=False))

# save monthly series
M = {}
for (un, v, cost, bd), r in series.items():
    M['%s_%s%s_%.4f' % (un, v, ('_' + bd) if bd else '', cost)] = L.monthly(r)
pd.DataFrame(M).to_csv('monthly_returns.csv')
for k, rc in recs_store.items():
    rc.to_csv('decisions_%s_%s_%.4f.csv' % k, index=False)
