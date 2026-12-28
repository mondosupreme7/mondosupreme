import pandas as pd, numpy as np, json
exec(open('split_run.py').read().split("out={}")[0])
res=json.load(open('split_results_partial.json'))
for v in ['S1','S2']:
    D=pd.read_csv(f'split_trades_{v}.csv')
    keys=set(D.key)
    per=[]
    for _,e in R.iterrows():
        if e.key not in keys: continue
        je=e.jA+2 if v=='S1' else e.jT-5; jx=e.jT
        a=fill_idx(e.i,je); b=fill_idx(e.i,jx)
        pool=np.where(M[:,a] & ~np.isnan(C[:,a]) & (C[:,a]>0))[0]; pool=pool[pool!=e.i]
        draws=rng.choice(pool,500,replace=True)
        rr=[]
        for q in draws:
            bb=fill_idx(q,b); rr.append(C[q,bb]/C[q,a]-1 if bb is not None and bb>a else np.nan)
        per.append(rr)
    P=np.array(per)  # events x 500
    dm=np.nanmean(P,axis=0)
    g=D.gross.mean()
    pct=float((dm<g).mean()*100)
    res[v]['ctrl_pct']=pct; res[v]['ctrl_mean']=float(np.nanmean(dm)); res[v]['ctrl_p95']=float(np.nanpercentile(dm,95))
    # hold days
    res[v]['n_proxy']=int((D.src=='proxy T0-35cd').sum())
    npx=D[D.src!='proxy T0-35cd']; res[v]['exspy_noproxy']=float(npx.exspy.mean()); res[v]['n_noproxy']=len(npx)
    print(v,'pct',pct,'ctrl mean',np.nanmean(dm),'p95',np.nanpercentile(dm,95),'exspy no-proxy',res[v]['exspy_noproxy'],len(npx))
json.dump(res,open('split_results.json','w'),indent=1,default=str)
