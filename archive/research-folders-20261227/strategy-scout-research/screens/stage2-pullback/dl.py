import pandas as pd, yfinance as yf, time
u=pd.read_csv('../data/universe.csv')['sym'].tolist()+['SPY','QQQ','XLK','XLI','XLC','XLY','XLV']
u=[s.replace('.','-') for s in u if isinstance(s,str) and '^' not in s and '/' not in s]
out=[]
B=250
for i in range(0,len(u),B):
    ch=u[i:i+B]
    d=None
    for attempt in range(3):
        try:
            d=yf.download(ch,period='2y',interval='1d',progress=False,auto_adjust=False,group_by='ticker',threads=True)
            break
        except Exception as e:
            print('err',e,flush=True); time.sleep(5)
    if d is None: continue
    for t in ch:
        try:
            x=d[t].dropna(subset=['Close']).copy()
        except Exception:
            continue
        if x.empty: continue
        x['sym']=t
        x.index.name='date'
        out.append(x.reset_index())
    print(i,len(out),flush=True)
pd.concat(out).to_csv('prices_2y.csv',index=False)
print('done')
