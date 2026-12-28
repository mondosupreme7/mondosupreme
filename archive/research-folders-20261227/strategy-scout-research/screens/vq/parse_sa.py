import re, json, html as H
def text(f):
    h=open(f,encoding='utf-8',errors='ignore').read()
    t=re.sub(r'<script.*?</script>','',h,flags=re.S)
    t=re.sub(r'<[^>]+>','|',t); t=H.unescape(t)
    return re.sub(r'\|+','|',t)
NUM=re.compile(r'^-?[\d,]+(\.\d+)?$|^-$')
def periods(t):
    i=t.find('Period Ending')
    if i<0: return []
    parts=[x.strip() for x in t[i:i+4000].split('|')]
    return [p for p in parts if re.match(r"^[A-Z][a-z]{2} \d{1,2}, \d{4}$",p)]
def series(t,label,n,skip_label=None):
    parts=[x.strip() for x in t.split('|')]
    for idx,x in enumerate(parts):
        if x==label:
            m=idx+1; vals=[]
            if skip_label:
                while m<len(parts) and parts[m]!=skip_label: m+=1
                m+=1
            while m<len(parts) and len(vals)<n:
                v=parts[m]
                if v=='' : m+=1; continue
                if NUM.match(v): vals.append(v); m+=1; continue
                break
            if len(vals)>=min(n,4): return vals
    return None
def f(v):
    if v is None or v=='-': return None
    return float(v.replace(',',''))
out={}
tick=[l.strip() for l in open('band_tickers.txt') if l.strip()]
for t in tick:
    d={}
    try:
        ti=text(f'sa/{t}_incq.html')
        p=periods(ti); d['q_periods']=p; n=len(p)
        rev=series(ti,'Revenue',n,skip_label='Revenue Growth') or series(ti,'Revenue',n)
        d['revenue']=[f(x) for x in rev] if rev else None
        tc=text(f'sa/{t}_cfq.html')
        p2=periods(tc); d['cf_periods']=p2; n2=len(p2)
        fc=series(tc,'Free Cash Flow',n2)
        d['fcf']=[f(x) for x in fc] if fc else None
        oc=series(tc,'Operating Cash Flow',n2)
        d['ocf']=[f(x) for x in oc] if oc else None
        cx=series(tc,'Capital Expenditures',n2)
        d['capex']=[f(x) for x in cx] if cx else None
        ts=text(f'sa/{t}_stats.html')
        for lab,key in [('Forward PE','fpe'),('PE Ratio','pe'),('FCF Yield','fcfy'),('Free Cash Flow','fcf_ttm'),('Return on Invested Capital (ROIC)','roic'),('Average Volume (20 Days)','avgvol'),('Shares Outstanding','shares')]:
            m=re.search(re.escape(lab)+r'\|\s*\|?\s*([^|]+)',ts)
            d[key]=m.group(1).strip() if m else None
        to=text(f'sa/{t}_ov.html')
        for lab,key in [('Previous Close','prevclose'),('Earnings Date','earn_date'),('Market Cap','ov_mc'),('Forward PE','ov_fpe')]:
            m=re.search(re.escape(lab)+r'\|\s*([^|]+)',to)
            d[key]=m.group(1).strip() if m else None
    except Exception as e:
        d['err']=repr(e)
    out[t]=d
json.dump(out,open('sa_parsed.json','w'),indent=1)
for t in ['DINO','MPC','ADBE']:
    d=out[t]; print(t, d['q_periods'][:8], d['revenue'][:8] if d['revenue'] else None, d['cf_periods'][:5], d['fcf'][:5] if d['fcf'] else None, {k:d[k] for k in ['fpe','fcfy','fcf_ttm','roic','avgvol','prevclose','earn_date','ov_mc']})
print('missing rev', [t for t in out if not out[t].get('revenue')])
print('missing fcf', [t for t in out if not out[t].get('fcf')])
