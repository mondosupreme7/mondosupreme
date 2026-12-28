import pandas as pd, numpy as np
d = pd.read_pickle('prices.pkl')
t = pd.read_csv('sp500_constituents.csv')
print('last dates:', d.index[-3:].tolist())
rows=[]
for s in t['Symbol']:
    y=s.replace('.','-')
    try:
        c = d[y]['Close'].dropna()
        a = d[y]['Adj Close'].dropna()
    except KeyError:
        rows.append(dict(sym=s, err='missing')); continue
    if len(c)<220: rows.append(dict(sym=s, err=f'len{len(c)}')); continue
    def rsi(x, n=14):
        delta=x.diff()
        up=delta.clip(lower=0); dn=-delta.clip(upper=0)
        au=up.ewm(alpha=1/n, adjust=False, min_periods=n).mean(); ad=dn.ewm(alpha=1/n, adjust=False, min_periods=n).mean()
        return 100-100/(1+au/ad)
    r=rsi(c); ra=rsi(a)
    sma=c.rolling(200).mean()
    rows.append(dict(sym=s, last=c.index[-1].date(), close=round(c.iloc[-1],2), rsi=round(r.iloc[-1],2), rsi_adj=round(ra.iloc[-1],2),
        rsi_prevclose=round(r.iloc[-2],2), sma200=round(sma.iloc[-1],2), dist=round((c.iloc[-1]/sma.iloc[-1]-1)*100,2),
        dist_prev=round((c.iloc[-2]/sma.iloc[-2]-1)*100,2), ret_1m=round((c.iloc[-1]/c.iloc[-22]-1)*100,1), ret_3m=round((c.iloc[-1]/c.iloc[-64]-1)*100,1)))
df=pd.DataFrame(rows)
df.to_csv('computed.csv', index=False)
print(df[df.get('err').notna()] if 'err' in df else 'no errs')
ok=df.dropna(subset=['rsi'])
print('n ok', len(ok))
print('\nLowest 25 RSI:'); print(ok.sort_values('rsi').head(25).to_string(index=False))
print('\nRSI<35 and |dist|<=5:'); print(ok[(ok.rsi<35)&(ok.dist.abs()<=5)].sort_values('rsi').to_string(index=False))
print('\nRSI<40 and |dist|<=3:'); print(ok[(ok.rsi<40)&(ok.dist.abs()<=3)].sort_values('rsi').to_string(index=False))
