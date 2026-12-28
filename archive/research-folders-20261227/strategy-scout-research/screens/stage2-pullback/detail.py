import pandas as pd, numpy as np, sys
p=pd.read_csv('final_prices.csv'); p['date']=pd.to_datetime(p.date.astype(str).str[:10])
spy=p[p.sym=='SPY'].sort_values('date').reset_index(drop=True)
def ret(c,n): return c.iloc[-1]/c.iloc[-1-n]-1
syms=sys.argv[1:]
for s in syms:
    g=p[p.sym==s].sort_values('date').reset_index(drop=True)
    c=g.Close
    s20=c.rolling(20).mean(); s50=c.rolling(50).mean(); s200=c.rolling(200).mean()
    i=len(g)-1
    w=g.iloc[i-10:i+1]; hi_idx=w.High.idxmax()
    print(f'\n===== {s} last {g.date[i].date()} close {c[i]:.2f}')
    print(f'SMA20 {s20[i]:.2f} (5d ago {s20[i-5]:.2f}) | SMA50 {s50[i]:.2f} (5d ago {s50[i-5]:.2f}, 10d ago {s50[i-10]:.2f}, 20d ago {s50[i-20]:.2f}) | SMA200 {s200[i]:.2f} (10d ago {s200[i-10]:.2f}, 20d ago {s200[i-20]:.2f})')
    print(f'SMA50 slope 10d {(s50[i]/s50[i-10]-1)*100:+.2f}% | SMA200 slope 20d {(s200[i]/s200[i-20]-1)*100:+.2f}% | 50>200: {s50[i]>s200[i]}')
    for n,lab in [(21,'1M'),(63,'3M')]:
        r=ret(c,n); rs=ret(spy.Close,n)
        print(f'{lab}: {s} {r*100:+.1f}% SPY {rs*100:+.1f}% RS {(r-rs)*100:+.1f}pp')
    hi=g.High[hi_idx]
    print(f'Recent high {hi:.2f} on {g.date[hi_idx].date()} | off close {(c[i]/hi-1)*100:.2f}% | 52w high {g.High.iloc[-252:].max():.2f}')
    av20=g.Volume.iloc[i-20:i].mean(); av50=g.Volume.iloc[i-50:i].mean()
    av20f=g.Volume.iloc[i-21:i-1].mean(); av50f=g.Volume.iloc[i-51:i-1].mean()
    print(f'AvgVol20 (20 sess before today) {av20/1e6:.2f}M | AvgVol50 {av50/1e6:.2f}M | AvgVol20 ending Dec23 {av20f/1e6:.2f}M | AvgVol50 ending Dec23 {av50f/1e6:.2f}M')
    pb=g.iloc[hi_idx+1:i+1]
    for _,r in pb.iterrows():
        print(f'   pb {r.date.date()} C {r.Close:.2f} L {r.Low:.2f} V {r.Volume/1e6:.2f}M  vs20 {r.Volume/av20f:.2f}x vs50 {r.Volume/av50f:.2f}x')
    pbf=pb[pb.date<pd.Timestamp('2026-12-24')]
    if len(pbf): print(f'   pullback avg vol (full sessions) {pbf.Volume.mean()/1e6:.2f}M = {pbf.Volume.mean()/av20f:.2f}x 20d, {pbf.Volume.mean()/av50f:.2f}x 50d')
    up=g.iloc[max(0,hi_idx-4):hi_idx+1]
    print(f'   avg vol 5 sessions into the high {up.Volume.mean()/1e6:.2f}M')
    # swing lows last 60 sessions
    t=g.iloc[-70:].copy()
    lows=[]
    for k in range(3,len(t)-3):
        if t.Low.iloc[k]==t.Low.iloc[k-3:k+4].min(): lows.append((t.date.iloc[k].date(),round(t.Low.iloc[k],2)))
    print('   swing lows (3-bar):',lows)
    highs=[]
    for k in range(3,len(t)-3):
        if t.High.iloc[k]==t.High.iloc[k-3:k+4].max(): highs.append((t.date.iloc[k].date(),round(t.High.iloc[k],2)))
    print('   swing highs (3-bar):',highs)
    # gaps last 90 sessions
    gaps=[]
    gg=g.iloc[-90:]
    for k in range(1,len(gg)):
        if gg.Low.iloc[k]>gg.High.iloc[k-1]: gaps.append((str(gg.date.iloc[k].date()),'up',round(gg.High.iloc[k-1],2),round(gg.Low.iloc[k],2)))
        if gg.High.iloc[k]<gg.Low.iloc[k-1]: gaps.append((str(gg.date.iloc[k].date()),'down',round(gg.High.iloc[k],2),round(gg.Low.iloc[k-1],2)))
    print('   gaps:',gaps)
