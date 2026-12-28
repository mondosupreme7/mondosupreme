
import pandas as pd, yfinance as yf
t=['WMG','YUMC','JAN','HTHT','YUM','PFGC','VRDN','SNN','TSN','VLTO','EIX','ROL','OUT','ALC','VRSK','CART','MBGL','SPY']
d=yf.download(t,period='5d',interval='1d',progress=False,auto_adjust=False,group_by='ticker',threads=True)
rows=[]
for s in t:
    x=d[s].dropna(subset=['Close'])
    for dt,r in x.iloc[-2:].iterrows():
        rows.append(dict(sym=s,date=dt.date(),Open=r.Open,High=r.High,Low=r.Low,Close=r.Close,Volume=r.Volume))
df=pd.DataFrame(rows); df.to_csv('refresh_close.csv',index=False)
print(df.round(2).to_string())
