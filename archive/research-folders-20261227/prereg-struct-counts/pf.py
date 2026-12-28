import pandas as pd, numpy as np
E=pd.read_pickle('ev_K2_W30_mv25000_od1.pkl')
p=pd.read_pickle('/workspace/lowvol/data/panel.pkl')
CL=p['CL'].copy(); CL.index=pd.to_datetime(CL.index)
cal=CL.index[CL.index>='2015-06-01']
H=pd.read_csv('/workspace/stock-trader/dojidad-count/sp500_hist.csv'); H['date']=pd.to_datetime(H.date); H=H.sort_values('date')
def members(d):
    j=np.searchsorted(H.date.values, np.datetime64(d), side='right')-1
    return set(H.tickers.iloc[j].split(','))
# entry session: first session strictly after filing date
E=E.copy()
E['entry']=[cal[np.searchsorted(cal.values, np.datetime64(d), side='right')] if np.searchsorted(cal.values, np.datetime64(d), side='right')<len(cal) else pd.NaT for d in E.fd]
print('price coverage of event tickers', E.tk.isin(CL.columns).mean(), sorted(set(E[~E.tk.isin(CL.columns)].tk))[:30])
me = pd.Series(cal, index=cal).groupby(cal.to_period('M')).max()
res={}
for hold in [3,6,12]:
    rows=[]
    for d in me.values:
        d=pd.Timestamp(d)
        start=d-pd.DateOffset(months=hold)
        act=E[(E.entry<=d)&(E.entry>start)&E.tk.isin(CL.columns)]
        names=set(act.tk)&members(d)
        rows.append((d,len(names),len(act)))
    R=pd.DataFrame(rows, columns=['d','names','events']).set_index('d')
    res[hold]=R
    for lab,a,b in [('2016-2020','2016-01-01','2020-12-31'),('2021-2026-03','2021-01-01','2026-03-31'),('2025-07+','2025-07-01','2026-03-31')]:
        x=R[(R.index>=a)&(R.index<=b)]
        print(f'hold {hold}m {lab}: months {len(x)} median names {x.names.median()} min {x.names.min()} p10 {x.names.quantile(.1)} max {x.names.max()} zero-months {(x.names==0).sum()}')
# events per year
E['y']=E.fd.dt.year
print(E.groupby('y').size().to_dict())
