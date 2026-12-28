import pandas as pd, numpy as np, json, datetime as dt
from zoneinfo import ZoneInfo
def etf(s):
    j=json.load(open(f'../../candidates/{s}.json'))['chart']['result'][0]
    q=j['indicators']['quote'][0]
    return pd.DataFrame({'date':[pd.Timestamp(dt.datetime.fromtimestamp(t,ZoneInfo('America/New_York')).date()) for t in j['timestamp']],'Close':q['close'],'High':q['high'],'Low':q['low'],'Adj Close':j['indicators']['adjclose'][0]['adjclose'],'Volume':q['volume']}).dropna()
p=pd.read_csv('prices.csv',parse_dates=['date'])
E={s:etf(s) for s in ['SPY','XLC','XLK','XLI']}
sec={}
for e in ['xlc','xlk','xli']:
    for t in pd.read_csv(f'hold_{e}.csv')['Ticker']:
        if isinstance(t,str) and t!='-': sec.setdefault(t,e.upper())
def rets(c,k): return c.iloc[-1]/c.iloc[-1-k]-1
er={s:{k:rets(E[s]['Adj Close'].reset_index(drop=True),k) for k in (21,63)} for s in E}
rows=[]
for s,g in p.groupby('sym'):
    g=g.sort_values('date').reset_index(drop=True)
    if len(g)<210 or s not in sec: continue
    c=g['Close']; a=g['Adj Close']
    s20=c.rolling(20).mean(); s50=c.rolling(50).mean(); s200=c.rolling(200).mean()
    hi52=g['High'].iloc[-252:].max()
    adv50=g['Volume'].iloc[-51:-1].mean()  # prior 50 full sessions
    etf_s=sec[s]
    r=dict(sym=s,etf=etf_s,close=c.iloc[-1],sma20=s20.iloc[-1],sma50=s50.iloc[-1],sma200=s200.iloc[-1],
      sl20_5=s20.iloc[-1]/s20.iloc[-6]-1, sl50_10=s50.iloc[-1]/s50.iloc[-11]-1, sl200_20=s200.iloc[-1]/s200.iloc[-21]-1,
      r21=rets(a,21), r63=rets(a,63), rs21=rets(a,21)-er[etf_s][21], rs63=rets(a,63)-er[etf_s][63], rsspy21=rets(a,21)-er['SPY'][21], rsspy63=rets(a,63)-er['SPY'][63],
      fromhi=c.iloc[-1]/hi52-1, hi52=hi52, adv50=adv50,
      rng10_hi=g['High'].iloc[-10:].max(), rng10_lo=g['Low'].iloc[-10:].min(), rng15_hi=g['High'].iloc[-15:].max(), rng15_lo=g['Low'].iloc[-15:].min())
    rows.append(r)
df=pd.DataFrame(rows)
df['above']= (df.close>df.sma20)&(df.close>df.sma50)
df['rising']=(df.sl20_5>0)&(df.sl50_10>0)
df['beat']=(df.rs21>0)&(df.rs63>0)
df['near']=df.fromhi>=-0.08
df['liq']=df.adv50>1e6
df.to_csv('metrics.csv',index=False)
pd.set_option('display.width',250); pd.set_option('display.max_rows',300)
cols=['sym','etf','close','sma20','sma50','sl20_5','sl50_10','r21','r63','rs21','rs63','fromhi','adv50','above','rising','beat','near','liq']
f=df[df.above&df.rising&df.beat&df.liq].sort_values(['etf','fromhi'],ascending=[True,False])
print(f[cols].round(3).to_string())
print(df.groupby('etf').size())
