import re,glob,csv,html
from html.parser import HTMLParser
def parse(fn):
    h=open(fn).read()
    rows=re.split(r'aria-rowindex="\d+" data-parity', h)[1:]
    out=[]
    for r in rows:
        cells=re.findall(r'data-column-id="(\w+)"[^>]*>(.*?)</div>', r, re.S)
        d={}
        for k,v in cells:
            txt=re.sub(r'<[^>]+>','',v)
            d[k]=html.unescape(txt).strip()
        m=re.search(r'data-ticker="([^"]+)"', r)
        if m: d['ticker']=m.group(1)
        if 'ticker' in d: out.append(d)
    return out
for v in ['111','161']:
    allr={}
    for fn in glob.glob(f'fv{v}_*.html'):
        for d in parse(fn):
            allr[d['ticker']]=d
    print(v,len(allr))
    if allr:
        keys=list(next(iter(allr.values())).keys())
        print(keys)
        with open(f'fv{v}.csv','w') as f:
            w=csv.DictWriter(f,fieldnames=keys); w.writeheader()
            for d in allr.values(): w.writerow(d)
