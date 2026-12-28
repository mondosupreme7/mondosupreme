
import json, collections
allr={}
for f in ['fv_ov.json','fv_ov_desc.json']:
    s=json.load(open(f)); rows=[x for k in sorted(s['rows'],key=int) for x in s['rows'][k]]
    for x in rows: allr[x['text']['ticker']]=x
print('union',len(allr))
ts=sorted(allr); 
# find gap
miss=[]
import string
print(ts[0], ts[-1])
# letters distribution
c=collections.Counter(t[0] for t in ts); print(sorted(c.items()))
mc=[x['numbers'].get('marketCap') for x in allr.values()]
import statistics
print('mcap min',min(m for m in mc if m), 'max', max(m for m in mc if m))
print('mcap<2000:', sum(1 for m in mc if m and m<2000), 'mcap>50000', sum(1 for m in mc if m and m>50000))
json.dump(list(allr.values()),open('fv_union.json','w'))
