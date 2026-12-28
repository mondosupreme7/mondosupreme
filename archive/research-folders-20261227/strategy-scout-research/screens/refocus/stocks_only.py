import pandas as pd
d=pd.read_pickle('panel_feat.pkl')
t=pd.read_csv('/workspace/strategy-scout-research/sources/delisted/tiingo_supported_tickers.csv')
t=t[t.priceCurrency=='USD']
stocks=set(t[t.assetType=='Stock'].ticker.astype(str))
etfs=set(t[t.assetType=='ETF'].ticker.astype(str))
# also SEC company tickers
import json
sec=json.load(open('/workspace/catalyst-gap-dilution/cache/edgar/company_tickers_exchange.json'))
secsyms=set(r[2] for r in sec['data'])
d['is_stock']=d.sym.isin(stocks) & ~d.sym.isin(etfs - stocks)
# symbols unknown to tiingo: keep only if in SEC list and not ETF
unk=~d.sym.isin(stocks) & ~d.sym.isin(etfs)
d.loc[unk & d.sym.isin(secsyms), 'is_stock']=True
e=d[d.elig]
print('eligible stock-days', len(e), 'stock-classified', e.is_stock.mean())
print('unknown share', (~e.sym.isin(stocks) & ~e.sym.isin(etfs)).mean())
d['elig_stock']=d.elig & d.is_stock
print(d[d.elig_stock].groupby('year').agg(stock_days=('sid','size'), names=('sid','nunique')))
d.to_pickle('panel_feat.pkl')
