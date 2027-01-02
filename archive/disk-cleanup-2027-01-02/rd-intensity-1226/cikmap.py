import pandas as pd, re, json, collections
M=pd.read_csv('data/members_dev.csv')
manual={'AABA':'Altaba','ABKFQ-201304':'Ambac Financial Group','BF-B':'Brown-Forman','CAR':'Avis Budget Group','CCTYQ-201009':'Circuit City Stores','CITGQ-200912':'CIT Group','CPNLQ-200802':'Calpine','DALRQ-200704':'Delta Air Lines','DCNAQ-200801':'Dana Corp','DPHIQ-200910':'Delphi','EKDKQ-201309':'Eastman Kodak','FMCC':'Federal Home Loan Mortgage','FNMA':'Federal National Mortgage','HSH-201408':'Hillshire Brands','KATE-201707':'Kate Spade','LEHMQ-201203':'Lehman Brothers Holdings','MTLQQ-201103':'General Motors','RSHCQ-201510':'RadioShack','VIAV':'Viavi Solutions','VSTNQ-201010':'Visteon','WAMUQ-201203':'Washington Mutual','BTUUQ-201704':'Peabody Energy','IAC':'IAC','SUNEQ-201712':'SunEdison','WYND':'Wyndham Worldwide','ATGE':'DeVry','BRK-B':'Berkshire Hathaway','ANRZQ-201607':'Alpha Natural Resources','BFH':'Alliance Data Systems'}
for k,v in manual.items():
    M.loc[(M.label==k)&M.company.isna(),'company']=v
M.to_csv('data/members_dev.csv',index=False)
print('still missing', M.company.isna().sum())

def norm(s):
    s=str(s).upper().replace('&',' AND ').replace('–','-')
    s=re.sub(r'[^A-Z0-9 ]',' ',s)
    s=re.sub(r'\b(INC|CORP|CORPORATION|CO|COMPANY|COMPANIES|THE|LTD|PLC|GROUP|HOLDINGS|HOLDING|HLDGS|SA|NV|AG|LP|LLC|DEL|NEW|CL|CLASS|A|B|/.*)\b',' ',s)
    return re.sub(r'\s+',' ',s).strip()

idx=collections.defaultdict(set)
with open('data/cik-lookup-data.txt',encoding='latin-1') as fh:
    for line in fh:
        line=line.rstrip('\n')
        parts=line.split(':')
        if len(parts)<2: continue
        name=':'.join(parts[:-2]) if parts[-1]=='' else ':'.join(parts[:-1])
        cik=parts[-2] if parts[-1]=='' else parts[-1]
        try: cik=int(cik)
        except: continue
        idx[norm(name)].add(cik)
cf=pd.read_csv('data/cf_names.csv')
cfset=set(cf.cik)
for _,r in cf.iterrows(): idx[norm(r['name'])].add(int(r.cik))

lab=M[['label','company']].drop_duplicates()
out=[]
for _,r in lab.iterrows():
    c=idx.get(norm(r.company),set())
    out.append((r.label,r.company,sorted(c),len(c)))
O=pd.DataFrame(out,columns=['label','company','ciks','n'])
print(O.n.value_counts().sort_index())
print(O[O.n==0][['label','company']].to_string())
print(O[O.n>1][['label','company','ciks']].to_string())
O.to_pickle('data/cik_candidates.pkl')
