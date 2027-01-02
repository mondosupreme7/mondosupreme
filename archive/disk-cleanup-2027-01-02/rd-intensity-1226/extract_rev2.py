import zipfile, json, pandas as pd, datetime
F=pd.read_parquet('data/facts_annual.parquet')
have=set(F.tag.unique())
FORMS={'10-K','10-K/A','20-F','20-F/A','40-F','10-KT','10-K405'}
BAD=['Cost','Deferred','Tax','Increase','Decrease','Gain','Proceeds','ProForma','RelatedPart','Segment','OtherOperating','Disposal','EquityMethod','FairValue','Lease','Sublease','Geographic','MajorCustomer','ExternalCustomers','Discontinued','Payments','Liability']
z=zipfile.ZipFile('/workspace/prereg-struct-counts/companyfacts.zip')
rows=[]
for n in z.namelist():
    if not n.endswith('.json'): continue
    try: j=json.loads(z.read(n))
    except: continue
    cik=int(j['cik']) if 'cik' in j else int(n.split('CIK')[1][:10])
    for ns in ('us-gaap','ifrs-full'):
        for tag,v in j.get('facts',{}).get(ns,{}).items():
            full=ns+':'+tag
            if full in have: continue
            if not any(k in tag for k in ['Revenue','Sales']): continue
            if any(b in tag for b in BAD): continue
            for u,xs in v.get('units',{}).items():
                if u!='USD': continue
                for x in xs:
                    if x.get('form') not in FORMS or not x.get('start'): continue
                    days=(datetime.date.fromisoformat(x['end'])-datetime.date.fromisoformat(x['start'])).days
                    if 330<=days<=385:
                        rows.append((cik,'rev2',full,x['filed'],x['end'],float(x['val']),x.get('form'),x.get('accn')))
R=pd.DataFrame(rows,columns=F.columns.tolist())
R['filed']=pd.to_datetime(R.filed); R['end']=pd.to_datetime(R.end)
print(len(R), R.tag.nunique())
print(R.tag.value_counts().head(40).to_string())
R.to_parquet('data/rev_extra.parquet')
