import json, os, re, pandas as pd, sys
sys.path.insert(0,'.')
from split_text import text
raw=json.load(open('split_ann_raw2.json'))
ANN=re.compile(r'(?i)(approv\w*|declar\w*|announc\w*|authoriz\w*)[^.]{0,200}?(stock\s+split|split|stock\s+dividend)')
for ck,v in raw.items():
    print('##',ck,v['cik'],v['total'])
    for h in sorted(v['hits'],key=lambda h:h['date']):
        p='../data/splitdocs/'+h['id'].replace(':','_').replace('/','_')
        if not os.path.exists(p): print('   ',h['date'],h['form'],h['type'],'MISSING'); continue
        t=text(p)
        sn=[t[max(0,m.start()-100):m.end()+120] for m in re.finditer(r'(?i)split|stock dividend',t)]
        sn=[s for s in sn if re.search(r'(?i)for|stock split|dividend',s)]
        print('   ',h['date'],h['form'],h['type'],'|', ' ## '.join(sn[:2])[:420])
