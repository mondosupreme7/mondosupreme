# download EDGAR submissions JSON for CIKs with an NT 10-K/10-Q in 2005-2015 (ticker mapping). <=8 req/s, resumable.
import pandas as pd, os, time, json, urllib.request, glob
D=pd.read_csv('nt_all.csv',parse_dates=['date'])
ciks=sorted(set(D[(D.date>='2005-01-01')&(D.date<='2015-12-31')].cik))
cached={}
for d in ['/workspace/wce-hh-1224/data/subs','/workspace/net-issuance/repo/paper-trading/practice/backtests/net-share-issuance/data/edgar_sub','../data/subs']:
    for f in glob.glob(d+'/CIK*.json'):
        if 'submissions-0' in f: continue
        cached[os.path.basename(f)]=f
todo=[c for c in ciks if f'CIK{c:010d}.json' not in cached and not os.path.exists(f'../data/nt_subs/CIK{c:010d}.json')]
print('ciks',len(ciks),'cached',len(ciks)-len(todo),'todo',len(todo),flush=True)
UA={'User-Agent':'StrategyTester research bot contact@example.com'}
import sys
W=int(sys.argv[1]); K=int(sys.argv[2])
todo=todo[K::W]
fail=0
for k,c in enumerate(todo):
    url=f'https://data.sec.gov/submissions/CIK{c:010d}.json'
    for a in range(5):
        try:
            r=urllib.request.urlopen(urllib.request.Request(url,headers=UA),timeout=30).read()
            open(f'../data/nt_subs/CIK{c:010d}.json','wb').write(r); break
        except urllib.error.HTTPError as e:
            if e.code==404:
                open(f'../data/nt_subs/CIK{c:010d}.404','w').close(); break
            time.sleep(2*(a+1))
        except Exception:
            time.sleep(2*(a+1))
    else: fail+=1
    time.sleep(0.13)
    if k%250==0: print(k,len(todo),'fail',fail,flush=True)
print('done fail',fail,flush=True)
