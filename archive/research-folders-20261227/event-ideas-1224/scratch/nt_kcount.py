# count-only liquidity screen using local kaggle price files (no returns)
import pandas as pd, os
K='/workspace/strategy-scout-research/sources/delisted/kaggle_huge/Stocks'
T=pd.read_csv('nt_ticker_map.csv')
D=pd.read_csv('nt_all.csv',parse_dates=['date']).sort_values(['cik','date'])
D['prev']=D.groupby('cik').date.shift(1)
d=D[(D.date>='2005-01-01')&(D.date<='2015-12-31')&D.prev.isna()].merge(T[['cik','t','in_kaggle','lab']],on='cik')
d=d[d.in_kaggle]
rows=[]
cache={}
for cik,t,dt in zip(d.cik,d.t,d.date):
    if t not in cache:
        p=pd.read_csv(f'{K}/{t.lower()}.us.txt',parse_dates=['Date'])
        cache[t]=p
    p=cache[t]
    h=p[p.Date<dt].tail(60)
    if len(h)<20: rows.append((cik,t,dt,None,None,p.Date.min(),p.Date.max())); continue
    px=h.Close.iloc[-1]; adv=(h.Close*h.Volume).mean()
    rows.append((cik,t,dt,px,adv,p.Date.min(),p.Date.max()))
R=pd.DataFrame(rows,columns=['cik','t','date','px','adv','pmin','pmax'])
R.to_csv('nt_kaggle_count.csv',index=False)
print('kaggle-priced first-time',len(R),'with history',R.px.notna().sum())
liq=R[(R.px>=5)&(R.adv>=5e6)]
print('liquid px>=5 adv>=5M',len(liq))
print(liq.groupby(liq.date.dt.year).size().to_dict())
print('no history', R.px.isna().sum())
