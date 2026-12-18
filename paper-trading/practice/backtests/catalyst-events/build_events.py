"""Build the catalyst event list (paper-only research). Inputs, all saved in work/ before any trade result exists:
candidates.csv (gap>=3%, price>=$5, ADV>=$50M, SIP RVOL>=2x name-days, from the #217/#222 SIP day files),
rh_earnings_calendar.json (Robinhood get_earnings_calendar, read-only), edgar_links.json + edgar/docs (SEC EDGAR 8-K/6-K),
edgar/shares (SEC XBRL dei:EntityCommonStockSharesOutstanding), rh_fundamentals.json (Robinhood float, today's snapshot).
Rules are fixed in METHOD.md. Writes catalyst-events/events_all.csv and events.csv (catalyst-labeled only)."""
import csv, json, os, re, sys, hashlib
from datetime import datetime
from zoneinfo import ZoneInfo
ET = ZoneInfo('America/New_York')
W = '/workspace/catalyst-study/work'; OUT = os.path.dirname(os.path.abspath(__file__))
BIO_SIC = {'2833', '2834', '2835', '2836', '8731'}
RX = dict(
  g_raise=re.compile(r"\b(rais(?:es|ed|ing)?|increas(?:es|ed|ing)|boost(?:s|ed)?|lift(?:s|ed)?)\b[^.]{0,60}\b(guidance|outlook|forecast)\b|\b(guidance|outlook|forecast)\b[^.]{0,40}\b(raised|increased)\b", re.I),
  g_cut=re.compile(r"\b(lower(?:s|ed|ing)?|reduc(?:es|ed|ing)|cut(?:s|ting)?|decreas(?:es|ed)|withdr(?:aws|ew|awn|awing)|suspend(?:s|ed))\b[^.]{0,60}\b(guidance|outlook|forecast)\b|\b(guidance|outlook|forecast)\b[^.]{0,40}\b(lowered|reduced|cut|withdrawn)\b", re.I),
  fda_strong=re.compile(r"\b(FDA|PDUFA|complete response letter|clinical hold)\b"),
  fda=re.compile(r"\b(FDA|PDUFA|EMA|CHMP|complete response letter|clinical hold|top-?line (?:results|data)|primary endpoint|pivotal (?:trial|study)|phase (?:1|2|3|I|II|III|1b|2a|2b)\b[^.]{0,80}\b(?:results|data|trial|study)|BLA|NDA|breakthrough therapy|marketing authori[sz]ation|approv(?:al|ed|es) of)\b", re.I),
  dep=re.compile(r"(resign|retire|step(?:s|ped|ping)? down|depart|terminat|separat|will not continue|leave the company|transition from)", re.I),
  off=re.compile(r"(chief executive|\bCEO\b|chief financial|\bCFO\b|chief operating|\bCOO\b|\bpresident\b|chair(?:man|woman|person)?\b|founder)", re.I),
)
def near(t, a, b, k=200):
    for m in a.finditer(t):
        if b.search(t[max(0, m.start() - k): m.end() + k]): return True
    return False
cands = [r for r in csv.DictReader(open(W + '/candidates.csv')) if r['date'] <= '2026-11-30']
cal = json.load(open(W + '/rh_earnings_calendar.json'))
ed = json.load(open(W + '/edgar_links.json')); sic = ed['sic']; symcik = ed['symcik']
links = {}
for f in ed['links']: links.setdefault((f['date'], f['symbol']), []).append(f)
rhf = json.load(open(W + '/rh_fundamentals.json'))
shares = {}
def shares_pit(s, d):
    c = symcik.get(s)
    if not c: return None
    if c not in shares:
        p = f'{W}/edgar/shares/{c}.json'; v = []
        if os.path.exists(p):
            try:
                j = json.load(open(p))
                for u in j.get('units', {}).values():
                    v += [(x['filed'], x['end'], x['val']) for x in u]
            except Exception: pass
        shares[c] = sorted(v)
    ok = [x for x in shares[c] if x[0] <= d]
    return ok[-1][2] if ok else None
def doc(acc):
    p = f"{W}/edgar/docs/{acc.replace('-', '')}.txt"
    return open(p).read() if os.path.exists(p) else None
rows = []
for r in cands:
    d, s = r['date'], r['symbol']; prev = r['prev_session'] or '2024-05-31'
    e_rh = None
    for x in cal.get(d, {}).get('results', []):
        if x.get('symbol') != s or not x.get('report'): continue
        rd, tm = x['report'].get('date'), x['report'].get('timing')
        if not rd: continue
        if (rd == d and tm != 'pm') or (prev <= rd < d and tm == 'pm') or (prev < rd < d):
            e_rh = f"{rd} {tm or 'unknown'}"
    lo = datetime.fromisoformat(prev + 'T16:00').replace(tzinfo=ET); hi = datetime.fromisoformat(d + 'T16:00').replace(tzinfo=ET)
    fl = [f for f in links.get((d, s), []) if lo < datetime.fromisoformat(f['acc_et']) <= hi]
    items = sorted({i for f in fl for i in f['items'].split(',') if i})
    texts = [(f, doc(f['acc'])) for f in fl]
    e_ed = '2.02' in items
    g_raise = g_cut = fda = dep = False; missing_docs = 0
    for f, t in texts:
        its = set(f['items'].split(','))
        if t is None:
            if its & {'2.02', '5.02', '7.01', '8.01'} or f['form'] == '6-K': missing_docs += 1
            continue
        if its & {'2.02', '7.01', '8.01'} or f['form'] == '6-K':
            g_raise |= bool(RX['g_raise'].search(t)); g_cut |= bool(RX['g_cut'].search(t))
            if (sic.get(s) in BIO_SIC and RX['fda'].search(t)) or RX['fda_strong'].search(t):
                if its & {'7.01', '8.01'} or f['form'] == '6-K' or (sic.get(s) in BIO_SIC): fda = True
        if '5.02' in its and near(t, RX['off'], RX['dep']):
            dep = True
    earn = bool(e_rh) or e_ed
    if fda and not earn: typ = 'fda_biotech'
    elif earn: typ = 'earnings'
    elif g_raise or g_cut: typ = 'guidance'
    elif dep: typ = 'exec_departure'
    elif fda: typ = 'fda_biotech'
    else: typ = 'none'
    if typ == 'guidance': sub = 'raise' if g_raise and not g_cut else ('cut' if g_cut and not g_raise else 'mixed')
    elif typ == 'earnings': sub = ('guidance_raise' if g_raise and not g_cut else 'guidance_cut' if g_cut and not g_raise else 'guidance_mixed' if g_raise else '')
    else: sub = ''
    src = []
    if e_rh: src.append('robinhood_earnings_calendar')
    if fl: src.append('sec_edgar_8k')
    fr = rhf.get(s, {})
    rows.append(dict(date=d, ticker=s, catalyst_type=typ, catalyst_detail=sub, direction='up' if float(r['gap_pct']) > 0 else 'down',
                     gap_pct=r['gap_pct'], rvol=r['rvol'], prev_close=r['prev_close'], adv_musd=round(float(r['adv_usd'])/1e6,1),
                     window='dev' if d <= '2025-06-30' else 'test',
                     earnings_rh=e_rh or '', edgar_items=';'.join(items), edgar_docs_missing=missing_docs, sic=sic.get(s, ''),
                     flag_fda=int(fda), flag_guidance_raise=int(g_raise), flag_guidance_cut=int(g_cut), flag_exec_departure=int(dep), flag_earnings=int(earn),
                     shares_out_pit_sec=shares_pit(s, d) or '', float_rh_current=fr.get('float') or '', float_rh_asof=fr.get('market_date') or '',
                     label_source='+'.join(src) or 'none'))
cols = list(rows[0])
with open(OUT + '/events_all.csv', 'w') as fh:
    w = csv.DictWriter(fh, fieldnames=cols, lineterminator='\n'); w.writeheader(); w.writerows(rows)
ev = [x for x in rows if x['catalyst_type'] != 'none']
with open(OUT + '/events.csv', 'w') as fh:
    w = csv.DictWriter(fh, fieldnames=cols, lineterminator='\n'); w.writeheader(); w.writerows(ev)
from collections import Counter
c = Counter((x['window'], x['catalyst_type'], x['direction']) for x in rows)
summ = {f'{a}|{b}|{dd}': n for (a, b, dd), n in sorted(c.items())}
summ['sha256_events_csv'] = hashlib.sha256(open(OUT + '/events.csv', 'rb').read()).hexdigest()
summ['n_candidates'] = len(rows); summ['n_events'] = len(ev)
json.dump(summ, open(OUT + '/events_summary.json', 'w'), indent=1)
print(json.dumps(summ, indent=0))
