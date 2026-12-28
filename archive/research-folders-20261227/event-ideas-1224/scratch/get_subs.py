import json, os, sys, time, urllib.request
UA={'User-Agent':'StrategyTester research bot contact@example.com'}
for c in [int(x) for x in sys.argv[1:]]:
    fn=f'CIK{c:010d}.json'
    if any(os.path.exists(b+fn) for b in ['data/subs/','../wce-hh-1224/data/subs/','../net-issuance/repo/paper-trading/practice/backtests/net-share-issuance/data/edgar_sub/']): continue
    d=json.loads(urllib.request.urlopen(urllib.request.Request('https://data.sec.gov/submissions/'+fn,headers=UA),timeout=60).read()); time.sleep(0.15)
    open('data/subs/'+fn,'w').write(json.dumps(d))
    for x in d['filings'].get('files',[]):
        if any(os.path.exists(b+x['name']) for b in ['data/subs/','../net-issuance/repo/paper-trading/practice/backtests/net-share-issuance/data/edgar_sub/']): continue
        b=urllib.request.urlopen(urllib.request.Request('https://data.sec.gov/submissions/'+x['name'],headers=UA),timeout=60).read(); time.sleep(0.15)
        open('data/subs/'+x['name'],'wb').write(b)
    print('got',c,d.get('name'))
