import pandas as pd, pickle, json, collections, re
M=pd.read_csv('data/members_dev.csv')
O=pd.read_pickle('data/cik_candidates.pkl')
t2c=pickle.load(open('data/ticker_cik_multi.pkl','rb'))
cf=pd.read_csv('data/cf_names.csv'); cfn=dict(zip(cf.cik,cf.name))
cfset=set(cf.cik)
# lookup names by cik
lk=collections.defaultdict(list)
with open('data/cik-lookup-data.txt',encoding='latin-1') as fh:
    for line in fh:
        p=line.rstrip('\n').split(':')
        if len(p)<3: continue
        try: c=int(p[-2])
        except: continue
        lk[c].append(':'.join(p[:-2]))
def norm(s):
    s=str(s).upper().replace('&',' AND ')
    s=re.sub(r'[^A-Z0-9 ]',' ',s)
    return set(w for w in s.split() if w not in {'INC','CORP','CORPORATION','CO','COMPANY','THE','LTD','PLC','GROUP','HOLDINGS','NEW','DEL'})
labs=M[['label','base','company']].drop_duplicates('label')
rows=[]
for _,r in labs.iterrows():
    nc=set(O[O.label==r.label].ciks.iloc[0])
    tc=set(t2c.get(r.base,set()))
    inter=nc&tc
    if len(inter)==1: pick=next(iter(inter)); how='name&ticker'
    elif len(nc)==1: pick=next(iter(nc)); how='name1'
    elif len(tc)==1 and not nc: pick=next(iter(tc)); how='ticker1'
    elif len(tc)==1 and len(nc)>1: pick=next(iter(tc)); how='ticker1_multi_name'
    else:
        pick=None; how='unresolved'
    rows.append(dict(label=r.label,base=r.base,company=r.company,pick=pick,how=how,nc=sorted(nc),tc=sorted(tc)))
R=pd.DataFrame(rows)
print(R.how.value_counts())
R.to_pickle('data/resolve1.pkl')
for how in ['unresolved','ticker1','ticker1_multi_name']:
    print('==',how)
    for _,r in R[R.how==how].iterrows():
        print(r.label,'|',r.company,'| nc:',[(c,[n for n in lk[c][:2]], cfn.get(c)) for c in r.nc][:6],'| tc:',[(c,cfn.get(c),lk[c][:1]) for c in r.tc][:4])
