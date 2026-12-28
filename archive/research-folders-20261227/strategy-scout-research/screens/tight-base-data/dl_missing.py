
import pandas as pd, yfinance as yf
t=['BEPC','BFAM','CECO','IBRX','IRDM','NESR','RLX','UCB','XIFR','BSBR','BTSG','MAA','PAA','SUI','U','UAL','UMC','WES','SPY']
d=yf.download(t,period='1y',interval='1d',progress=False,auto_adjust=False,group_by='ticker',threads=True)
out=[]
for s in t:
    try: x=d[s].dropna(subset=['Close']).copy()
    except Exception as e: print(s,'err',e); continue
    if x.empty: print(s,'empty'); continue
    x['sym']=s; x.index.name='date'; out.append(x.reset_index())
    print(s,len(x),x.index[-1].date(), round(x.Close.iloc[-1],2))
if out: pd.concat(out).to_csv('missing_prices.csv',index=False)
