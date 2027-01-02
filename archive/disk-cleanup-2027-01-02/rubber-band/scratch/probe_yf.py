import yfinance as yf, time
t=time.time()
d=yf.download(['AAPL','MSFT','CELG','SPY','XLRE'], start='2003-01-01', end='2016-01-30', auto_adjust=False, actions=True, progress=False, group_by='ticker', threads=False)
print(time.time()-t, d.shape); print(d.columns.tolist()[:20]); print(d['AAPL'].dropna().head(2)); print(d['CELG'].dropna().shape)
