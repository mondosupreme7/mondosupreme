"""B-mismatch check for the sector-momentum rebuild (paper only).

Question: why does Stock Trader's B re-run (8.88% CAGR / -17.1% MaxDD) differ from
study-2026-12-18's gated row (9.23% / -14.6%)?

Replaces the scratch scripts gap.py..gap7.py. Uses the rebuild's own simulator (sm_lib).
Universe is Stock Trader's U10 (no XLB) unless a row says otherwise. Each candidate cause is
changed on its own. Output: printed table and gap_check.json.

Run from this folder (needs data/yahoo_*.json, see REPORT.md "Data sources").
"""
import json
import numpy as np
import pandas as pd
import sm_lib as L

px, op, irx, bil = L.load_yahoo()
cash_irx = L.tbill_daily(px.index, irx, bil, 'irx')
raw_spy = L.yahoo('SPY', 'close')
raw_spy = raw_spy[raw_spy.index <= L.LAST_COMPLETE].reindex(px.index)
px_raw_all = pd.DataFrame({s: L.yahoo(s, 'close') for s in ['SPY'] + L.U11})
px_raw_all = px_raw_all[(px_raw_all.index <= L.LAST_COMPLETE) & px_raw_all.SPY.notna()]
me = L.month_end_dates(px.index)

JUL, AUG = '2001-07-01', '2001-08-01'


def stats(m):
    yrs = len(m) / 12.0
    eq = (1 + m).cumprod()
    dd = eq / eq.cummax() - 1
    trough = dd.idxmin()
    peak = eq[:trough].idxmax()
    return dict(n=len(m), cagr=round(float(eq.iloc[-1] ** (1 / yrs) - 1) * 100, 2),
                maxdd=round(float(dd.min()) * 100, 1), dd_peak=str(peak.date()), dd_trough=str(trough.date()))


def run(U=L.U10, v='B', p=None, cash=None, sig=None, start=JUL, end=None, **kw):
    p = px if p is None else p
    cash = cash_irx if cash is None else cash
    ret, recs = L.simulate(p, cash.reindex(p.index).fillna(0.0), U, v,
                           opens=op.reindex(p.index), gate_signal=sig, **kw)
    m = L.monthly(ret)
    m = m[m.index >= pd.Timestamp(start)]
    if end:
        m = m[m.index <= pd.Timestamp(end)]
    out = stats(m)
    out['months_off'] = int((~recs.on).sum())
    return out, recs


sig_adj = px['SPY'] > px['SPY'].rolling(200).mean()
sig_raw = raw_spy > raw_spy.rolling(200).mean()

results = {}


def show(group, label, res, window):
    results.setdefault(group, []).append(dict(label=label, window=window, **res))
    print('%-58s %-9s n=%3d  %5.2f%% / %6.1f%%  (dd %s -> %s)' % (
        label, window, res['n'], res['cagr'], res['maxdd'], res['dd_peak'], res['dd_trough']), flush=True)


print('Targets: Stock Trader B re-run 8.88 / -17.1 ; study-2026-12-18 gated 9.23 / -14.6\n')

# 1. Sample start: Jul 2001 vs Aug 2001
print('== 1. Sample start ==')
spy_m = L.monthly(L.spy_bh(px))
for st, wname in [(JUL, 'Jul 2001'), (AUG, 'Aug 2001')]:
    show('start', 'SPY buy & hold', stats(spy_m[spy_m.index >= st]), wname)
    for v in 'AB':
        r, _ = run(v=v, start=st)
        show('start', 'U10 %s, adjusted-SPY gate' % v, r, wname)
print('Study SPY 9.18 and ungated 9.25 match the Aug 2001 start; Stock Trader 8.88 matches B from Aug 2001.\n')

# 2. Gate on unadjusted SPY
print('== 2. Gate price series (Aug 2001 start) ==')
r_adj, rec_adj = run(sig=sig_adj, start=AUG)
show('gate', 'B, gate = adjusted SPY > SMA200(adjusted) [baseline]', r_adj, 'Aug 2001')
r_raw, rec_raw = run(sig=sig_raw, start=AUG)
show('gate', 'B, gate = unadjusted SPY > SMA200(unadjusted)', r_raw, 'Aug 2001')
hyb = {
    'B, gate = adjusted SPY > SMA200(unadjusted)': px['SPY'] > raw_spy.rolling(200).mean(),
    'B, gate = unadjusted SPY > SMA200(adjusted)': raw_spy > px['SPY'].rolling(200).mean(),
    'B, gate = adjusted SPY >= SMA200(adjusted)': px['SPY'] >= px['SPY'].rolling(200).mean(),
}
for label, s in hyb.items():
    r, _ = run(sig=s, start=AUG)
    show('gate', label, r, 'Aug 2001')
j = rec_raw[['decision', 'on']].merge(rec_adj[['decision', 'on']], on='decision', suffixes=('_raw', '_adj'))
flips = [str(d.date()) for d in j.decision[j.on_raw != j.on_adj]]
results['gate_flips_raw_vs_adj'] = flips
print('Month-ends where the unadjusted gate differs from the adjusted gate: %d %s\n' % (len(flips), flips))

# 3. Ruled-out causes, one at a time, on the adjusted-gate baseline from Jul 2001
print('== 3. Ruled-out causes, one at a time (Jul 2001 start, adjusted gate unless noted) ==')
ruled = [
    ('next-open execution', dict(exec_mode='next_open')),
    ('gate read 1 trading day earlier', dict(gate_lag=1)),
    ('momentum 12-0 (no skip month)', dict(look=(12, 0))),
    ('momentum 11-1', dict(look=(11, 1))),
    ('momentum 13-1', dict(look=(13, 1))),
    ('momentum 6-1', dict(look=(6, 1))),
    ('cost 0', dict(cost=0.0)),
    ('cost 0.10%/side', dict(cost=0.001)),
    ('drop partial Dec 2026', dict(end='2026-11-30')),
    ('universe U11 (adds XLB)', dict(U=L.U11)),
    ('BIL total return as cash from 2007 (IRX before)', dict(cash=L.tbill_daily(px.index, irx, bil, 'bil'))),
    ('zero cash yield', dict(cash=L.tbill_daily(px.index, irx, bil, 'zero'))),
    ('unadjusted prices for everything (no dividends)', dict(p=px_raw_all)),
]
r, _ = run()
show('ruled_out', 'baseline U10 B', r, 'Jul 2001')
for label, kw in ruled:
    r, _ = run(**kw)
    show('ruled_out', label, r, 'Jul 2001')

# 4. Cash day-count and cost level on the unadjusted gate (Aug 2001 start)
print('\n== 4. Cash day-count / cost on the unadjusted-gate B (Aug 2001 start) ==')
ir = L.yahoo('^IRX', 'close').reindex(px.index).ffill().shift(1) / 100.0
for basis in ['252', '365', '360']:
    c = (ir / int(basis)).fillna(0.0)
    for cost in [0.0005, 0.00025, 0.0]:
        r, _ = run(sig=sig_raw, cash=c, cost=cost, start=AUG)
        show('cash_cost', 'unadjusted gate, cash IRX/%s, cost %.3f%%/side' % (basis, cost * 100), r, 'Aug 2001')

# 5. Other SMA lengths on the unadjusted gate
print('\n== 5. Unadjusted-gate SMA length (Aug 2001 start) ==')
for w in [150, 180, 190, 195, 200, 205, 210, 220, 250]:
    r, _ = run(sig=raw_spy > raw_spy.rolling(w).mean(), start=AUG)
    show('sma_len', 'unadjusted gate, SMA%d' % w, r, 'Aug 2001')
for label, s in [('raw', raw_spy), ('adjusted', px['SPY'])]:
    mm = s.loc[me]
    sig10 = (mm > mm.rolling(10).mean()).reindex(px.index).ffill().fillna(False).astype(bool)
    r, _ = run(sig=sig10, start=AUG)
    show('sma_len', '10-month SMA gate on month-end %s SPY' % label, r, 'Aug 2001')

json.dump(results, open('gap_check.json', 'w'), indent=1)
print('\nWrote gap_check.json')
