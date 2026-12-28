import pandas as pd, numpy as np
M=pd.read_pickle('member_purchases.pkl')
M=M[(M.TRANS_ACQUIRED_DISP_CD=='A') & (M.lag>=0) & (M.lag<=30)]
# filing-level: one row per accession, sum value
F=M.groupby('ACCESSION_NUMBER').agg(tk=('tk','first'), cik=('ISSUERCIK','first'), fd=('fd','first'), ocik=('ocik','first'), rel=('rel','first'), val=('val','sum'), n_own=('n_own','first')).reset_index()
print('filings', len(F), 'multi-owner filings', (F.n_own>1).sum())
F['od']=F.rel.fillna('').str.contains('Director|Officer')
F.to_pickle('filings.pkl')
def events(F, K, W, minval, od_only, hold_days=None):
    X=F[F.val>=minval]
    if od_only: X=X[X.od]
    ev=[]
    for cik,g in X.groupby('cik'):
        g=g.sort_values('fd')
        dates=g.fd.values; owners=g.ocik.values
        prev=False
        for i in range(len(g)):
            lo=dates[i]-np.timedelta64(W,'D')
            m=(dates>=lo)&(dates<=dates[i])
            k=len(set(owners[m]))
            now=k>=K
            if now and not prev:
                ev.append((cik, g.tk.values[i], pd.Timestamp(dates[i]), k))
            prev=now
    E=pd.DataFrame(ev, columns=['cik','tk','fd','k'])
    return E
out=[]
for K in [2,3]:
  for W in [30,90]:
    for mv in [0, 25000]:
      for od in [True, False]:
        E=events(F,K,W,mv,od)
        E.to_pickle(f'ev_K{K}_W{W}_mv{mv}_od{int(od)}.pkl')
        def n(a,b): return ((E.fd>=a)&(E.fd<=b)).sum()
        out.append(dict(K=K,W=W,minval=mv,od=od, all=len(E), dev=n('2016-01-01','2020-12-31'), test=n('2021-01-01','2026-03-31'), recent=n('2025-07-01','2026-03-31'), names=E.cik.nunique()))
print(pd.DataFrame(out).to_string())
