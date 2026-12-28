import pickle,collections,json,glob,os,re
rows=pickle.load(open('idx_rows.pkl','rb'))
# subject CIKs: CIKs that file 10-K/10-Q/20-F etc. Use submissions cache + form index 10-K filers
import glob as g
issuers=set()
for f in sorted(g.glob('/workspace/strategy-scout-research/sources/area3c2_formidx/form_*.idx')):
    for line in open(f,errors='ignore'):
        ft=line[:16].strip()
        if ft in ('10-K','10-Q','20-F','40-F','10-K/A','10-KSB'):
            m=re.search(r'\s(\d+)\s+\d{4}-\d{2}-\d{2}\s+edgar',line)
            if m: issuers.add(int(m.group(1)))
print('issuers',len(issuers))
byacc=collections.defaultdict(list)
for ft,name,cik,dt,acc in rows:
    if ft in ('SC 13D','SCHEDULE 13D'):
        byacc[acc].append((cik,name,dt,ft))
subj=[];nosubj=0;multi=0
for acc,lst in byacc.items():
    s=[x for x in lst if x[0] in issuers]
    if not s: nosubj+=1; continue
    if len(s)>1: multi+=1
    for x in s: subj.append((acc,x[0],x[1],x[2]))
print('13D accessions',len(byacc),'subject rows',len(subj),'no subject',nosubj,'multi',multi)
c=collections.Counter(x[3][:4] for x in subj); print(sorted(c.items()))
pickle.dump(subj,open('d13_subjects.pkl','wb'))
