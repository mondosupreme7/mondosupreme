import sm_lib as L, pandas as pd, numpy as np, inspect
px,op,irx,bil=L.load_yahoo()
raw=L.yahoo('SPY','close'); raw=raw[raw.index<=L.LAST_COMPLETE]
sig_raw = raw > raw.rolling(200).mean()
def ms(m):
    yrs=len(m)/12; eq=(1+m).cumprod(); dd=eq/eq.cummax()-1
    return (eq.iloc[-1]**(1/yrs)-1)*100, dd.min()*100
src = inspect.getsource(L.simulate).replace("gate_lag=0, start_offset=0", "gate_lag=0, start_offset=0, gate_sig=None").replace("on = bool(c > m)", "on = bool(gate_sig.loc[gt]) if gate_sig is not None else bool(c > m)")
ns = dict(vars(L)); exec(src, ns); sim = ns['simulate']
ir = L.yahoo('^IRX','close').reindex(px.index).ffill().shift(1)/100
for basis in ['252','365','360','actual365']:
    if basis=='actual365':
        dd=pd.Series(px.index,index=px.index).diff().dt.days.fillna(1)
        c=ir*dd/365
    else:
        c=ir/int(basis)
    c=c.fillna(0)
    for cost in [0.0005, 0.00025, 0.0]:
        ret,recs=sim(px,c,L.U10,'B',gate_sig=sig_raw,cost=cost)
        m=L.monthly(ret); x=m[m.index>='2001-08-01']
        print('cash',basis,'cost',cost,'%.2f / %.1f'%ms(x), flush=True)
