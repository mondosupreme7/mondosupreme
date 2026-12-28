import pandas as pd, json, os, re, glob
from split_text import text
O=pd.read_csv('split_ann_pick.csv',parse_dates=['eff','ann8k','ann_any'])
O['ann']=O.ann8k.fillna(O.ann_any)
r=json.load(open('split_ann_raw.json'))
subs_cache={}
def acc_time(cik,fdate):
    fn=f'CIK{int(cik):010d}.json'
    if cik not in subs_cache:
        parts=[]
        for base in ['../../wce-hh-1224/data/subs/','../../net-issuance/repo/paper-trading/practice/backtests/net-share-issuance/data/edgar_sub/','../data/subs/']:
            if os.path.exists(base+fn):
                d=json.load(open(base+fn)); parts=[d['filings']['recent']]
                for x in d['filings'].get('files',[]):
                    for b2 in ['../../wce-hh-1224/data/subs/','../../net-issuance/repo/paper-trading/practice/backtests/net-share-issuance/data/edgar_sub/','../data/subs/']:
                        if os.path.exists(b2+x['name']): parts.append(json.load(open(b2+x['name']))); break
                break
        subs_cache[cik]=parts
    out=[]
    for p in subs_cache[cik]:
        for a,fd,at in zip(p['accessionNumber'],p['filingDate'],p['acceptanceDateTime']):
            if fd==fdate: out.append((a,at))
    return out
rows=[]
for _,e in O.iterrows():
    if pd.isna(e.ann): continue
    v=r.get(e.key,{})
    cik=v.get('cik')
    hits=[h for h in v.get('hits',[]) if h['date']==str(e.ann.date())]
    snips=[]
    for h in hits:
        p='../data/splitdocs/'+h['id'].replace(':','_').replace('/','_')
        if os.path.exists(p):
            t=text(p)
            m=re.search(r'(?i)(approv\w*|declar\w*|announc\w*|authoriz\w*)[^.]{0,200}?split',t)
            if m: snips.append(t[max(0,m.start()-60):m.end()+80])
    at=acc_time(cik,str(e.ann.date())) if cik else []
    rows.append(dict(key=e.key,eff=e.eff.date(),ann=e.ann.date(),lag=(e.eff-e.ann).days,forms=','.join(sorted(set(h['form'] for h in hits))),acc=';'.join(a+'@'+t for a,t in at),snip=(snips[0] if snips else '')[:200]))
R=pd.DataFrame(rows); R.to_csv('ann_review.csv',index=False)
for _,x in R.iterrows(): print(x.key,'|',x.ann,'|',x.lag,'|',x.forms,'|',x.acc,'|',x.snip)
