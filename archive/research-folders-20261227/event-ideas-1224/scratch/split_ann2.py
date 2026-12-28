# second count-only pass for events without an announcement hit: historical CIKs + broader queries (split, 'stock dividend')
import pandas as pd, json, time, urllib.request, urllib.parse, os
UA={'User-Agent':'StrategyTester research bot contact@example.com'}
fix={'APC-201908':773910,'CB-201601':20171,'CI':701221,'ETN':31277,'JCI-201609':53669,'NE-202102':1169055,
     'SUN-201210':95304,'TIN-201202':731939,'TT':216228,'WFT':32908}
keys=['APC-201908_2006-05-30','CB-201601_2006-04-19','CI_2007-06-05','CVH-201305_2005-10-18','CVS_2005-06-07','DHR_2010-06-14','EMN_2011-10-04','ETN_2011-03-01','FISV_2013-12-17','GIS_2010-06-09','GOOGL_2014-04-03','JCI-201609_2007-10-03','NE-202102_2007-08-29','PCAR_2006-08-11','PCAR_2007-10-10','SIAL-201511_2007-01-03','SUN-201210_2005-08-02','TIN-201202_2005-04-04','TROW_2006-06-26','TT_2005-09-02','WFT_2005-12-01','WFT_2008-05-27']
r0=json.load(open('split_ann_raw.json'))
cache='split_ann_raw2.json'
raw=json.load(open(cache)) if os.path.exists(cache) else {}
os.makedirs('../data/splitdocs',exist_ok=True)
def get(u):
    for a in range(5):
        try: return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=90).read()
        except Exception as e: err=e; time.sleep(2+3*a)
    print('fail',u,err); return None
for key in keys:
    t,d=key.rsplit('_',1); eff=pd.Timestamp(d)
    cik=fix.get(t) or r0.get(key,{}).get('cik')
    for q in ['"split"','"stock dividend"']:
        ck=key+'|'+q
        if ck in raw: continue
        p=urllib.parse.urlencode({'q':q,'ciks':f'{int(cik):010d}','dateRange':'custom','startdt':str((eff-pd.Timedelta(days=150)).date()),'enddt':str(eff.date())})
        b=get('https://efts.sec.gov/LATEST/search-index?'+p); time.sleep(0.15)
        if b is None: continue
        dd=json.loads(b); hits=[]
        for h in dd['hits']['hits']:
            s=h['_source']; hits.append({'id':h['_id'],'date':s['file_date'],'form':s['form'],'type':s.get('file_type')})
        raw[ck]={'cik':int(cik),'total':dd['hits']['total']['value'],'hits':hits}
        json.dump(raw,open(cache,'w'))
    for ck,v in raw.items():
        if not ck.startswith(key+'|'): continue
        for h in v['hits']:
            adsh,fn=h['id'].split(':',1)
            dst='../data/splitdocs/'+h['id'].replace(':','_').replace('/','_')
            if os.path.exists(dst): continue
            b=get(f"https://www.sec.gov/Archives/edgar/data/{v['cik']}/{adsh.replace('-','')}/{fn}"); time.sleep(0.13)
            if b is not None: open(dst,'wb').write(b)
for key in keys:
    print(key, [(ck.split('|')[1], v['cik'], v['total'], sorted(set((h['date'],h['form']) for h in v['hits']))) for ck,v in raw.items() if ck.startswith(key+'|')])
