
import pickle, json, pandas as pd, numpy as np, glob, os

# 1. Inspect earn_8k_202.pkl
e8k = pickle.load(open('/workspace/strategy-scout-research/screens/refocus/earn_8k_202.pkl', 'rb'))
print("earn_8k_202 type:", type(e8k), "len:", len(e8k))
if isinstance(e8k, pd.DataFrame):
    print("cols:", e8k.columns.tolist())
    print(e8k.head(3))
elif isinstance(e8k, list):
    print("sample:", e8k[:3])

# 2. Inspect 10-12B in idx_rows.pkl
idx = pickle.load(open('/workspace/strategy-scout-research/screens/area3c2/idx_rows.pkl', 'rb'))
f10 = [r for r in idx if r[0] == '10-12B']
print("10-12B count in form_idx (2016-2026):", len(f10))
print("sample 10-12B:", f10[:5])

# 3. Inspect EDGAR submissions caches
sub_dirs = ['/workspace/catalyst-gap-dilution/cache/edgar/sub', '/workspace/catalyst-study/work/edgar/sub']
all_subs = {}
for base in sub_dirs:
    if not os.path.exists(base): continue
    files = glob.glob(base + '/*.json')
    print(base, "files:", len(files))
    for f in files:
        b = os.path.basename(f)
        if '-' in b: continue
        try:
            d = json.load(open(f))
            if 'cik' in d: all_subs[int(d['cik'])] = d
        except: pass
print("unique CIKs in edgar sub caches:", len(all_subs))
with_8k202 = 0
total_8k202 = 0
for c, d in all_subs.items():
    rec = d.get('filings', {}).get('recent', {})
    forms = rec.get('form', [])
    items = rec.get('items', [])
    for fm, it in zip(forms, items):
        if fm == '8-K' and ('2.02' in (it or [])):
            total_8k202 += 1
print("total recent 8-K 2.02 in cached subs:", total_8k202)

# 4. Inspect corp_actions spin_offs & forward_splits
ca = json.load(open('/workspace/smallcap-universe/corp_actions.json'))
sp = pd.DataFrame(ca['spin_offs'])
fs = pd.DataFrame(ca['forward_splits'])
print("corp_actions spin_offs:", len(sp), "years:", pd.to_datetime(sp['ex_date']).dt.year.value_counts().sort_index().to_dict())
print("corp_actions forward_splits:", len(fs), "years:", pd.to_datetime(fs['ex_date']).dt.year.value_counts().sort_index().to_dict())
