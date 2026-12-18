import sm_lib as L, pandas as pd, numpy as np, json
px,op,irx,bil=L.load_yahoo()
cash=L.tbill_daily(px.index, irx, bil, 'irx')
def mstats(m):
    yrs=len(m)/12; eq=(1+m).cumprod(); dd=eq/eq.cummax()-1
    t=dd.idxmin(); pk=eq[:t].idxmax()
    return (eq.iloc[-1]**(1/yrs)-1)*100, dd.min()*100, str(pk.date()), str(t.date())
def run(label, U=L.U10, v='B', start='2001-07-01', end=None, px_=None, **kw):
    p = px if px_ is None else px_
    c = cash.reindex(p.index).fillna(0)
    ret,recs=L.simulate(p,c,U,v,opens=op.reindex(p.index),**kw)
    m=L.monthly(ret); m=m[m.index>=pd.Timestamp(start)]
    if end: m=m[m.index<=pd.Timestamp(end)]
    a=mstats(m); off=(~recs.on).sum()
    print('%-48s n=%d  %.2f%% / %.1f%%  (dd %s->%s) months_off=%d'%(label,len(m),a[0],a[1],a[2],a[3],off), flush=True)
    return m, recs
out={}
out['base']=run('baseline U10 B close exec, IRX cash')
run('U11 (with XLB) B', U=L.U11)
run('next-open execution', exec_mode='next_open')
run('gate evaluated 1 day earlier', gate_lag=1)
run('lookback 12-0 (no skip)', look=(12,0))
run('lookback 11-1', look=(11,1))
run('lookback 13-1', look=(13,1))
run('lookback 6-1', look=(6,1))
run('start one month later offset', start_offset=1)
run('BIL cash from 2007 (IRX before)', )  if False else None
cb=L.tbill_daily(px.index, irx, bil, 'bil'); cash_save=cash
cash=cb; run('BIL total-return cash from 2007'); cash=cash_save
cash=L.tbill_daily(px.index, irx, bil, 'zero'); run('zero cash yield'); cash=cash_save
run('cost 0', cost=0.0)
run('cost 0.10%/side', cost=0.001)
run('through Nov 2026 (drop partial Dec)', end='2026-11-30')
# unadjusted prices
pxc=pd.DataFrame({s:L.yahoo(s,'close') for s in ['SPY']+L.U11}); pxc=pxc[(pxc.index<=L.LAST_COMPLETE)&pxc.SPY.notna()]
run('unadjusted close prices (no dividends)', px_=pxc)
# gate on unadjusted SPY but returns adjusted: build mixed
pm=px.copy(); pm['SPY_adj_backup']=px['SPY']; 
# variant: SMA on raw close
raw=pxc['SPY'].reindex(px.index)
print('--- gate on raw SPY close ---')
# monkey: replace SPY with raw for gate only is not separable easily; approximate by using raw SPY series in px for gate is same column used for returns of SPY only (not held). Strategies never hold SPY, so replacing SPY column with raw close changes only the gate.
pmix=px.copy(); pmix['SPY']=raw
run('gate computed on unadjusted SPY close', px_=pmix)
