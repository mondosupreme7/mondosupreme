import pandas as pd, yfinance as yf, datetime as dt, json
t = pd.read_html('sp500_wiki.html')[0]
t.to_csv('sp500_constituents.csv', index=False)
tk = t['Symbol'].tolist()
print(len(tk), t.columns.tolist())
yt = [x.replace('.','-') for x in tk]
d = yf.download(yt, period='2y', interval='1d', auto_adjust=False, group_by='ticker', threads=True, progress=False)
d.to_pickle('prices.pkl')
