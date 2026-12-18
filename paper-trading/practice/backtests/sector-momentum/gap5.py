import sm_lib as L, pandas as pd, numpy as np
px,op,irx,bil=L.load_yahoo()
cash=L.tbill_daily(px.index, irx, bil, 'irx')
raw=L.yahoo('SPY','close'); raw=raw[raw.index<=L.LAST_COMPLETE]
def ms(m):
    yrs=len(m)/12; eq=(1+m).cumprod(); dd=eq/eq.cummax()-1
    return (eq.iloc[-1]**(1/yrs)-1)*100, dd.min()*100
# hybrid gates: signal series vs sma series
hyb = {
 'adj close > SMA200(adj)  [baseline]': px['SPY'] > px['SPY'].rolling(200).mean(),
 'raw close > SMA200(raw)': raw > raw.rolling(200).mean(),
 'adj close > SMA200(raw)': px['SPY'] > raw.rolling(200).mean(),
 'raw close > SMA200(adj)': raw > px['SPY'].rolling(200).mean(),
 'adj close >= SMA200(adj)': px['SPY'] >= px['SPY'].rolling(200).mean(),
}
orig = L.simulate
for name, sig in hyb.items():
    # emulate by building a fake SPY whose close>sma equals sig: simpler to post-process? Use modified simulate via gate override.
    pass
# Implement by overriding: create px with SPY replaced by a series constructed so that SPY > rolling mean reproduces sig. Hard.
# Instead, re-implement gate by monkeypatching rolling? Simplest: copy simulate and add gate_signal param.
import inspect
src = inspect.getsource(L.simulate)
src = src.replace("gate_lag=0, start_offset=0", "gate_lag=0, start_offset=0, gate_sig=None")
src = src.replace("on = bool(c > m)", "on = bool(gate_sig.loc[gt]) if gate_sig is not None else bool(c > m)")
ns = dict(vars(L)); exec(src, ns)
sim = ns['simulate']
for name, sig in hyb.items():
    for U,un in [(L.U10,'U10')]:
        ret,recs = sim(px, cash, U, 'B', gate_sig=sig.reindex(px.index))
        m=L.monthly(ret)
        out=[]
        for st0 in ['2001-07-01','2001-08-01']:
            x=m[m.index>=st0]; out.append('%s %.2f / %.1f'%(st0[:7],*ms(x)))
        print('%-36s'%name, ' | '.join(out), 'off', (~recs.on).sum(), flush=True)
# cost timing: cost on turnover but maybe study charged 0.05% round trip? try cost 0.00025? skip
