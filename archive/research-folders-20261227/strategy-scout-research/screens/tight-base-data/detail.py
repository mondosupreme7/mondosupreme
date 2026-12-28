
import pandas as pd, numpy as np, sys
p=pd.read_csv('../data/prices_1y.csv',parse_dates=['date']); p['date']=pd.to_datetime(p['date'].astype(str).str[:10])
spy=p[p.sym=='SPY'].set_index('date').sort_index().Close
def rr(s,n): return s.iloc[-1]/s.iloc[-1-n]-1
spy1=rr(spy,21); spy3=rr(spy,63)
print('SPY', spy.index[-1].date(), spy.iloc[-1], '1m from', spy.index[-22].date(), round(spy.iloc[-22],2), '%.2f'%(spy1*100), '3m from', spy.index[-64].date(), round(spy.iloc[-64],2), '%.2f'%(spy3*100))
for arg in sys.argv[1:]:
    s,sd=arg.split(':')
    g=p[p.sym==s].set_index('date').sort_index()
    c=g.Close
    w=g[g.index>=pd.Timestamp(sd)]
    H=w.High.max(); L=w.Low.min(); last=c.iloc[-1]
    N=len(w)
    # volume
    basev=w.Volume.iloc[:-1].mean()
    pre=g[g.index<pd.Timestamp(sd)].Volume.iloc[-20:].mean()
    half=N//2
    v1=w.Volume.iloc[:half].mean(); v2=w.Volume.iloc[half:-1].mean()
    # up vs down day volume in base
    ch=w.Close.diff()
    upv=w.Volume[ch>0].iloc[:-0 or None]; 
    upv=w.Volume[(ch>0)].mean(); dnv=w.Volume[(ch<0)].mean()
    sma20=c.iloc[-20:].mean(); sma50=c.iloc[-50:].mean(); sma200=c.iloc[-200:].mean()
    sma50_10=c.iloc[-60:-10].mean(); sma20_5=c.iloc[-25:-5].mean()
    hi52=g.High.iloc[-252:].max(); hi52d=g.High.iloc[-252:].idxmax().date()
    print(f"{s}: last {last:.2f} (12/23 close {c.iloc[-2]:.2f}) | 3m start {c.index[-64].date()} {c.iloc[-64]:.2f} -> {last:.2f} = {(last/c.iloc[-64]-1)*100:.1f}% | base {sd}..{w.index[-1].date()} ({N} sessions, {N/5:.1f} wks) H {H:.2f} on {w.High.idxmax().date()} L {L:.2f} on {w.Low.idxmin().date()} width(H-L)/L {(H-L)/L*100:.1f}% (H-L)/H {(H-L)/H*100:.1f}% | below H {(H-last)/H*100:.1f}%")
    print(f"   SMA20 {sma20:.2f} ({(last/sma20-1)*100:+.1f}%) SMA50 {sma50:.2f} ({(last/sma50-1)*100:+.1f}%, 50d-ago SMA50 {sma50_10:.2f}) SMA200 {sma200:.2f} ({(last/sma200-1)*100:+.1f}%) | 1m {(rr(c,21))*100:+.1f}% RS1m {(rr(c,21)-spy1)*100:+.1f}pp | RS3m {((last/c.iloc[-64]-1)-spy3)*100:+.1f}pp | 52wH {hi52:.2f} on {hi52d} ({(last/hi52-1)*100:+.1f}%)")
    print(f"   vol: base avg (full sessions) {basev/1e6:.2f}M vs prior 20 sessions {pre/1e6:.2f}M = {basev/pre:.2f}x | 2nd half/1st half {v2/v1:.2f} | up-day avg {upv/1e6:.2f}M down-day avg {dnv/1e6:.2f}M | ADV50 {g.Volume.iloc[-51:-1].mean()/1e6:.2f}M | 12/23 vol {g.Volume.iloc[-2]/1e6:.2f}M")
    # close range
    print(f"   closes in base: max {w.Close.max():.2f} min {w.Close.min():.2f}; base low close {w.Close.min():.2f}")
