import pandas as pd, numpy as np
for f in ['ev_K2_W30_mv25000_od1','ev_K2_W90_mv25000_od1','ev_K3_W90_mv25000_od1']:
    E=pd.read_pickle(f+'.pkl')
    E=E[(E.fd>='2021-01-01')&(E.fd<='2026-03-31')]
    m=E.groupby(E.fd.dt.to_period('M')).size()
    q=E.groupby(E.fd.dt.to_period('Q')).size()
    # Kish effective n for month clusters if ICC rho: deff = 1+(mbar-1)*rho
    mbar=(m**2).sum()/m.sum()
    print(f, 'test events', len(E), 'months with events', len(m), 'avg cluster size (size-weighted)', round(mbar,2), 'max month', m.max(), 'quarters', len(q))
    for rho in [0.05,0.1,0.2]:
        print('   rho',rho,'neff', round(len(E)/(1+(mbar-1)*rho),1))
    # repeat events same name within 6m
    E=E.sort_values('fd'); rep=0
    for cik,g in E.groupby('cik'):
        d=g.fd.values
        rep+=sum((d[i]-d[i-1])<np.timedelta64(182,'D') for i in range(1,len(d)))
    print('   repeat events same firm within 6m:', rep, 'distinct firms', E.cik.nunique())
