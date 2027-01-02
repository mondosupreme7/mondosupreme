import zipfile, json, pandas as pd
FORMS={'10-K','10-K/A','20-F','20-F/A','40-F','10-KT','10-K405'}
z=zipfile.ZipFile('/workspace/prereg-struct-counts/companyfacts.zip')
rows=[]
for n in z.namelist():
    if not n.endswith('.json'): continue
    try: j=json.loads(z.read(n))
    except: continue
    cik=int(j['cik']) if 'cik' in j else int(n.split('CIK')[1][:10])
    filed=set(); revtags=set()
    for ns in ('us-gaap','ifrs-full','dei'):
        for tag,v in j.get('facts',{}).get(ns,{}).items():
            for u,xs in v.get('units',{}).items():
                for x in xs:
                    if x.get('form') in FORMS and x.get('filed'):
                        filed.add(x['filed'])
    for f in filed: rows.append((cik,f))
A=pd.DataFrame(rows,columns=['cik','filed']); A['filed']=pd.to_datetime(A.filed)
A.to_parquet('data/any_annual_filing.parquet')
print(len(A), A.cik.nunique(), A.filed.min())
