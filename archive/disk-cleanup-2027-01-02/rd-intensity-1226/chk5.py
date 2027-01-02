import pandas as pd, zipfile, json
F=pd.read_parquet('data/facts_annual.parquet')
print(F[(F.cik==30419)].groupby(['kind','tag']).size())
z=zipfile.ZipFile('/workspace/prereg-struct-counts/companyfacts.zip')
for c in [30419,849213]:
    n=f'CIK{c:010d}.json'
    if n not in z.namelist(): print(c,'not in zip'); continue
    j=json.loads(z.read(n))
    out=set()
    for ns,g in j['facts'].items():
        for tag,v in g.items():
            for u,xs in v.get('units',{}).items():
                for x in xs:
                    if x.get('form','').startswith(('10-K','20-F')) and x['filed']<'2016-01-01':
                        out.add((x['form'],tag))
    print(c, sorted(set(t for f,t in out if 'even' in t or 'Sale' in t or 'Operating' in t))[:30])
