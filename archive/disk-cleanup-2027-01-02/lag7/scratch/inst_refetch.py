import glob,os,json,time,sys,re
sys.argv=['x']
sys.path.insert(0,'/workspace/lag7')
import importlib.util
spec=importlib.util.spec_from_file_location('s','study.py'); s=importlib.util.module_from_spec(spec); spec.loader.exec_module(s)
for f in sorted(glob.glob('data/edgar/inst/*.xml')):
    x=open(f,errors='replace').read()
    if 'EntityCommonStockSharesOutstanding' in x and '<Element Id=' not in x[:3000]: continue
    b=os.path.basename(f)[:-4]; cik,acc=b.split('_'); a=acc.replace('-','')
    idx=json.loads(s._get(f'https://www.sec.gov/Archives/edgar/data/{int(cik)}/{a}/index.json', s.SEC_UA))
    names=[i['name'] for i in idx['directory']['item']]
    c=[n for n in names if n.endswith('.xml') and not re.search(r'_(cal|def|lab|pre)\.xml$',n) and n not in ('FilingSummary.xml','defnref.xml') and not n.startswith('R')]
    print(b, c)
    if len(c)==1:
        d=s._get(f'https://www.sec.gov/Archives/edgar/data/{int(cik)}/{a}/{c[0]}', s.SEC_UA)
        open(f,'wb').write(d)
    time.sleep(0.15)
