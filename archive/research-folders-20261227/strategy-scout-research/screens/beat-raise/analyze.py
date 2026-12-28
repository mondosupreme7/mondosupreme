import json,datetime,sys
from zoneinfo import ZoneInfo
NY=ZoneInfo('America/New_York')
def load(t):
    d=json.load(open(f'px/{t}.json'))['chart']['result'][0]
    q=d['indicators']['quote'][0]
    rows=[]
    for i,ts in enumerate(d['timestamp']):
        dt=datetime.datetime.fromtimestamp(ts,NY).date()
        if q['close'][i] is None: continue
        rows.append(dict(d=dt,o=q['open'][i],h=q['high'][i],l=q['low'][i],c=q['close'][i],v=q['volume'][i]))
    return rows,d['meta']
