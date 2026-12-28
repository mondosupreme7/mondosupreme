import json,glob,os,pickle,collections,re
subs={}
for base in ['/workspace/catalyst-gap-dilution/cache/edgar/sub','/workspace/catalyst-study/work/edgar/sub']:
  for f in glob.glob(base+'/*.json'):
    b=os.path.basename(f)
    if '-' in b: continue
    try: d=json.load(open(f))
    except: continue
    if 'cik' in d: subs[int(d['cik'])]=d
print('subs',len(subs), 'with tickers', sum(1 for d in subs.values() if d.get('tickers')))
ct=json.load(open('/workspace/catalyst-gap-dilution/cache/edgar/company_tickers.json'))
cur={int(v['cik_str']):v['ticker'] for v in ct.values()}
print('current cik->ticker',len(cur))
subj=pickle.load(open('d13_subjects.pkl','rb'))
ciks=set(x[1] for x in subj)
print('13D subject ciks',len(ciks),'in subs',len(ciks&set(subs)),'in current',len(ciks&set(cur)))
# submissions tickers for delisted?
ex=[(c,subs[c].get('name'),subs[c].get('tickers')) for c in list(ciks&set(subs))[:0]]
import itertools
n_t=sum(1 for c in ciks&set(subs) if subs[c].get('tickers'))
print('13D subj in subs with tickers',n_t)
pickle.dump({'subs_tick':{c:(d.get('tickers') or []) for c,d in subs.items()},'subs_name':{c:d.get('name') for c,d in subs.items()},'cur':cur},open('cik_tick.pkl','wb'))
