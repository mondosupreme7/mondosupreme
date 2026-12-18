import json, pandas as pd, numpy as np, warnings
warnings.filterwarnings('ignore')
import sm_lib as L
pre=json.load(open('data/robinhood_daily_all_pre2023.json')); post=json.load(open('data/robinhood_daily_all.json'))
rh={}
for s in ['SPY']+L.U11:
    rows={}
    for r in pre[s]+post[s]: rows[r[0]]=r
    real=sorted(r for r in rows.values() if not r[4] and r[3]>0)
    rh[s]=pd.Series({pd.Timestamp(r[0]):r[2] for r in real})
RH=pd.DataFrame(rh); RH=RH[RH.index<=L.LAST_COMPLETE]
px,op,irx,bil=L.load_yahoo()
splice=pd.Timestamp('2023-06-01')
P=px.copy()
for s in ['SPY']+L.U11:
    r=RH[s].dropna()
    common=P.index.intersection(r.index); common=common[common>=splice]
    d0=common[0]; scale=P.loc[d0,s]/r.loc[d0]
    P.loc[common,s]=r.loc[common]*scale
cash=L.tbill_daily(px.index, irx, bil,'irx')
def ms(m):
    yrs=len(m)/12; eq=(1+m).cumprod(); return (eq.iloc[-1]**(1/yrs)-1)*100, (eq/eq.cummax()-1).min()*100
res={}
for v in 'ABC':
    a,_=L.simulate(px,cash,L.U11,v); b,_=L.simulate(P,cash,L.U11,v)
    ma=L.monthly(a); mb=L.monthly(b)
    ma=ma[ma.index>='2001-07']; mb=mb[mb.index>='2001-07']
    dd=(ma-mb); 
    res[v]=dict(yahoo=ms(ma), spliced=ms(mb), months_differing=int((dd.abs()>1e-6).sum()), first_diff=str(dd[dd.abs()>1e-6].index.min().date()) if (dd.abs()>1e-6).any() else None)
    print(v,res[v], flush=True)
    # picks differences
    _,ra=L.simulate(px,cash,L.U11,v); _,rb=L.simulate(P,cash,L.U11,v)
    diff=(ra.picks!=rb.picks)|(ra.on!=rb.on)
    print('   decisions differing', int(diff.sum()), ra.decision[diff].dt.date.astype(str).tolist())
json.dump(res, open('rh_splice_check.json','w'), indent=1)
