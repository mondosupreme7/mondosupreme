import pandas as pd, re
L=[]
for line in open('../../wce-hh-1224/data/cik-lookup-data.txt',encoding='latin-1'):
    m=re.match(r'^(.*):(\d{10}):\s*$',line.rstrip('\n'))
    if m: L.append((m.group(1),int(m.group(2))))
D=pd.DataFrame(L,columns=['name','cik'])
print(len(D))
def norm(s): return re.sub(r'[^A-Z0-9 ]','',str(s).upper().replace('&',' ')).strip()
D['n']=D.name.map(norm)
miss=pd.read_csv('missing_cik.txt',sep=' \\| ',engine='python',header=None,names=['t','name','s','e'],skiprows=1)
out=[]
for _,r in miss.iterrows():
    if not isinstance(r['name'],str):
        out.append((r.t,'',[]));  continue
    key=norm(r['name']).split()[0]
    base=norm(r['name'])
    c=D[D.n.str.startswith(base[:14])] if len(base)>=6 else D[D.n==base]
    out.append((r.t,r['name'],list(zip(c.name,c.cik))[:6]))
for t,n,c in out: print(t,'|',n,'|',c)
