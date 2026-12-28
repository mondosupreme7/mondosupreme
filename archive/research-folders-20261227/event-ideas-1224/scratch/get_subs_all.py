import json, os, sys, time, urllib.request, shutil, pandas as pd
UA={'User-Agent':'StrategyTester research bot contact@example.com'}
os.makedirs('data/subs',exist_ok=True)
M=pd.read_csv('scratch/label_cik_all.csv')
ciks=sorted(set(M.cik))
SRC=['../wce-hh-1224/data/subs/','../net-issuance/repo/paper-trading/practice/backtests/net-share-issuance/data/edgar_sub/']
def have(fn):
    return os.path.exists('data/subs/'+fn) or any(os.path.exists(s+fn) for s in SRC)
def fetch(fn):
    for a in range(4):
        try:
            b=urllib.request.urlopen(urllib.request.Request('https://data.sec.gov/submissions/'+fn,headers=UA),timeout=60).read(); time.sleep(0.13)
            open('data/subs/'+fn,'wb').write(b); return True
        except Exception as e:
            time.sleep(2+2*a)
    print('fail',fn,flush=True); return False
nf=0
for i,c in enumerate(ciks):
    fn=f'CIK{c:010d}.json'
    if not have(fn): fetch(fn); nf+=1
    p='data/subs/'+fn
    if not os.path.exists(p):
        for s in SRC:
            if os.path.exists(s+fn): p=s+fn; break
    try: d=json.load(open(p))
    except Exception: continue
    for x in d.get('filings',{}).get('files',[]):
        # only older files can matter; fetch all missing
        if not have(x['name']): fetch(x['name']); nf+=1
    if i%100==0: print(i,len(ciks),'fetched',nf,flush=True)
print('done',len(ciks),'fetched',nf)
