
import json, pandas as pd
rows=[]
for f in ['fv_mid.json','fv_large.json']:
    s=json.load(open(f))
    for k in s['rows']:
        for x in s['rows'][k]:
            t=x['text']; n=x['numbers']
            rows.append(dict(ticker=t['ticker'],company=t.get('company'),sector=t.get('sector'),industry=t.get('industry'),country=t.get('country'),sectype=t.get('securityType'),mcap=n.get('marketCap'),price=n.get('price'),avgvol=n.get('averageVolume')))
df=pd.DataFrame(rows).drop_duplicates('ticker')
print(len(df)); print(df.sectype.value_counts()); print(df.country.value_counts().head(8))
df=df[(df.mcap>=2000)&(df.mcap<=50000)]
print('in 2-50B',len(df))
df.to_csv('universe_2to50.csv',index=False)
