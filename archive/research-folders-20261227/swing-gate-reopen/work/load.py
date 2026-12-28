import json, glob, pickle, os
import pandas as pd
OUT='/workspace/swing-gate-reopen/data/daily_split.pkl'
def load():
    if os.path.exists(OUT): return pd.read_pickle(OUT)
    rows=[]
    for p in sorted(glob.glob('/workspace/swing-gate-reopen/data/sip_split_[0-9]*.json')):
        d=json.load(open(p))
        for s,v in d.items():
            s2=s.replace('.','-')
            for b in v:
                rows.append((s2,b['t'][:10],b['o'],b['h'],b['l'],b['c'],b['v']))
    df=pd.DataFrame(rows,columns=['sym','date','o','h','l','c','v'])
    df.to_pickle(OUT); return df
