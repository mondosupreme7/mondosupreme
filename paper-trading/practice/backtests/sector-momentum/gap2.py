import sm_lib as L, pandas as pd, numpy as np
px,op,irx,bil=L.load_yahoo()
cash=L.tbill_daily(px.index, irx, bil, 'irx')
pxc=pd.DataFrame({s:L.yahoo(s,'close') for s in ['SPY']+L.U11}); pxc=pxc[(pxc.index<=L.LAST_COMPLETE)&pxc.SPY.notna()]
pmix=px.copy(); pmix['SPY']=pxc['SPY'].reindex(px.index)
def ms(m, basis='months'):
    yrs = len(m)/12 if basis=='months' else (m.index[-1]-pd.Timestamp('2001-06-29')).days/365.25
    eq=(1+m).cumprod(); dd=eq/eq.cummax()-1; t=dd.idxmin(); pk=eq[:t].idxmax()
    return (eq.iloc[-1]**(1/yrs)-1)*100, dd.min()*100, str(pk.date()), str(t.date()), yrs
def run(label,p,v='B',U=L.U10,**kw):
    ret,recs=L.simulate(p,cash.reindex(p.index).fillna(0),U,v,opens=op.reindex(p.index),**kw)
    m=L.monthly(ret); m=m[m.index>=pd.Timestamp('2001-07-01')]
    a=ms(m); b=ms(m,'days')
    print('%-44s %s  months-basis %.2f / %.1f | days-basis(%.2fy) %.2f | dd %s->%s | off=%d'%(label,v,a[0],a[1],b[4],b[0],a[2],a[3],(~recs.on).sum()), flush=True)
    return m,recs
print('target study: gated 9.23 / -14.6 ; ungated 9.25 / -43.9 ; SPY 9.18 / -50.8')
for v in 'ABC':
    run('gate on unadjusted SPY', pmix, v)
    run('gate on adjusted SPY', px, v)
run('gate on unadjusted SPY, cost 0', pmix, 'B', cost=0)
m,recs=run('gate on unadjusted SPY', pmix, 'B')
# compare gate states
_,r2=run('gate on adjusted SPY', px, 'B')
j=recs[['decision','on']].merge(r2[['decision','on']],on='decision',suffixes=('_raw','_adj'))
diff=j[j.on_raw!=j.on_adj]
print('gate disagreements', len(diff)); print(diff.to_string())
# dividend effect on SPY level: ratio raw/adj
ratio=(pxc['SPY']/px['SPY'])
sma_adj=px['SPY'].rolling(200).mean(); sma_raw=pmix['SPY'].rolling(200).mean()
