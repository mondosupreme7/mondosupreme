import pandas as pd, numpy as np, json
R=pd.read_csv('lp_cohorts.csv',parse_dates=['f','exit'])
C1=np.load('lp_ctrl1.npy'); C2=np.load('lp_ctrl2.npy')
CV=pd.read_csv('lp_cov.csv'); cov=CV.scored.sum()/CV.members.sum()
def nw(x,lag=2):
    x=np.asarray(x); n=len(x); e=x-x.mean(); g0=(e*e).sum()/n; s=g0
    for L in range(1,lag+1):
        g=(e[L:]*e[:-L]).sum()/n; s+=2*(1-L/(lag+1))*g
    return np.sqrt(s/n)
out={'coverage':cov,'cohorts':len(R)}
for v,g,ctrl,legs in [('LP1',R.ls.values,C1,2),('LP2',R.lo_ew.values,C2,1)]:
    dm=ctrl.mean(axis=0)
    d=dict(cohorts=len(g),positions=int(R.q.sum()*(2 if v=='LP1' else 1)),gross=g.mean(),
      exrnd=g.mean()-dm.mean(),pct=float((dm<g.mean()).mean()*100),ctrl_mean=dm.mean(),
      nw_se=nw(g),lb95=g.mean()-1.96*nw(g))
    for c in [0.0005,0.001,0.0015]:
        d[f'net{c}']=g.mean()-2*legs*c
    ex=R[~R.f.dt.year.isin([2008,2009])]
    gg=ex.ls.values if v=='LP1' else ex.lo_ew.values
    d['ex0809']=gg.mean()
    yr=pd.Series(g).groupby(R.f.dt.year.values).mean(); d['years']={int(k):round(x,4) for k,x in yr.items()}; d['pos_years']=f'{int((yr>0).sum())}/{len(yr)}'
    d['sd']=g.std(); d['mde']=2.8*g.std()/np.sqrt(len(g)/3)
    out[v]=d
out['LP1']['long_minus_spy']=(R.long-R.spy).mean(); out['LP1']['long_mean']=R.long.mean(); out['LP1']['short_mean']=R.short.mean()
out['LP2']['exspy']=R.lo_spy.mean(); out['LP2']['long_mean']=R.long.mean(); out['LP2']['spy_mean']=R.spy.mean(); out['LP2']['ew_mean']=R.ew.mean()
out['LP1']['win']=float((R.ls>0).mean()); out['LP2']['win']=float((R.lo_ew>0).mean())
json.dump(out,open('lp_results.json','w'),indent=1,default=float)
print(json.dumps(out,indent=1,default=float))
print(CV.assign(cov=CV.scored/CV.members)['cov'].min())
