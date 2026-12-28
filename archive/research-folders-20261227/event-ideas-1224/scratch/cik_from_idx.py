import pandas as pd, glob, re, collections
rows=[]
for f in sorted(glob.glob('../data/idx/form_*.idx')):
    for line in open(f,encoding='latin-1'):
        fm=line[:12].strip()
        if fm in ('10-K','10-Q','10-K405'):
            rest=line[12:]
            m=re.match(r'(.+?)\s{2,}(\d+)\s+(\d{4}-\d{2}-\d{2})\s+(\S+)',rest)
            if m: rows.append((fm,m.group(1).strip(),int(m.group(2)),m.group(3)))
D=pd.DataFrame(rows,columns=['form','name','cik','date'])
print(len(D), D.cik.nunique())
D.to_csv('idx_10k10q.csv',index=False)
