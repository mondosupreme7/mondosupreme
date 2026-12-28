# classify FTS hit docs for split announcements; count-only pass
import json, os, re, html, pandas as pd
from split_text import text
r=json.load(open('split_ann_raw.json'))
W=r'(?:two|three|four|five|seven|ten|2|3|4|5|7|10)\s*[- ]\s*for\s*[- ]\s*(?:one|two|1|2)|3\s*[- ]for\s*[- ]2|three\s*[- ]for\s*[- ]two|\d+(?:\.\d+)?\s*%\s*stock\s+(?:split|dividend)|split'
ANN=re.compile(r'(?i)(approv\w*|declar\w*|announc\w*|authoriz\w*)[^.]{0,200}?(stock\s+split|split\s+of|'+W+r')')
rows=[]
for key,v in r.items():
    if 'err' in v: continue
    for h in v['hits']:
        p='../data/splitdocs/'+h['id'].replace(':','_').replace('/','_')
        if not os.path.exists(p): rows.append((key,h['date'],h['form'],h['type'],'missing','')); continue
        t=text(p)
        m=ANN.search(t)
        snip=t[max(0,m.start()-80):m.end()+160] if m else ''
        # reverse split mention near
        rev = bool(m and re.search(r'(?i)reverse', t[max(0,m.start()-60):m.end()]))
        rows.append((key,h['date'],h['form'],h['type'],'ann' if m and not rev else ('rev' if rev else 'no'),snip))
D=pd.DataFrame(rows,columns=['key','fdate','form','type','cls','snip'])
D.to_csv('split_doc_class.csv',index=False)
print(D.cls.value_counts())
