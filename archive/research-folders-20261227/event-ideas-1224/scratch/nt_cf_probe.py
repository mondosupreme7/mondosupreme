import zipfile, json, pandas as pd
z=zipfile.ZipFile('/workspace/prereg-struct-counts/companyfacts.zip')
names=set(z.namelist())
T=pd.read_csv('nt_cik_tickers.csv')
D=pd.read_csv('nt_all.csv',parse_dates=['date']).sort_values(['cik','date'])
D['prev']=D.groupby('cik').date.shift(1)
d=D[(D.date>='2005-01-01')&(D.date<='2015-12-31')&(D.prev.isna())]
d=d.merge(T[['cik','tickers']],on='cik')
miss=d[d.tickers.fillna('')=='']
print('first-time',len(d),'no current ticker',len(miss))
incf=sum(f'CIK{c:010d}.json' in names for c in miss.cik)
print('missing-ticker ciks in companyfacts',incf)
# probe dei
has=0; n=0
for c in miss.cik:
    f=f'CIK{c:010d}.json'
    if f not in names: continue
    j=json.loads(z.read(f)); n+=1
    dei=j.get('facts',{}).get('dei',{})
    if 'TradingSymbol' in dei: has+=1
    if n>=300: break
print('probed',n,'with TradingSymbol',has)
if n:
    print(list(dei.keys())[:20])
