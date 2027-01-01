import json,os,re,sys,importlib.util
spec=importlib.util.spec_from_file_location('s','study.py'); s=importlib.util.module_from_spec(spec); spec.loader.exec_module(s)
def filings(cik):
    d=json.load(open(f'data/edgar/sub/CIK{cik:010d}.json'))
    parts=[d['filings']['recent']]+[json.load(open('data/edgar/sub/'+x['name'])) for x in d['filings'].get('files',[])]
    rows=[]
    for p in parts:
        for i in range(len(p['form'])):
            if p['form'][i] in ('10-K','10-Q','10-K/A','10-Q/A'):
                rows.append((p['filingDate'][i],p['acceptanceDateTime'][i],p['form'][i],p['accessionNumber'][i],p['primaryDocument'][i]))
    return sorted(rows)
def instance(cik, acc):
    a=acc.replace('-','')
    idx=json.loads(s._get(f'https://www.sec.gov/Archives/edgar/data/{cik}/{a}/index.json', s.SEC_UA))
    names=[i['name'] for i in idx['directory']['item']]
    c=[n for n in names if n.endswith('_htm.xml')]
    if not c:
        c=[n for n in names if n.endswith('.xml') and not re.search(r'_(cal|def|lab|pre)\.xml$', n) and n not in ('FilingSummary.xml',)]
    return c, names
def shares(xml):
    out=[]
    for m in re.finditer(r'<(?:dei:)?EntityCommonStockSharesOutstanding\b([^>]*)>([^<]*)<', xml):
        attrs=m.group(1); ctx=re.search(r'contextRef="([^"]+)"', attrs)
        cid=ctx.group(1) if ctx else None
        cm=re.search(r'<(?:xbrli:)?context id="%s"[^>]*>(.*?)</(?:xbrli:)?context>'%re.escape(cid), xml, re.S) if cid else None
        c=cm.group(1) if cm else ''
        inst=re.search(r'<(?:xbrli:)?instant>([^<]*)<', c)
        mem=re.findall(r'>([^<>]*Member)<', c)
        scale=re.search(r'scale="(-?\d+)"', attrs)
        v=m.group(2).strip().replace(',','')
        try: v=float(v)*(10**int(scale.group(1)) if scale else 1)
        except: v=None
        out.append((inst.group(1) if inst else None, mem, v))
    return out
if __name__=='__main__':
    for cik, yr in [(1326801,'2013'),(1067983,'2010'),(1067983,'2020'),(1403161,'2015'),(1001039,'2012'),(320187,'2013'),(1090727,'2015'),(1288776,'2012')]:
        r=[x for x in filings(cik) if x[0].startswith(yr)][0]
        c,names=instance(cik, r[3])
        print(cik, r, c)
        if c:
            xml=s._get(f'https://www.sec.gov/Archives/edgar/data/{cik}/{r[3].replace("-","")}/{c[0]}', s.SEC_UA).decode('utf-8','replace')
            print('   ', shares(xml))
