import json,glob,os,collections
seen=set(); rows=[]
for base in ['/workspace/catalyst-gap-dilution/cache/edgar/sub','/workspace/catalyst-study/work/edgar/sub']:
  for f in glob.glob(base+'/*.json'):
    b=os.path.basename(f)
    try: d=json.load(open(f))
    except: continue
    if '-' in b:
        bb=d if 'form' in d else d.get('filings',{}).get('recent',{}); cik=int(b.split('-')[0].replace('CIK',''))
    else:
        if 'filings' not in d: continue
        bb=d['filings']['recent']; cik=int(d['cik'])
    for fm,it,fd,acc in zip(bb.get('form',[]),bb.get('items',[]),bb.get('filingDate',[]),bb.get('accessionNumber',[])):
        if fm!='8-K': continue
        its=set(x.strip() for x in (it or '').split(','))
        for w in ('3.03','5.05','3.02','5.03'):
            if w in its and (acc,w) not in seen:
                seen.add((acc,w)); rows.append((w,cik,fd,acc))
c=collections.defaultdict(collections.Counter)
for w,cik,fd,acc in rows: c[w][fd[:4]]+=1
for w in c: print(w, sum(c[w].values()), dict(sorted(c[w].items())))
import pickle; pickle.dump(rows,open('items_rows.pkl','wb'))
