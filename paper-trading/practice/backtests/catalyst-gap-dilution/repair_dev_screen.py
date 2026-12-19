#!/usr/bin/env python3
"""Dev post-publication screen recomputed with repaired EDGAR dilution flags (CIK mapping for delisted symbols,
XBRL share-unit corrections). Same rules, costs, bootstrap and controls as step2. Dev window only (2016-2020).
Also reports dev-only P1 (20-session time stop) and P2 (earnings 8-K Item 2.02) for the record."""
import json, math, pickle, os
import numpy as np, pandas as pd
src=open("/workspace/catalyst-gap-dilution/step2_dev_sip_quotes_and_screen.py").read()
exec(src.split("def step_quotes")[0].split("QUOTES_PATH")[0])  # imports/constants
funcs=src[src.index("def calc_r"):src.index("def main")]
exec(funcs)
C="/workspace/catalyst-gap-dilution/cache/"
ev=pd.read_csv(C+"dev_unfiltered_events.csv")
new=pd.read_csv(C+"dev_edgar_flags_repaired.csv")
q=pd.DataFrame([json.loads(l) for l in open(C+"dev_sip_quotes.jsonl") if l.strip()]).drop_duplicates(["symbol","date"],keep="last")
q=q.rename(columns={"status":"quote_status","t":"quote_t"})
df=ev.merge(new,on=["symbol","date"],how="left").merge(q[["symbol","date","quote_status","spread","quote_t"]],on=["symbol","date"],how="left")
spy=pd.read_pickle(C+"spy_dev_all.pkl")["c"].to_dict()
for label,c in (("005",0.0005),("010",0.0010)):
    for H in (8,20):
        rs=[];rets=[]
        for r in df.itertuples(index=False):
            rv,rtv=calc_r(r.close_split, r.low_split, getattr(r,f"exit{H}_px"), c); rs.append(rv); rets.append(rtv)
        df[f"r{H}_{label}"]=rs; df[f"ret{H}_{label}"]=rets
df["r_005"]=df["r8_005"]; df["r_010"]=df["r8_010"]
for H in (8,20):
    df[f"spy{H}"]=[(spy[b]/spy[a]-1) if (a in spy and b in spy) else np.nan for a,b in zip(df.date, df[f"exit{H}_date"])]
df["quarter"]=pd.to_datetime(df.date).dt.to_period("Q").astype(str)
m_nodil=(df.dil_flag==False)
m_spread=(df.quote_status=="ok")&(df.spread<=0.003)
m_p0=m_nodil&m_spread
n_p0=int(m_p0.sum())
mde=1.96*1.239*math.sqrt(1.13)/math.sqrt(max(1,n_p0))
def summarize(sub,name,H=8):
    rc=f"r{H}"
    sub=sub.copy(); sub["r_010"]=sub[f"{rc}_010"]; sub["r_005"]=sub[f"{rc}_005"]
    m010,lo010,hi010=day_cluster_boot(sub,"r_010"); m005,lo005,hi005=day_cluster_boot(sub,"r_005")
    qm=sub.groupby("quarter")["r_010"].agg(["count","mean"])
    ex010=float((sub[f"ret{H}_010"]-sub[f"spy{H}"]).mean()); ex005=float((sub[f"ret{H}_005"]-sub[f"spy{H}"]).mean())
    yrs={}
    for y,g in sub.groupby(pd.to_datetime(sub.date).dt.year): yrs[str(y)]=[int(len(g)), round(float(g.r_010.mean()),4)]
    return dict(name=name,n=int(len(sub)),days=int(sub.date.nunique()),symbols=int(sub.symbol.nunique()),
        mean_R_010=round(m010,4),ci95_010=[round(lo010,4),round(hi010,4)],mean_R_005=round(m005,4),ci95_005=[round(lo005,4),round(hi005,4)],
        win_rate_010=round(float((sub.r_010>0).mean()),4),excess_vs_spy_010=round(ex010,5),excess_vs_spy_005=round(ex005,5),
        pos_quarters_010=f"{int((qm['mean']>0).sum())}/{len(qm)}",dsr_n3_010=round(compute_dsr(sub.r_010.values,3),4),
        by_year_010=yrs,quarters={k:[int(v['count']),round(float(v['mean']),4)] for k,v in qm.iterrows()})
df["r_010"]=df["r8_010"]; df["r_005"]=df["r8_005"]
out={"mde_lock":dict(n_unfiltered=int(len(df)),n_after_dilution=int(m_nodil.sum()),n_nodil_missing_quote=int((m_nodil & df.quote_status.isna()).sum()),
      n_nodil_no_valid_quote=int((m_nodil & (df.quote_status!="ok")).sum()),n_P0=n_p0,MDE_P0_R=round(mde,4))}
out["unfiltered"]=summarize(df,"Unfiltered gap control")
out["P0"]=summarize(df[m_p0],"P0")
out["P1_dev_only"]=summarize(df[m_p0],"P1 (20-session time stop)",H=20)
out["P2_dev_only"]=summarize(df[m_p0 & (df.is_earnings_8k==True)],"P2 (earnings 8-K 2.02)")
out["spread_only_diag"]=summarize(df[m_spread],"diag: spread<=0.3% only")
out["nodil_only_diag"]=summarize(df[m_nodil],"diag: no dilution flag only")
d=df.copy(); d["r_010"]=d["r8_010"]; d["r_005"]=d["r8_005"]
for lab in ("010","005"):
    dd,lo,hi=diff_cluster_boot(d,m_p0,f"r_{lab}"); out[f"P0_minus_unfiltered_{lab}"]=dict(diff=round(dd,4),ci95=[round(lo,4),round(hi,4)])
p0=d[m_p0].copy()
out["any_eligible_day_control_010"]=any_eligible_day_control(p0,cost=0.0010,n_draws=1000)
out["any_eligible_day_control_005"]=any_eligible_day_control(p0,cost=0.0005,n_draws=1000)
stop = n_p0<75 or out["P0"]["mean_R_010"]<=0.05
out["post_publication_screen"]=dict(rule="STOP if P0 dev n < 75 OR P0 dev mean_R_010 <= +0.05R",stopped=bool(stop))
# coverage
out["edgar_coverage"]=dict(events=int(len(df)),has_cik=int(df.has_cik.sum()),dil_flag=int(df.dil_flag.sum()),dil_30d=int(df.dil_30d.sum()),dil_shares=int(df.dil_shares.sum()),shares_known=int(df.shares_known.sum()))
json.dump(out,open(C+"dev_screen_results_repaired.json","w"),indent=1,default=float)
df.to_csv(C+"dev_full_events_repaired.csv",index=False)
for k,v in out.items():
    if isinstance(v,dict) and "quarters" in v:
        qq=v.pop("quarters"); print(k, json.dumps(v,default=float)); print("   quarters", qq)
    else: print(k, json.dumps(v,default=float))
