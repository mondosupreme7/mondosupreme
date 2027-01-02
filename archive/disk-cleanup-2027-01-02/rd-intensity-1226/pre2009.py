import pandas as pd, glob, numpy as np
rows=[]
for f in sorted(glob.glob('data/idx/*.idx')):
    with open(f,encoding='latin-1') as fh:
        for line in fh:
            ft=line[:12].strip()
            if ft in ('10-K','10-K405','10-K/A','10-K405/A','20-F','20-F/A','40-F','10-KT'):
                rest=line[12:]
                parts=line.split()
                # fixed width: form 0-12, name 12-74, cik 74-86, date 86-98, file 98-
                try:
                    cik=int(line[74:86]); date=line[86:98].strip(); path=line[98:].strip()
                except: continue
                rows.append((ft,cik,date,path))
K=pd.DataFrame(rows,columns=['form','cik','filed','path'])
K['filed']=pd.to_datetime(K.filed,errors='coerce')
K=K.dropna()
K.to_csv('data/pre2009_10k_index.csv',index=False)
print(len(K), K.filed.min(), K.filed.max(), K.form.value_counts().to_dict())
