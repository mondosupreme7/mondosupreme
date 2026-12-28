import json, os, glob, sys, urllib.request, time
UA={'User-Agent':'StrategyTester research bot contact@example.com'}
def subs(c):
    fn=f'CIK{c:010d}.json'
    for base in ['../../wce-hh-1224/data/subs/','../../net-issuance/repo/paper-trading/practice/backtests/net-share-issuance/data/edgar_sub/','../data/subs/']:
        if os.path.exists(base+fn):
            d=json.load(open(base+fn)); parts=[d['filings']['recent']]
            for x in d['filings'].get('files',[]):
                for b2 in ['../../wce-hh-1224/data/subs/','../../net-issuance/repo/paper-trading/practice/backtests/net-share-issuance/data/edgar_sub/','../data/subs/']:
                    if os.path.exists(b2+x['name']): parts.append(json.load(open(b2+x['name']))); break
            return d.get('name'), parts
    os.makedirs('../data/subs',exist_ok=True)
    b=urllib.request.urlopen(urllib.request.Request('https://data.sec.gov/submissions/'+fn,headers=UA),timeout=60).read()
    open('../data/subs/'+fn,'wb').write(b); time.sleep(0.2)
    return subs(c)
c=int(sys.argv[1]); a=sys.argv[2]; b=sys.argv[3]
name,parts=subs(c); print(name)
for r in parts:
    for acc,fm,fd,acc_t,items,pd_ in zip(r['accessionNumber'],r['form'],r['filingDate'],r['acceptanceDateTime'],r['items'],r['primaryDocument']):
        if a<=fd<=b and fm.startswith(('8-K','10-','DEF','PRE','6-K')):
            print(fd,acc_t,fm,items,acc,pd_)
