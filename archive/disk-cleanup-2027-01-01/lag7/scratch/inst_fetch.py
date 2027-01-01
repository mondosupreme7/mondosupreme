import json,os,time,sys
sys.argv=['x']
exec(open('scratch/inst_probe.py').read().split("if __name__")[0])
todo={1326801:[1326801],1067983:[1067983],1403161:[1403161],1141391:[1141391],1090727:[1090727],320187:[320187],1744489:[1001039,1744489],1652044:[1288776,1652044]}
for comp,ciks in todo.items():
    for cik in ciks:
        for r in filings(cik):
            if r[0] < '2008-06-01': continue
            f=f'data/edgar/inst/{cik}_{r[3]}.xml'
            if os.path.exists(f): continue
            try:
                c,names=instance(cik,r[3])
            except Exception as e:
                print('idx fail',cik,r,e); continue
            if not c:
                open(f+'.none','w').write(' '.join(names)); print('no instance',cik,r); continue
            b=s._get(f'https://www.sec.gov/Archives/edgar/data/{cik}/{r[3].replace("-","")}/{c[0]}', s.SEC_UA)
            open(f,'wb').write(b or b'')
            time.sleep(0.15)
    print('done',comp,flush=True)
