"""Catalyst labeling from SEC EDGAR (public, reproducible). Paper-only research; no brokerage calls.
Step A: ticker->CIK, submissions (8-K list with items + acceptance time), SIC, point-in-time shares outstanding.
Step B: for each gap candidate, 8-Ks accepted in (prev session 16:00 ET, event day 20:00 ET]; fetch primary doc + EX-99 text
for items 2.02/5.02/7.01/8.01 and cache it. Max ~8 requests/second (SEC limit is 10)."""
import os, json, time, csv, re, threading, urllib.request, gzip
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor
ET = ZoneInfo('America/New_York'); UTC = ZoneInfo('UTC')
W = '/workspace/catalyst-study/work'; C = W + '/edgar'; os.makedirs(C + '/sub', exist_ok=True); os.makedirs(C + '/docs', exist_ok=True); os.makedirs(C + '/shares', exist_ok=True)
UA = {'User-Agent': 'mondosupreme paper-trading research bot research@mondosupreme.com', 'Accept-Encoding': 'gzip'}
_lock = threading.Lock(); _t = [0.0]
def get(url, tries=5):
    for a in range(tries):
        with _lock:
            w = _t[0] + 0.13 - time.time()
            if w > 0: time.sleep(w)
            _t[0] = time.time()
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60)
            b = r.read()
            if r.headers.get('Content-Encoding') == 'gzip': b = gzip.decompress(b)
            return b
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(3 + 5 * a)
        except Exception:
            time.sleep(3 + 5 * a)
    return None
def cached(path, url):
    if os.path.exists(path): return open(path, 'rb').read()
    b = get(url)
    if b is not None: open(path, 'wb').write(b)
    return b

cands = [r for r in csv.DictReader(open(W + '/candidates.csv')) if r['date'] <= '2026-11-30']
syms = sorted({r['symbol'] for r in cands})
tick = json.loads(cached(C + '/company_tickers.json', 'https://www.sec.gov/files/company_tickers.json'))
cik = {}
for v in tick.values():
    cik.setdefault(v['ticker'].upper().replace('-', '.'), int(v['cik_str']))
    cik.setdefault(v['ticker'].upper(), int(v['cik_str']))
def sub(s):
    c = cik.get(s) or cik.get(s.replace('.', '-'))
    if not c: return s, None
    b = cached(f'{C}/sub/{c}.json', f'https://data.sec.gov/submissions/CIK{c:010d}.json')
    if b is None: return s, None
    j = json.loads(b)
    for f in j.get('filings', {}).get('files', []):
        if f.get('filingTo', '') >= '2024-05-01':
            cached(f"{C}/sub/{f['name']}", f"https://data.sec.gov/submissions/{f['name']}")
    cached(f'{C}/shares/{c}.json', f'https://data.sec.gov/api/xbrl/companyconcept/CIK{c:010d}/dei/EntityCommonStockSharesOutstanding.json')
    return s, c
with ThreadPoolExecutor(3) as ex:
    res = list(ex.map(sub, syms))
symcik = {s: c for s, c in res if c}
print('symbols', len(syms), 'with CIK', len(symcik), flush=True)

def filings(c):
    j = json.loads(open(f'{C}/sub/{c}.json').read()); out = []
    blocks = [j['filings']['recent']] + [json.loads(open(f"{C}/sub/{f['name']}").read()) for f in j['filings'].get('files', []) if os.path.exists(f"{C}/sub/{f['name']}")]
    for b in blocks:
        for i in range(len(b['accessionNumber'])):
            if b['form'][i] not in ('8-K', '8-K/A', '6-K'): continue
            out.append(dict(acc=b['accessionNumber'][i], form=b['form'][i], acc_dt=b['acceptanceDateTime'][i], items=b.get('items', [''] * 99999)[i] or '', primary=b['primaryDocument'][i]))
    return j.get('sic') or '', j.get('sicDescription') or '', out
meta = {}
for s, c in symcik.items():
    meta[s] = filings(c)
need = []; links = []
for r in cands:
    s = r['symbol']
    if s not in meta: continue
    prev = r['prev_session'] or '2024-05-31'
    lo = datetime.fromisoformat(prev + 'T16:00').replace(tzinfo=ET); hi = datetime.fromisoformat(r['date'] + 'T20:00').replace(tzinfo=ET)
    for f in meta[s][2]:
        t = datetime.fromisoformat(f['acc_dt'].replace('Z', '+00:00')).astimezone(ET)
        if lo < t <= hi:
            links.append(dict(date=r['date'], symbol=s, cik=symcik[s], **f, acc_et=t.isoformat()))
print('8-K/6-K filings in event windows', len(links), flush=True)
json.dump(dict(sic={s: meta[s][0] for s in meta}, sicdesc={s: meta[s][1] for s in meta}, links=links, symcik=symcik), open(W + '/edgar_links.json', 'w'))

def doc_fetch(f):
    c = f['cik']; a = f['acc'].replace('-', '')
    p = f'{C}/docs/{a}.txt'
    if os.path.exists(p): return 0
    texts = []
    b = get(f'https://www.sec.gov/Archives/edgar/data/{c}/{a}/{f["primary"]}')
    if b: texts.append(b)
    idx = get(f'https://www.sec.gov/Archives/edgar/data/{c}/{a}/index.json')
    if idx:
        try:
            items = json.loads(idx)['directory']['item']
            ex = [x['name'] for x in items if re.search(r'ex[-_]?99', x['name'], re.I) and x['name'].lower().endswith(('.htm', '.html', '.txt'))]
            for n in ex[:2]:
                b2 = get(f'https://www.sec.gov/Archives/edgar/data/{c}/{a}/{n}')
                if b2: texts.append(b2)
        except Exception: pass
    t = ' '.join(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', x.decode('utf8', 'replace'))) for x in texts)
    t = re.sub(r'&nbsp;|&#160;|&#xa0;', ' ', t)
    open(p, 'w').write(t[:200000]); return 1
todo = [f for f in links if (set(f['items'].split(',')) & {'2.02', '5.02', '7.01', '8.01'}) or f['form'] == '6-K']
seen = set(); uniq = []
for f in todo:
    if f['acc'] not in seen: seen.add(f['acc']); uniq.append(f)
print('docs to fetch', len(uniq), flush=True)
n = 0
with ThreadPoolExecutor(8) as ex:
    for k, _ in enumerate(ex.map(doc_fetch, uniq)):
        if k % 500 == 0: print('docs', k, len(uniq), time.strftime('%H:%M:%S'), flush=True)
print('done', flush=True)
