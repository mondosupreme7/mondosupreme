# cosine similarity (raw term counts, lowercase alphabetic tokens) for each pair; checkpoint every 2000
import pandas as pd, numpy as np, gzip, os, re, collections, math
P=pd.read_csv('lp_pairs.csv')
tok=re.compile(r'[a-z]+')
cache={}
def vec(cik,acc):
    k=(cik,acc)
    if k in cache: return cache[k]
    f=f'../data/lp_text/{cik}_{acc}.txt.gz'
    if not os.path.exists(f): return None
    t=gzip.open(f,'rt',encoding='utf-8',errors='ignore').read().lower()
    v=collections.Counter(tok.findall(t))
    if len(cache)>400: cache.clear()
    cache[k]=v
    return v
def cos(a,b):
    if len(a)>len(b): a,b=b,a
    dot=sum(v*b.get(k,0) for k,v in a.items())
    na=math.sqrt(sum(v*v for v in a.values())); nb=math.sqrt(sum(v*v for v in b.values()))
    return dot/(na*nb) if na>0 and nb>0 else np.nan
P=P.sort_values(['cik','rdate'])
out='lp_sims.csv'
done=set()
if os.path.exists(out): done=set(pd.read_csv(out).acc)
buf=[]; n=0
for r in P.itertuples():
    if r.acc in done: continue
    a=vec(r.cik,r.acc); b=vec(r.cik,r.pacc)
    s=cos(a,b) if a is not None and b is not None else np.nan
    buf.append((r.cik,r.form,r.acc,s,len(a) if a else 0,len(b) if b else 0)); n+=1
    if len(buf)>=1000:
        pd.DataFrame(buf,columns=['cik','form','acc','sim','na','nb']).to_csv(out,mode='a',header=not os.path.exists(out),index=False); buf=[]
        print(n,flush=True)
if buf: pd.DataFrame(buf,columns=['cik','form','acc','sim','na','nb']).to_csv(out,mode='a',header=not os.path.exists(out),index=False)
print('done',n)
