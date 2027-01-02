import pandas as pd, zipfile, json
A=pd.read_parquet('data/any_annual_filing.parquet')
for c in [1004980,884905,1437146,1553427,1571949]:
    fl=sorted(A[A.cik==c].filed.dt.date.astype(str))
    print(c, fl[:3])
z=zipfile.ZipFile('/workspace/prereg-struct-counts/companyfacts.zip')
for c in [849213,886982,1004434]:
    j=json.loads(z.read(f'CIK{c:010d}.json'))
    out=set()
    for ns,g in j['facts'].items():
        for tag,v in g.items():
            for u,xs in v.get('units',{}).items():
                for x in xs:
                    if x.get('form')=='10-K' and x['filed']<'2014-06-01' and x.get('start') and u=='USD':
                        if any(k in tag for k in ['Revenue','Sales','Income']) and not any(k in tag for k in ['Cost','Tax','Comprehensive']):
                            out.add(tag)
    print(c, sorted(out)[:40])
