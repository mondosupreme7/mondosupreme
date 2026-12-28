# Yahoo v8 daily bars 2004-2016 for NT tickers not in survfree set. Resumable. usage: nt_yahoo.py W K
import pandas as pd, os, sys, time, json, urllib.request
W,K=int(sys.argv[1]),int(sys.argv[2])
T=pd.read_csv('nt_ticker_map.csv')
p=pd.read_parquet('../../survfree-data/prices.parquet',columns=['ticker'])
sf=set(p.ticker)
ts=sorted(set(t for t in T.t.dropna() if t not in sf))
todo=[t for t in ts if not os.path.exists(f'../data/nt_yahoo/{t}.json') and not os.path.exists(f'../data/nt_yahoo/{t}.404')]
todo=todo[K::W]
print('tickers',len(ts),'todo',len(todo),flush=True)
for k,t in enumerate(todo):
    url=f'https://query1.finance.yahoo.com/v8/finance/chart/{t}?period1=1072915200&period2=1456790400&interval=1d&events=div,split'
    for a in range(4):
        try:
            r=urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=30).read()
            open(f'../data/nt_yahoo/{t}.json','wb').write(r); break
        except urllib.error.HTTPError as e:
            if e.code in (404,400):
                open(f'../data/nt_yahoo/{t}.404','w').write(str(e.code)); break
            time.sleep(3*(a+1))
        except Exception:
            time.sleep(3*(a+1))
    time.sleep(0.25)
    if k%100==0: print(k,len(todo),flush=True)
print('done',flush=True)
