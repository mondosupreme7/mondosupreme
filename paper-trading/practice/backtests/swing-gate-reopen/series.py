import pandas as pd, numpy as np
from datetime import datetime
from zoneinfo import ZoneInfo
ET=ZoneInfo('America/New_York')
_ts={}
def ts_of(day):
    if day not in _ts:
        y,m,d=map(int,day.split('-')); _ts[day]=int(datetime(y,m,d,9,30,tzinfo=ET).timestamp())
    return _ts[day]
class Sym:
    __slots__=('dates','o','h','l','c','v','cand','vr','pos')
    def __init__(s,g):
        s.dates=g.date.to_numpy(); s.o=g.o.to_numpy(float); s.h=g.h.to_numpy(float); s.l=g.l.to_numpy(float)
        s.c=g.c.to_numpy(float); s.v=g.v.to_numpy(float); s.cand=g.cand.to_numpy(bool); s.vr=g.vr.to_numpy(bool)
        s.pos={d:i for i,d in enumerate(s.dates)}
    def bars(s,i,lookback=504):
        a=max(0,i+1-lookback)
        return [dict(time=ts_of(s.dates[j]),open=s.o[j],high=s.h[j],low=s.l[j],close=s.c[j],volume=s.v[j]) for j in range(a,i+1)]
def load_series(path='/workspace/swing-gate-reopen/data/panel_flags.pkl'):
    df=pd.read_pickle(path)
    return {s:Sym(g) for s,g in df.groupby('sym',sort=False)}
