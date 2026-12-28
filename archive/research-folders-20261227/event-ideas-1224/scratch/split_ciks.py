import pandas as pd
o=pd.read_csv('scratch/split_events_classified.csv',parse_dates=['date'])
d=pd.read_csv('scratch/split_events_count.csv'); o['source']=d.source.values
m=pd.read_csv('../wce-hh-1224/data/label_cik_map.csv')
o=o.merge(m[['label','cik']],left_on='ticker',right_on='label',how='left')
sp=(o.source=='yahoo') & ((((o.adjfac-1).abs()>0.003)) | (o.ticker.isin(['GOOGL','JCI']) & ((o.flag-o.flag.round()).abs()>0.005)))
o['spinoff']=sp
print(o[sp][['date','ticker','flag','adjfac']].to_string())
k=o[~sp]
print('forward splits kept',len(k),'missing cik',k.cik.isna().sum(),k[k.cik.isna()].ticker.tolist())
print(k.groupby(k.date.dt.year).size().to_dict())
o.to_csv('scratch/split_events_cik.csv',index=False)
