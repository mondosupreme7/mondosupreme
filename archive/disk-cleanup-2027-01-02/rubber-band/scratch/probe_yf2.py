import yfinance as yf, time, json, re
a=json.load(open('/workspace/catalyst-gap-dilution/cache/alpaca_assets.json'))
EX={'NYSE','NASDAQ','ARCA','AMEX','BATS'}
act=sorted(x['symbol'] for x in a if x['status']=='active' and x['exchange'] in EX and re.fullmatch(r'[A-Z]{1,5}',x['symbol']))
t=time.time()
d=yf.download(act[:200], start='2003-01-01', end='2016-01-30', auto_adjust=False, actions=True, progress=False, group_by='ticker', threads=True)
ok=sum(d[s]['Close'].notna().sum()>0 for s in act[:200])
print(round(time.time()-t,1), d.shape, 'ok', ok)
print(d['AAPL']['Stock Splits'][d['AAPL']['Stock Splits']>0])
