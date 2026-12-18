import sm_lib as L, pandas as pd, numpy as np, inspect
px,op,irx,bil=L.load_yahoo()
cash=L.tbill_daily(px.index, irx, bil, 'irx')
raw=L.yahoo('SPY','close'); raw=raw[raw.index<=L.LAST_COMPLETE]
sig_raw = raw > raw.rolling(200).mean()
sig_adj = px['SPY'] > px['SPY'].rolling(200).mean()
def ms(m):
    yrs=len(m)/12; eq=(1+m).cumprod(); dd=eq/eq.cummax()-1
    return (eq.iloc[-1]**(1/yrs)-1)*100, dd.min()*100
src = inspect.getsource(L.simulate)
src = src.replace("gate_lag=0, start_offset=0", "gate_lag=0, start_offset=0, gate_sig=None, gate_mode='me'")
src = src.replace("on = bool(c > m)", "on = bool(gate_sig.loc[gt]) if gate_sig is not None else bool(c > m)")
ns = dict(vars(L)); exec(src, ns); sim = ns['simulate']
me = L.month_end_dates(px.index)
# month gate variants
def monthly_sig(kind):
    s = {}
    for d in me:
        if kind=='raw_me_vs_10m':
            pass
    return s
for label, sig in [('adj', sig_adj), ('raw', sig_raw)]:
  for v in ['B']:
    for cost in [0.0005, 0.0]:
        ret,recs = sim(px, cash, L.U10, v, gate_sig=sig, cost=cost)
        m=L.monthly(ret)
        x=m[m.index>='2001-08-01']
        print(label, 'cost', cost, 'from Aug01 %.2f / %.1f'%ms(x), 'off', (~recs.on).sum())
# 10-month SMA on month-end raw vs adj
mm_raw = raw.loc[me]; mm_adj = px['SPY'].loc[me]
for label, mm in [('raw', mm_raw), ('adj', mm_adj)]:
    sig10 = mm > mm.rolling(10).mean()
    sig10 = sig10.reindex(px.index).ffill()
    ret,recs = sim(px, cash, L.U10, 'B', gate_sig=sig10.fillna(False).astype(bool))
    m=L.monthly(ret); x=m[m.index>='2001-08-01']
    print('10m SMA', label, 'from Aug01 %.2f / %.1f'%ms(x), 'off', (~recs.on).sum())
# SMA windows around 200 on raw
for w in [150, 180, 190, 195, 200, 205, 210, 220, 250]:
    sig = raw > raw.rolling(w).mean()
    ret,recs = sim(px, cash, L.U10, 'B', gate_sig=sig)
    m=L.monthly(ret); x=m[m.index>='2001-08-01']
    print('raw SMA', w, 'from Aug01 %.2f / %.1f'%ms(x), 'off', (~recs.on).sum())
