# count-only: NT 10-K / NT 10-Q filings 2002-2015 from EDGAR quarterly form indexes
import pandas as pd, glob, re
rows=[]
for f in sorted(glob.glob('data/idx/form_*.idx')):
    for line in open(f,encoding='latin-1'):
        fm=line[:12].strip()
        if fm in ('NT 10-K','NT 10-Q'):
            m=re.match(r'(.+?)\s{2,}(\d+)\s+(\d{4}-\d{2}-\d{2})\s+(\S+)',line[12:])
            if m: rows.append((fm,m.group(1).strip(),int(m.group(2)),m.group(3),m.group(4)))
D=pd.DataFrame(rows,columns=['form','name','cik','date','file'])
D['acc']=D.file.str.extract(r'(\d{10}-\d{2}-\d{6})')
D.to_csv('scratch/nt_all.csv',index=False)
D['yr']=D.date.str[:4]
print(len(D)); print(D.groupby(['yr','form']).size().unstack())
print('unique cik',D.cik.nunique())
