
import os, re, glob, json, time, pickle, requests
import numpy as np
import pandas as pd

OUT = '/workspace/strategy-scout-research/screens/event1227'
os.makedirs(OUT, exist_ok=True)

# 1. Parse all 10-12B and EFFECT rows from form_*.idx (2016Q1-2026Q4)
f10_rows = []
eff_by_cik = {}
for f in sorted(glob.glob('/workspace/strategy-scout-research/sources/area3c2_formidx/form_*.idx')):
    with open(f, errors='ignore') as fh:
        for line in fh:
            ft = line[:16].strip()
            if ft not in ('10-12B', 'EFFECT'): continue
            m = re.match(r'(.{16})(.*?)\s+(\d+)\s+(\d{4}-\d{2}-\d{2})\s+(edgar/data/\d+/(\S+?)\.txt)', line)
            if not m: continue
            form, name, cik, fdate, path, acc = m.group(1).strip(), m.group(2).strip(), int(m.group(3)), m.group(4), m.group(5), m.group(6)
            if form == '10-12B':
                f10_rows.append((cik, name, fdate, acc))
            elif form == 'EFFECT':
                eff_by_cik.setdefault(cik, []).append(fdate)

f10 = pd.DataFrame(f10_rows, columns=['cik', 'name', 'f10_date', 'acc']).sort_values('f10_date').drop_duplicates('cik', keep='first').reset_index(drop=True)
print(f"Unique 10-12B CIKs (2016-2026): {len(f10)}")

# Match nearest EFFECT date >= f10_date within 365 days
eff_dates = []
for cik, fdt in zip(f10['cik'], f10['f10_date']):
    cands = [d for d in sorted(eff_by_cik.get(cik, [])) if fdt <= d <= str(int(fdt[:4])+1)+fdt[4:]]
    eff_dates.append(cands[0] if cands else None)
f10['eff_date'] = eff_dates
print(f"10-12B with EFFECT date: {f10['eff_date'].notna().sum()}")

# 2. Map CIK -> ticker using cik_tick.pkl + episodes_classified + EDGAR submissions API for missing
ct_cache = pickle.load(open('/workspace/strategy-scout-research/screens/area3c2/cik_tick.pkl', 'rb'))
subs_tick = ct_cache.get('subs_tick', {})
cur_tick = ct_cache.get('cur', {})

ec = pd.read_parquet('/workspace/smallcap-universe/episodes_classified.parquet')
ec_com = ec[ec['label'] == 'common'].copy()
def norm_name(s):
    if not isinstance(s, str): return ''
    s = s.upper()
    s = re.sub(r'[^A-Z0-9 ]', ' ', s)
    s = re.sub(r'\b(INC|INCORPORATED|CORP|CORPORATION|CO|COMPANY|LTD|LIMITED|LLC|LP|PLC|HOLDINGS|HOLDING|GROUP|COM|COMMON|STOCK|SHS|NEW|DE|DEL|CLASS|CL|A|B)\b', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()

ec_com['nname'] = ec_com['dirname'].fillna(ec_com['descr']).map(norm_name)
name_to_syms = {}
for nn, g in ec_com[ec_com['nname'].str.len() >= 4].groupby('nname'):
    syms = list(g['sym'].unique())
    if len(syms) <= 3:
        name_to_syms[nn] = syms

# Check which 10-12B CIKs are unmapped so far
unmapped = []
ticks_list = []
for cik, nm in zip(f10['cik'], f10['name']):
    ts = set()
    if cik in cur_tick and cur_tick[cik]: ts.add(cur_tick[cik].replace('.','-'))
    for x in subs_tick.get(cik, []):
        if x: ts.add(x.replace('.','-'))
    nn = norm_name(nm)
    if nn in name_to_syms:
        for x in name_to_syms[nn]: ts.add(x)
    ticks_list.append(sorted(ts))
    if not ts:
        unmapped.append(cik)

print(f"Mapped before EDGAR API: {len(f10)-len(unmapped)}/{len(f10)}, unmapped: {len(unmapped)}")

# Fetch unmapped CIKs from EDGAR submissions API (<=6 req/sec, descriptive User-Agent)
headers = {'User-Agent': 'MondoSupremeResearch/1.0 (paper-research@mondosupreme.com)'}
edgar_fetched = {}
cache_path = f'{OUT}/f10_edgar_cache.json'
if os.path.exists(cache_path):
    edgar_fetched = json.load(open(cache_path))

to_fetch = [c for c in unmapped if str(c) not in edgar_fetched]
print(f"Fetching {len(to_fetch)} unmapped 10-12B CIKs from EDGAR...", flush=True)
for i, cik in enumerate(to_fetch):
    url = f"https://data.sec.gov/submissions/CIK{cik:010d}.json"
    try:
        r = requests.get(url, headers=headers, timeout=10)
        if r.status_code == 200:
            d = r.json()
            edgar_fetched[str(cik)] = {
                'tickers': d.get('tickers', []),
                'name': d.get('name', ''),
                'formerNames': [x.get('name','') for x in d.get('formerNames', [])],
            }
        else:
            edgar_fetched[str(cik)] = {'tickers': [], 'status': r.status_code}
    except Exception as e:
        edgar_fetched[str(cik)] = {'tickers': [], 'err': str(e)}
    time.sleep(0.15) # ~6.5 req/s, well under 10 req/s

json.dump(edgar_fetched, open(cache_path, 'w'))

# Re-map with fetched EDGAR data
final_ticks = []
for idx, (cik, nm, ts) in enumerate(zip(f10['cik'], f10['name'], ticks_list)):
    s = set(ts)
    ef = edgar_fetched.get(str(cik), {})
    for x in ef.get('tickers', []):
        if x: s.add(x.replace('.','-'))
    for fnm in [ef.get('name','')] + ef.get('formerNames', []):
        nn = norm_name(fnm)
        if nn in name_to_syms:
            for x in name_to_syms[nn]: s.add(x)
    final_ticks.append(sorted(s))

f10['syms'] = final_ticks
print(f"Mapped after EDGAR API: {sum(1 for x in final_ticks if x)}/{len(f10)}")
f10.to_pickle(f'{OUT}/f10_mapped.pkl')
