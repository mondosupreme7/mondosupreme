# count-only pass: announcement dates from EDGAR full-text search (8-K/DEF 14A/PRE 14A/DEFM14A docs mentioning "split"), window [eff-150d, eff]
import pandas as pd, json, time, urllib.request, urllib.parse, os, re
UA={'User-Agent':'StrategyTester research bot contact@example.com'}
o=pd.read_csv('scratch/split_events_cik.csv',parse_dates=['date'])
man={'KMG-200608':73309,'LEHMQ-201203':806085,'NCR':70866,'PD-200703':78066,'TXU-200710':1023291}
k=o[~o.spinoff].copy()
k['cik']=[man.get(t,c) for t,c in zip(k.ticker,k.cik)]
os.makedirs('data/fts',exist_ok=True)
cache='scratch/split_ann_raw.json'
raw=json.load(open(cache)) if os.path.exists(cache) else {}
for i,(dt,t,c) in enumerate(zip(k.date,k.ticker,k.cik)):
    key=f'{t}_{dt.date()}'
    if key in raw and 'err' not in raw[key]: continue
    if pd.isna(c): raw[key]={'err':'nocik'}; continue
    a=(dt-pd.Timedelta(days=150)).date(); b=dt.date()
    q=urllib.parse.urlencode({'q':'"split"','ciks':f'{int(c):010d}','dateRange':'custom','startdt':str(a),'enddt':str(b)})
    u='https://efts.sec.gov/LATEST/search-index?'+q
    for attempt in range(5):
      try:
        d=json.loads(urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=60).read())
        hits=[]
        for h in d['hits']['hits']:
            s=h['_source']; hits.append({'id':h['_id'],'date':s['file_date'],'form':s['form'],'type':s.get('file_type'),'items':s.get('items')})
        raw[key]={'total':d['hits']['total']['value'],'hits':hits,'cik':int(c)}
        break
      except Exception as e:
        raw[key]={'err':str(e)}; time.sleep(2+3*attempt)
    time.sleep(0.15)
    if i%20==0: json.dump(raw,open(cache,'w')); print(i,flush=True)
json.dump(raw,open(cache,'w'))
print('done',len(raw), sum('err' in v for v in raw.values()))
