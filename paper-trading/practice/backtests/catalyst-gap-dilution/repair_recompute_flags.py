#!/usr/bin/env python3
"""Recompute dev EDGAR dilution flags with repaired CIK mapping and XBRL share-unit correction.
Same rules as step1 (forms S-1/S-3/424B*/F-3 incl /A/ASR accepted in [entry-30d, entry 16:00 ET);
shares: latest accepted before entry vs latest accepted >= 12 months earlier, split-adjusted, > +10%).
Unit correction: a share count that differs from the median of its +-2 neighbours by a factor within
[300, 3000] or [3e5, 3e6] (or the inverse) is rescaled by 1e3 / 1e6 toward that median.
Writes cache/dev_edgar_flags_repaired.csv. Reads no prices' returns."""
import json, os, re, pickle
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd
ET=ZoneInfo("America/New_York"); UTC=ZoneInfo("UTC")
CACHE="/workspace/catalyst-gap-dilution/cache"; EDG=f"{CACHE}/edgar"; SPLIT_DIR=f"{CACHE}/dev_bars_split"
DIL_FORM_RE=re.compile(r"^(S-1|S-3|F-3|424B[0-9A-Z]*)(/A|ASR)?$", re.I)
def parse_acc_dt(s):
    try:
        dt=datetime.fromisoformat(s.replace("Z","+00:00"))
        if dt.tzinfo is None: dt=dt.replace(tzinfo=UTC)
        return dt.astimezone(ET)
    except Exception: return None

ed=pd.read_csv(f"{CACHE}/dev_edgar_flags.csv")
ev=pd.read_csv(f"{CACHE}/dev_unfiltered_events.csv")
mapping={k:int(v) for k,v in json.load(open(f"{CACHE}/nocik_mapping_final.json")).items()}
sym_cik={}
for s,c,h in ed[["symbol","cik","has_cik"]].drop_duplicates("symbol").itertuples(index=False):
    if h and pd.notna(c) and str(c)!="": sym_cik[s]=int(float(c))
    elif s in mapping: sym_cik[s]=mapping[s]
ciks=set(sym_cik.values())

raw_close=pickle.load(open(f"{CACHE}/dev_raw_close_map.pkl","rb"))
split_close={}
need=set(sym_cik)
for bf in sorted(f for f in os.listdir(SPLIT_DIR) if f.endswith(".pkl")):
    d=pickle.load(open(f"{SPLIT_DIR}/{bf}","rb"))
    for s,bl in d.items():
        if s in need: split_close[s]={b["t"][:10]:float(b["c"]) for b in bl}
def get_sf(sym,t):
    rm=raw_close.get(sym); sm=split_close.get(sym)
    if not rm or not sm: return None
    common=sorted(k for k in sm if k in rm and sm[k]>0 and rm[k]>0)
    if not common: return None
    best=common[0]
    for k in common:
        if k<=t: best=k
        else: break
    if best>t: return None
    return rm[best]/sm[best]

def fix_units(vals):
    """Rescale unit errors (x1e3/x1e6) and drop implausible counts (<1% or >100x the series median, e.g. 1000 or 13001)."""
    if not vals: return vals, 0
    v=[x[2] for x in vals]; n=len(v); out=[]; nfix=0
    gmed=float(np.median(v))
    for i in range(n):
        lo=max(0,i-4); hi=min(n,i+5)
        nb=[v[j] for j in range(lo,hi) if j!=i]
        ref=float(np.median(nb)) if len(nb)>=3 else gmed
        if len(nb)>=3:
            r0=v[i]/ref if ref>0 else 1
            if not any(0.3*f<=r0<=3*f or 0.3/f<=r0<=3/f for f in (1e3,1e6)) and (r0>30 or r0<1/30):
                ref=gmed
        x=v[i]; r=x/ref if ref>0 else 1.0
        for f in (1e3,1e6):
            if 0.3*f<=r<=3*f: x=x/f; nfix+=1; break
            if 0.3/f<=r<=3/f: x=x*f; nfix+=1; break
        r=x/gmed if gmed>0 else 1.0
        if n>=4 and (r<0.01 or r>100):
            nfix+=1; continue  # implausible cover-page count: drop observation
        out.append(vals[i][:2]+(x,))
    return out, nfix

dil={}; shares={}; k202={}; total_fix=0; n_with_shares=0
for c in ciks:
    p=f"{EDG}/sub/{c}.json"
    if not os.path.exists(p): continue
    j=json.load(open(p))
    blocks=[j.get("filings",{}).get("recent",{})]
    for f in j.get("filings",{}).get("files",[]):
        fp=f"{EDG}/sub/{f['name']}"
        if os.path.exists(fp):
            try: blocks.append(json.load(open(fp)))
            except Exception: pass
    d=[]; amap={}; k=[]
    for b in blocks:
        accs=b.get("accessionNumber") or []; forms=b.get("form") or []; adts=b.get("acceptanceDateTime") or []; items=b.get("items") or []
        for i in range(len(accs)):
            adt=parse_acc_dt(adts[i]) if i<len(adts) else None
            if adt is None: continue
            amap[accs[i]]=adt
            fm=((forms[i] if i<len(forms) else "") or "").strip()
            if DIL_FORM_RE.match(fm): d.append((adt,fm))
            if fm in ("8-K","8-K/A") and i<len(items):
                it=items[i]
                if (isinstance(it,list) and "2.02" in it) or (isinstance(it,str) and "2.02" in it): k.append(adt)
    dil[c]=d; k202[c]=k
    sh=[]
    sp=f"{EDG}/shares/{c}.json"
    if os.path.exists(sp):
        try:
            sj=json.load(open(sp))
            for uv in (sj.get("units") or {}).values():
                for x in uv:
                    val=x.get("val")
                    if val is None or val<=0: continue
                    adt=amap.get(x.get("accn"))
                    if adt is None and x.get("filed"):
                        adt=datetime.fromisoformat(x["filed"]+"T16:00:00").replace(tzinfo=ET)
                    if adt is not None: sh.append((adt, x.get("end") or x.get("filed") or "", float(val)))
        except Exception: pass
    sh=sorted(set(sh), key=lambda x:(x[0],x[1]))
    sh,nf=fix_units(sh); total_fix+=nf
    if sh: n_with_shares+=1
    shares[c]=sh

prev=ev.set_index(["symbol","date"]).prev_date.to_dict()
rows=[]
for s,dt in ed[["symbol","date"]].itertuples(index=False):
    c=sym_cik.get(s)
    cutoff=datetime.fromisoformat(dt+"T16:00:00").replace(tzinfo=ET)
    lo30=cutoff-timedelta(days=30); lo12=cutoff-timedelta(days=365)
    lo8=datetime.fromisoformat(prev[(s,dt)]+"T16:00:00").replace(tzinfo=ET)
    d30=False; forms=""; dsh=False; chg=np.nan; e8=False; shares_known=False
    if c is not None:
        mf=[fm for adt,fm in dil.get(c,[]) if lo30<=adt<cutoff]
        if mf: d30=True; forms=";".join(sorted(set(mf)))
        sh=shares.get(c,[])
        be=[x for x in sh if x[0]<cutoff]; b12=[x for x in sh if x[0]<=lo12]
        if be and b12:
            _,en,vn=be[-1]; _,eo,vo=b12[-1]
            if vo>0:
                sn=get_sf(s,en); so=get_sf(s,eo)
                va=vo*(so/sn) if (sn and so and sn>0) else vo
                chg=vn/va-1.0; shares_known=True
                if chg>0.10: dsh=True
        e8=any(lo8<=a<cutoff for a in k202.get(c,[]))
    rows.append(dict(symbol=s,date=dt,has_cik=c is not None,cik=c or "",dil_30d=d30,dil_30d_forms=forms,dil_shares=dsh,
                     shares_chg_12m=chg,shares_known=shares_known,dil_flag=bool(d30 or dsh),is_earnings_8k=e8))
new=pd.DataFrame(rows)
new.to_csv(f"{CACHE}/dev_edgar_flags_repaired.csv",index=False)
# sanity: unchanged subset should match original flags where CIK unchanged and no unit fix
m=ed.merge(new,on=["symbol","date"],suffixes=("_o","_n"))
same=m[(m.has_cik_o)&(m.cik_o.astype(float)==pd.to_numeric(m.cik_n,errors="coerce"))]
print("events",len(new),"has_cik orig",int(ed.has_cik.sum()),"repaired",int(new.has_cik.sum()))
print("dil_flag orig",int(ed.dil_flag.sum()),"repaired",int(new.dil_flag.sum()),"| dil_30d",int(new.dil_30d.sum()),"dil_shares",int(new.dil_shares.sum()))
print("same-CIK events",len(same),"flag changed",int((same.dil_flag_o!=same.dil_flag_n).sum()),"dil_30d changed",int((same.dil_30d_o!=same.dil_30d_n).sum()))
print("unit fixes",total_fix,"ciks with shares",n_with_shares,"| shares_known",int(new.shares_known.sum()))
x=new.shares_chg_12m.dropna()
print("chg quantiles", x.quantile([.01,.25,.5,.75,.99]).round(3).to_dict(), "chg>100%:", int((x>1).sum()), "chg>1000%:", int((x>10).sum()))
print("mapped-symbol events", int(new.symbol.isin(mapping).sum()), "still no cik events", int((~new.has_cik).sum()), "symbols", new[~new.has_cik].symbol.nunique())
