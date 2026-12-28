# download 10-K/10-Q primary docs, store gzipped plain text only (checkpoint: skip existing)
import pandas as pd, os, time, gzip, re, html, urllib.request, sys
from concurrent.futures import ThreadPoolExecutor
UA={'User-Agent':'StrategyTester research bot contact@example.com'}
F=pd.read_csv('scratch/filings_all.csv')
def totext(b):
    s=b.decode('latin-1')
    s=re.sub(r'(?is)<(script|style).*?</\1>',' ',s)
    s=re.sub(r'(?is)<ix:header>.*?</ix:header>',' ',s)
    s=re.sub(r'<[^>]+>',' ',s)
    s=html.unescape(s)
    return re.sub(r'\s+',' ',s)
lock_last=[0.0]
import threading
lk=threading.Lock()
def throttle():
    with lk:
        now=time.time(); wait=lock_last[0]+0.125-now
        if wait>0: time.sleep(wait)
        lock_last[0]=time.time()
def job(r):
    dst=f'data/lp_text/{r.cik}_{r.acc}.txt.gz'
    if os.path.exists(dst): return 0
    u=f"https://www.sec.gov/Archives/edgar/data/{r.cik}/{r.acc.replace('-','')}/{r.pdoc}"
    for a in range(4):
        throttle()
        try:
            b=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=120).read()
            t=totext(b)
            with gzip.open(dst+'.tmp','wt',encoding='utf-8') as f: f.write(t)
            os.replace(dst+'.tmp',dst); return 1
        except urllib.error.HTTPError as e:
            if e.code==404:
                open(dst+'.404','w').close(); return -1
            time.sleep(2+3*a)
        except Exception:
            time.sleep(2+3*a)
    open('scratch/lp_fail.txt','a').write(f'{r.cik},{r.acc},{u}\n'); return -2
rows=list(F.itertuples())
done=0; t0=time.time()
with ThreadPoolExecutor(2) as ex:
    for i,res in enumerate(ex.map(job,rows)):
        done+=1
        if done%500==0: print(done,len(rows),round(time.time()-t0),flush=True)
print('done',done,flush=True)
