"""Alpaca market-data helper (data only, no orders). Keys are read from the env file and never printed."""
import os, json, time, threading, urllib.request, urllib.parse, hashlib
def _load():
    for line in open('/home/box/secrets/alpaca.env'):
        line=line.strip()
        if '=' in line and not line.startswith('#'):
            k,v=line.split('=',1); k=k.replace('export ','').strip(); os.environ.setdefault(k, v.strip().strip('"').strip("'"))
_load()
H={'APCA-API-KEY-ID':os.environ['ALPACA_API_KEY_ID'],'APCA-API-SECRET-KEY':os.environ['ALPACA_API_SECRET_KEY']}
CACHE='/workspace/dt-backtest/cache'
_lock=threading.Lock(); _times=[]
RATE=180
def _throttle():
    while True:
        with _lock:
            now=time.time()
            while _times and now-_times[0]>60: _times.pop(0)
            if len(_times)<RATE:
                _times.append(now); return
            wait=60-(now-_times[0])+0.05
        time.sleep(wait)
def get(url, params, tries=6):
    q=urllib.parse.urlencode(params)
    for a in range(tries):
        _throttle()
        try:
            r=urllib.request.Request(url+'?'+q,headers=H)
            return json.load(urllib.request.urlopen(r,timeout=60))
        except urllib.error.HTTPError as e:
            if e.code in (429,500,502,503,504): time.sleep(2+5*a); continue
            raise RuntimeError(f'HTTP {e.code}: '+e.read()[:300].decode('utf8','replace'))
        except Exception as e:
            time.sleep(2+5*a)
    raise RuntimeError('failed after retries: '+url.split('?')[0])
def bars_multi(symbols, timeframe, start, end, feed='iex', cache_key=None):
    """All pages for many symbols; returns {sym:[bars]}. Cached on disk by key."""
    key=cache_key or hashlib.md5(json.dumps([sorted(symbols),timeframe,start,end,feed]).encode()).hexdigest()
    p=os.path.join(CACHE,key+'.json')
    if os.path.exists(p):
        return json.load(open(p))
    out={}; tok=None
    while True:
        prm=dict(symbols=','.join(symbols),timeframe=timeframe,start=start,end=end,limit=10000,feed=feed,adjustment='all')
        if tok: prm['page_token']=tok
        o=get('https://data.alpaca.markets/v2/stocks/bars',prm)
        for s,b in (o.get('bars') or {}).items(): out.setdefault(s,[]).extend(b)
        tok=o.get('next_page_token')
        if not tok: break
    tmp=p+'.tmp'; json.dump(out,open(tmp,'w')); os.replace(tmp,p)
    return out
