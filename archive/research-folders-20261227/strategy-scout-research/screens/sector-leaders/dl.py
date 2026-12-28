import pandas as pd, yfinance as yf
t=[]
for e in ['xlc','xlk','xli']:
    d=pd.read_csv(f'hold_{e}.csv'); t+= [x for x in d['Ticker'] if isinstance(x,str) and x!='-']
t=sorted(set(t))
print(len(t))
d=yf.download(t,period='1y',interval='1d',progress=False,auto_adjust=False,group_by='ticker',threads=True)
out=[]
for s in t:
    try: x=d[s].dropna(subset=['Close']).copy()
    except Exception: continue
    if x.empty: continue
    x['sym']=s; x.index.name='date'; out.append(x.reset_index())
pd.concat(out).to_csv('prices.csv',index=False)
print('done',len(out))
