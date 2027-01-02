import json, glob, os, collections, pandas as pd
t2c=collections.defaultdict(set)
files=[]
for d in ['/workspace/net-issuance/repo/paper-trading/practice/backtests/net-share-issuance/data/edgar_sub','/workspace/stock-trader/practice/candidate-screen-2026-12-24/sub_all','/workspace/stock-trader/practice/candidate-screen-2026-12-24/sub_extra','/workspace/wce-hh-1224/data/subs']:
    files+=glob.glob(d+'/*.json')
n=0
for p in files:
    try: j=json.load(open(p))
    except: continue
    cik=j.get('cik')
    if cik is None: continue
    cik=int(cik); n+=1
    for t in j.get('tickers') or []:
        t2c[t.upper().replace('.','-')].add(cik)
print('files',n,'tickers',len(t2c))
S=pd.read_pickle('/workspace/prereg-struct-counts/subs.pkl')
S['tk']=S.ISSUERTRADINGSYMBOL.astype(str).str.upper().str.strip().str.replace('.','-',regex=False)
for tk,g in S.groupby('tk'):
    for c in g.ISSUERCIK.unique():
        try: t2c[tk].add(int(c))
        except: pass
ct=json.load(open('data/company_tickers.json'))
for v in ct.values(): t2c[v['ticker'].upper().replace('.','-')].add(int(v['cik_str']))
import pickle
pickle.dump(dict(t2c),open('data/ticker_cik_multi.pkl','wb'))
M=pd.read_csv('data/members_dev.csv')
labs=M[['label','base']].drop_duplicates()
hit=sum(b in t2c for b in labs.base)
print('labels',len(labs),'base ticker mapped',hit)
print(sorted(set(b for b in labs.base if b not in t2c)))
