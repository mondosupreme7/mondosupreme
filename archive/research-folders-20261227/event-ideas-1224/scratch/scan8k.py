import json, os, sys, urllib.request, time, re
from split_text import text
UA={'User-Agent':'StrategyTester research bot contact@example.com'}
def get(u):
    for a in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=90).read()
        except Exception as e: time.sleep(2+2*a)
    return None
c=int(sys.argv[1]); accs=sys.argv[2:]
os.makedirs('../data/splitdocs',exist_ok=True)
for acc in accs:
    nd=acc.replace('-','')
    b=get(f'https://www.sec.gov/Archives/edgar/data/{c}/{nd}/index.json'); time.sleep(0.13)
    if b is None: print('nofetch',acc); continue
    items=json.loads(b)['directory']['item']
    for it in items:
        fn=it['name']
        if not re.search(r'(?i)\.(htm|html|txt)$',fn) or 'index' in fn: continue
        dst=f'../data/splitdocs/{acc}_{fn}'
        if not os.path.exists(dst):
            bb=get(f'https://www.sec.gov/Archives/edgar/data/{c}/{nd}/{fn}'); time.sleep(0.13)
            if bb is None: continue
            open(dst,'wb').write(bb)
        t=text(dst)
        ctx=[t[max(0,m.start()-150):m.end()+120] for m in re.finditer(r'(?i)(two|three|2|3)[\s-]*(for|:)[\s-]*(one|two|1|2)|stock split|\d+% stock dividend|stock dividend',t)]
        ctx=[x for x in ctx if not re.search(r'(?i)reverse|in the event',x)]
        if ctx: print(acc,fn,'|',' ## '.join(ctx[:2])[:450])
