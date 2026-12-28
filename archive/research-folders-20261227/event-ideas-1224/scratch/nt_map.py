# count-only: map NT CIKs to tickers from submissions JSON
import pandas as pd, json, os, glob
D=pd.read_csv('nt_all.csv',parse_dates=['date'])
def find(c):
    n=f'CIK{c:010d}.json'
    for d in ['../data/nt_subs','/workspace/wce-hh-1224/data/subs','/workspace/net-issuance/repo/paper-trading/practice/backtests/net-share-issuance/data/edgar_sub','../data/subs']:
        if os.path.exists(f'{d}/{n}'): return f'{d}/{n}'
    return None
rows=[]
for c in sorted(set(D[(D.date>='2005-01-01')&(D.date<='2015-12-31')].cik)):
    f=find(c)
    if not f: rows.append((c,None,None,None,None)); continue
    j=json.load(open(f))
    rows.append((c,'|'.join(j.get('tickers') or []),'|'.join(str(x) for x in (j.get("exchanges") or [])),j.get('sic'),j.get('category')))
M=pd.DataFrame(rows,columns=['cik','tickers','exchanges','sic','category'])
M.to_csv('nt_cik_tickers.csv',index=False)
print('ciks',len(M),'no json',M.tickers.isna().sum(),'with ticker',(M.tickers.fillna('')!='').sum())
print(M.exchanges.value_counts().head(8))
