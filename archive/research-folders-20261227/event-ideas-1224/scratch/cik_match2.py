import pandas as pd, re
D=pd.read_csv('idx_10k10q.csv')
def norm(s): return re.sub(r'\s+',' ',re.sub(r'[^A-Z0-9 ]',' ',str(s).upper().replace('&',' '))).strip()
D['n']=D.name.map(norm)
miss=pd.read_csv('missing_cik.txt',sep=' \\| ',engine='python',header=None,names=['t','name','s','e'],skiprows=1)
for _,r in miss.iterrows():
    if not isinstance(r['name'],str):
        print(r.t,'| ? |', r.s, r.e); continue
    b=norm(r['name'])
    b2=re.sub(r'^THE ','',b)
    c=D[D.n.str.startswith(b2[:16]) | D.n.str.startswith('THE '+b2[:16])]
    vc=c.groupby(['cik','name']).size().sort_values(ascending=False).head(4)
    print(r.t,'|',r['name'],'|',[(k[0],k[1],int(v)) for k,v in vc.items()])
