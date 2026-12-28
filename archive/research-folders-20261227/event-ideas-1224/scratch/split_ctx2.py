import json, os, re, sys
from split_text import text
raw=json.load(open('split_ann_raw2.json'))
seen=set()
for ck,v in raw.items():
    key=ck.split('|')[0]
    if key in seen: continue
    seen.add(key); print('##',key)
    docs={}
    for ck2,v2 in raw.items():
        if ck2.startswith(key+'|'):
            for h in v2['hits']: docs[h['id']]=h
    for h in sorted(docs.values(),key=lambda h:h['date']):
        p='../data/splitdocs/'+h['id'].replace(':','_').replace('/','_')
        if not os.path.exists(p): continue
        t=text(p)
        ctx=[]
        for m in re.finditer(r'(?i)(two|three|2|3|4|five|four)[\s-]*(for|:)[\s-]*(one|two|1|2)|stock split|split of|class c|stock dividend of',t):
            s=t[max(0,m.start()-140):m.end()+100]
            if re.search(r'(?i)reverse|in the event|adjustment',s): continue
            ctx.append(s)
        if ctx: print('   ',h['date'],h['form'],h['type'],'|',' ## '.join(ctx[:2])[:480])
