import json,os,time,gzip,urllib.request,importlib.util
spec=importlib.util.spec_from_file_location('s','study.py'); s=importlib.util.module_from_spec(spec); spec.loader.exec_module(s)
ciks=sorted({c for t,cs in s.P1_CANDS.values() for c in cs}|{1001039,1649338})
for cik in ciks:
    f=f'data/edgar/sub/CIK{cik:010d}.json'
    if os.path.exists(f): continue
    b=s._get(f'https://data.sec.gov/submissions/CIK{cik:010d}.json', s.SEC_UA)
    open(f,'wb').write(b); time.sleep(0.2)
    d=json.loads(b)
    for extra in d['filings'].get('files',[]):
        fe='data/edgar/sub/'+extra['name']
        if not os.path.exists(fe):
            open(fe,'wb').write(s._get('https://data.sec.gov/submissions/'+extra['name'], s.SEC_UA)); time.sleep(0.2)
print('subs done', len(ciks))
