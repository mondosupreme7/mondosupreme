# fetch text of FTS hit documents (count/announcement-date pass only)
import json, os, time, urllib.request, re, html
UA={'User-Agent':'StrategyTester research bot contact@example.com'}
r=json.load(open('scratch/split_ann_raw.json'))
os.makedirs('data/splitdocs',exist_ok=True)
n=0; fail=0
for key,v in r.items():
    if 'err' in v: continue
    for h in v['hits']:
        adsh,fn=h['id'].split(':',1)
        dst='data/splitdocs/'+h['id'].replace(':','_').replace('/','_')
        if os.path.exists(dst): continue
        u=f"https://www.sec.gov/Archives/edgar/data/{int(v['cik'])}/{adsh.replace('-','')}/{fn}"
        try:
            b=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=90).read()
            open(dst,'wb').write(b); n+=1
        except Exception as e:
            fail+=1; print('fail',key,u,e,flush=True)
        time.sleep(0.13)
print('done',n,'fail',fail)
