import pandas as pd, pickle, collections, re
M=pd.read_csv('data/members_dev.csv')
t2c=pickle.load(open('data/ticker_cik_multi.pkl','rb'))
# name index
def norm(s):
    s=str(s).upper().replace('&',' AND ').replace('\u2013','-')
    s=re.sub(r'[^A-Z0-9 ]',' ',s)
    s=re.sub(r'\b(INC|CORP|CORPORATION|CO|COMPANY|COMPANIES|THE|LTD|PLC|GROUP|HOLDINGS|HOLDING|HLDGS|SA|NV|AG|LP|LLC|DEL|NEW)\b',' ',s)
    return re.sub(r'\s+',' ',s).strip()
idx=collections.defaultdict(set)
with open('data/cik-lookup-data.txt',encoding='latin-1') as fh:
    for line in fh:
        p=line.rstrip('\n').split(':')
        if len(p)<3: continue
        try: c=int(p[-2])
        except: continue
        idx[norm(':'.join(p[:-2]))].add(c)
cf=pd.read_csv('data/cf_names.csv')
for _,r in cf.iterrows(): idx[norm(r['name'])].add(int(r.cik))
R=pd.read_pickle('data/resolve1.pkl')
pick={(r.label):r for _,r in R.iterrows()}
keys=M[['label','base','company']].drop_duplicates()
rows=[]
for _,k in keys.iterrows():
    nc=set(idx.get(norm(k.company),set()))
    tc=set(t2c.get(k.base,set()))
    rows.append((k.label,k.company,sorted(nc),sorted(tc),sorted(nc|tc)))
C=pd.DataFrame(rows,columns=['label','company','nc','tc','all'])
C.to_pickle('data/cands.pkl')
print(len(C))
