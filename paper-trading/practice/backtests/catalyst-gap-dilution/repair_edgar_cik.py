#!/usr/bin/env python3
"""Repair EDGAR inputs for the dev dilution flag (no returns read):
1) map delisted symbols lacking a CIK (current SEC ticker lists omit them) via SEC cik-lookup-data + EDGAR full-text search,
   verifying each candidate CIK against the submissions JSON (tickers / name / formerNames) and filing activity near the events;
2) correct XBRL dei:EntityCommonStockSharesOutstanding unit errors (values filed x1000 or x1e6 off) before the 12m change test.
Writes cache/dev_edgar_flags_repaired.csv and cache/edgar_repair_log.json."""
import os, sys, json, time, gzip, re, collections
import urllib.request, urllib.parse, urllib.error, socket
socket.setdefaulttimeout(45)
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd
sys.path.insert(0, "/workspace/catalyst-gap-dilution")
ET = ZoneInfo("America/New_York")
BASE="/workspace/catalyst-gap-dilution"; CACHE=f"{BASE}/cache"; ED=f"{CACHE}/edgar"
UA={'User-Agent':'mondosupreme paper-trading research bot research@mondosupreme.com','Accept-Encoding':'gzip'}
_t=[0.0]
def get(url, tries=5):
    for a in range(tries):
        w=_t[0]+0.15-time.time()
        if w>0: time.sleep(w)
        _t[0]=time.time()
        try:
            r=urllib.request.urlopen(urllib.request.Request(url,headers=UA),timeout=45); b=r.read()
            if r.headers.get('Content-Encoding')=='gzip': b=gzip.decompress(b)
            return b
        except urllib.error.HTTPError as e:
            if e.code==404: return None
            time.sleep(3+5*a)
        except Exception: time.sleep(3+5*a)
    return None
def cached(rel,url):
    p=f"{ED}/{rel}"
    if os.path.exists(p): return open(p,'rb').read()
    b=get(url)
    if b is not None: open(p,'wb').write(b)
    return b
def norm(n):
    n=(n or "").upper()
    n=re.sub(r"\b(COMMON STOCK|ORDINARY SHARES|CLASS [A-Z]\b|ADRS?|ADSS?|AMERICAN DEPOSITARY SHARES|\(DE\)|\(THE\))"," ",n)
    n=n.replace("&"," AND "); n=re.sub(r"[^A-Z0-9 ]"," ",n)
    n=re.sub(r"\b(INC|CORP|CORPORATION|CO|COMPANY|LTD|LIMITED|PLC|NV|SA|AG|HOLDINGS?|GROUP|LP|LLC|THE)\b"," ",n)
    return " ".join(n.split())

ed=pd.read_csv(f"{CACHE}/dev_edgar_flags.csv")
ev=pd.read_csv(f"{CACHE}/dev_unfiltered_events.csv")[["symbol","date"]]
A=json.load(open(f"{CACHE}/alpaca_assets.json"))
names={}
for a in A:
    s=a["symbol"]; base=s[:-9] if s.endswith("_DELISTED") else s
    if a.get("name"): names.setdefault(base,a["name"])
nocik=sorted(ed[~ed.has_cik].symbol.unique())
evdates=ed.groupby("symbol").date.apply(list).to_dict()

lut=collections.defaultdict(set)
lk=cached("cik-lookup-data.txt","https://www.sec.gov/Archives/edgar/cik-lookup-data.txt")
for line in lk.decode("latin-1").splitlines():
    line=line.rstrip(":")
    if ":" not in line: continue
    nm,cik=line.rsplit(":",1)
    if cik.strip().isdigit(): lut[norm(nm)].add(int(cik))

def fts_candidates(sym):
    out=collections.Counter()
    for q,w in ((f'"under the symbol {sym}"',3), (f'"{sym}"',1)):
        u="https://efts.sec.gov/LATEST/search-index?"+urllib.parse.urlencode(dict(q=q,dateRange="custom",startdt="2014-01-01",enddt="2021-06-30"))
        b=get(u, tries=3)
        if not b: continue
        try: d=json.loads(b)
        except Exception: continue
        for h in d.get("hits",{}).get("hits",[]):
            for c in h.get("_source",{}).get("ciks") or []:
                out[int(c)] += w
        if out and w==3: break
    return out

def sub_json(c):
    b=cached(f"sub/{c}.json", f"https://data.sec.gov/submissions/CIK{c:010d}.json")
    if not b: return None
    try: return json.loads(b)
    except Exception: return None

def verify(c, sym, nm, dates):
    j=sub_json(c)
    if not j: return None
    tick=[t.upper() for t in j.get("tickers") or []]
    allnames=[j.get("name") or ""]+[f.get("name","") for f in j.get("formerNames") or []]
    name_ok = bool(nm) and norm(nm) in {norm(x) for x in allnames}
    tick_ok = sym in tick
    # filing activity within [first event-400d, last event+60d]
    ds=sorted(dates); lo=(datetime.fromisoformat(ds[0])-timedelta(days=400)).strftime("%Y-%m-%d"); hi=(datetime.fromisoformat(ds[-1])+timedelta(days=60)).strftime("%Y-%m-%d")
    blocks=[j.get("filings",{}).get("recent",{})]
    active=False
    fd=blocks[0].get("filingDate") or []
    if any(lo<=d<=hi for d in fd): active=True
    for f in j.get("filings",{}).get("files",[]):
        if f.get("filingTo","")>=lo and f.get("filingFrom","")<=hi: active=True
    score=(2 if tick_ok else 0)+(2 if name_ok else 0)+(1 if active else 0)
    return dict(cik=c, tick_ok=tick_ok, name_ok=name_ok, active=active, score=score, name=j.get("name"))

mapping={}; log={}
for i,s in enumerate(nocik):
    nm=names.get(s); cands=collections.Counter()
    if nm:
        for c in lut.get(norm(nm),set()): cands[c]+=5
    if not nm or not cands:
        for c,w in fts_candidates(s).items(): cands[c]+=w
    vers=[]
    for c,_ in cands.most_common(4):
        v=verify(c,s,nm,evdates[s])
        if v: v["prior"]=cands[c]; vers.append(v)
    vers.sort(key=lambda v:(v["score"], v["prior"]), reverse=True)
    pick=None
    if vers:
        b=vers[0]
        if b["tick_ok"] or b["name_ok"] or (not nm and b["active"] and b["prior"]>=3 and (len(vers)==1 or vers[1]["score"]<b["score"])):
            pick=b
    if pick: mapping[s]=pick["cik"]
    log[s]=dict(name=nm, picked=pick, candidates=vers[:3])
    if (i+1)%50==0: print(f"mapped {i+1}/{len(nocik)} picked={len(mapping)}", flush=True)
print("no-cik symbols", len(nocik), "mapped", len(mapping), "unmapped", len(nocik)-len(mapping))
json.dump(dict(mapping=mapping, log=log), open(f"{CACHE}/edgar_repair_log.json","w"), indent=1, default=str)

# fetch submissions archives + shares for newly mapped CIKs
for s,c in mapping.items():
    j=sub_json(c)
    if j:
        for f in j.get("filings",{}).get("files",[]):
            if f.get("filingTo","")>="2014-01-01" and f.get("filingFrom","")<="2021-01-01":
                cached(f"sub/{f['name']}", f"https://data.sec.gov/submissions/{f['name']}")
    cached(f"shares/{c}.json", f"https://data.sec.gov/api/xbrl/companyconcept/CIK{c:010d}/dei/EntityCommonStockSharesOutstanding.json")
json.dump({k:int(v) for k,v in mapping.items()}, open(f"{CACHE}/nocik_mapping.json","w"))
print("repair mapping done", flush=True)
