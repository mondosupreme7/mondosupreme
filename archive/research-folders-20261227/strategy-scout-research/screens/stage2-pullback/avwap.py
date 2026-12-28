import pandas as pd, sys
p=pd.read_csv('final_prices.csv'); p['date']=pd.to_datetime(p.date.astype(str).str[:10])
def av(g,start):
    x=g[g.date>=pd.Timestamp(start)]
    tp=(x.High+x.Low+x.Close)/3
    return (tp*x.Volume).sum()/x.Volume.sum()
for arg in sys.argv[1:]:
    s,anchors=arg.split(':')
    g=p[p.sym==s].sort_values('date').reset_index(drop=True)
    print(s, ' | '.join(f'AVWAP from {a}: {av(g,a):.2f}' for a in anchors.split(',')))
    print(g.tail(30)[['date','Open','High','Low','Close','Volume']].assign(date=lambda d:d.date.dt.date).round(2).to_string(index=False))
