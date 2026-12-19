#!/usr/bin/env python3
"""Second pass for delisted symbols still lacking a CIK. Uses only cached EDGAR data from the first pass plus
SEC submissions JSON (names/formerNames). Rules:
 A) Alpaca name available: candidate whose EDGAR name or former name normalizes equal to the Alpaca name
    (state tags like '/DE/' and '(The)' removed), preferring the candidate with the most FTS hits.
 B) No name: candidate whose EDGAR name/former-name initials spell the ticker (e.g. HMSY... ), or failing that,
    require manual review (left unmapped).
Writes cache/nocik_mapping.json (merged) and prints decisions."""
import json, os, re, collections
CACHE="/workspace/catalyst-gap-dilution/cache"; EDG=f"{CACHE}/edgar"
def norm(n):
    n=(n or "").upper()
    n=re.sub(r"/[A-Z]{2}/"," ",n)
    n=re.sub(r"\b(COMMON STOCK|COMMON SHARES|ORDINARY SHARES?|CLASS [A-Z]\b|ADRS?|ADSS?|AMERICAN DEPOSITARY SHARES?|\(DE\)|\(THE\)|NEW)\b"," ",n)
    n=n.replace("&"," AND "); n=re.sub(r"[^A-Z0-9 ]"," ",n)
    n=re.sub(r"\b(INC|CORP|CORPORATION|CO|COMPANY|LTD|LIMITED|PLC|NV|SA|AG|HOLDINGS?|GROUP|LP|LLC|THE|DE|PA|MD|NY|CT|MI|IN|RI|CAN)\b"," ",n)
    return " ".join(n.split())
def names_of(c):
    p=f"{EDG}/sub/{c}.json"
    if not os.path.exists(p): return []
    j=json.load(open(p))
    return [j.get("name") or ""]+[f.get("name","") for f in j.get("formerNames") or []]
def initials(n):
    return "".join(w[0] for w in norm(n).split())
L=json.load(open(f"{CACHE}/edgar_repair_log.json")); log=L["log"]
mapping={k:int(v) for k,v in json.load(open(f"{CACHE}/nocik_mapping.json")).items()}
added={}; review=[]
for s,info in log.items():
    if s in mapping: continue
    nm=info["name"]; cands=info["candidates"]
    pick=None
    if nm:
        hits=[c for c in cands if norm(nm) in {norm(x) for x in names_of(c["cik"])}]
        if hits: pick=max(hits,key=lambda c:c["prior"])["cik"]; why="name"
    else:
        hits=[c for c in cands if any(initials(x)==s or norm(x).replace(" ","").startswith(s.lower().upper()) for x in names_of(c["cik"]))]
        if len(hits)>=1: pick=hits[0]["cik"]; why="initials"
    if pick: added[s]=(pick, why, names_of(pick)[0] if names_of(pick) else "")
    else: review.append(s)
for s,(c,w,n) in sorted(added.items()): print(f"ADD {s} -> {c} {n} ({w})")
print("added", len(added), "still unmapped", len(review))
print("REVIEW:", " | ".join(f"{s}:{log[s]['name'] or '-'}=>" + ",".join(f"{c['cik']}:{c['name']}" for c in log[s]['candidates'][:3]) for s in review))
json.dump(added, open(f"{CACHE}/nocik_added_pass2.json","w"))
