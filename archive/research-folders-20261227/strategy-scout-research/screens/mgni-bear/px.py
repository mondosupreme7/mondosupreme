import yfinance as yf, pandas as pd
for t in ['MGNI','SPY','PUBM','TTD']:
    d = yf.Ticker(t).history(period='2y', auto_adjust=False)
    d.to_csv(f'{t}_hist.csv')
    print(t, d.tail(4)[['Open','High','Low','Close','Volume']].round(2).to_string())
d=pd.read_csv('MGNI_hist.csv',index_col=0,parse_dates=True)
for n in [20,50,200]: print('SMA',n, round(d.Close.tail(n).mean(),2))
print('ADV20', round(d.Volume.tail(20).mean()), 'ADV50', round(d.Volume.tail(50).mean()))
print('52w hi/lo', d.High.tail(252).max(), d.Low.tail(252).min())
s=pd.read_csv('SPY_hist.csv',index_col=0,parse_dates=True)
for days in [21,63,126,252]:
    m=d.Close.iloc[-1]/d.Close.iloc[-1-days]-1; sp=s.Close.iloc[-1]/s.Close.iloc[-1-days]-1
    print(days,'MGNI %.1f%% SPY %.1f%% RS %.1f'%(m*100,sp*100,(m-sp)*100), d.index[-1-days])
print(d.tail(70)[['Open','High','Low','Close','Volume']].round(2).to_string())
