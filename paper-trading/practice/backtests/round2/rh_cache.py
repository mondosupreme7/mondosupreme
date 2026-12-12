"""Reusable cache for Robinhood minute bars (read-only data; paper-trading research only, no orders, no account tools).
Robinhood data is fetched by an agent through the connector tool get_equity_historicals (interval 'minute', bounds 'regular',
adjustment_type 'split') and saved as gzip JSON under RH_CACHE (default /workspace/rh-cache/), one file per symbol and session:
    <RH_CACHE>/<SYM>/<YYYY-MM-DD>.json.gz   ->  {"symbol", "date", "bars": [{"t": epoch_s, "o","h","l","c","v"}, ...]}
Measured limits (Dec 12, 2026 probe): real minute bars only from about Oct 28-30, 2026 (older dates come back as flat
interpolated filler with volume 0), and the connector truncates each reply to about 50 minute bars. load_day() drops
interpolated filler, so a day without real bars returns None and the caller falls back to the Alpaca day-pickles.
Never commit cache data."""
import gzip, json, os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
ET = ZoneInfo('America/New_York')
RH_CACHE = os.environ.get('RH_CACHE', '/workspace/rh-cache')

def parse_bars(raw_bars):
    """Connector 'bars' list -> harness bar dicts (t epoch, dt ET, o/h/l/c/v), dropping interpolated gap-fill."""
    out = []
    for b in raw_bars:
        if b.get('interpolated') or not b.get('volume'):
            continue
        t = datetime.fromisoformat(b['begins_at'].replace('Z', '+00:00')).astimezone(timezone.utc)
        out.append(dict(t=int(t.timestamp()), dt=t.astimezone(ET), o=float(b['open_price']), h=float(b['high_price']),
                        l=float(b['low_price']), c=float(b['close_price']), v=int(b['volume'])))
    return sorted(out, key=lambda x: x['t'])

def save_day(symbol, day, raw_bars, root=RH_CACHE):
    bars = [{k: (b[k] if k != 'dt' else None) for k in ('t', 'o', 'h', 'l', 'c', 'v')} for b in parse_bars(raw_bars)]
    p = os.path.join(root, symbol, f'{day}.json.gz'); os.makedirs(os.path.dirname(p), exist_ok=True)
    with gzip.open(p, 'wt') as f: json.dump(dict(symbol=symbol, date=day, bars=bars), f)
    return p

def load_day(symbol, day, root=RH_CACHE, min_bars=300):
    """Cached regular-session bars for one symbol and session in the harness format, or None if absent or too sparse."""
    p = os.path.join(root, symbol, f'{day}.json.gz')
    if not os.path.exists(p): return None
    with gzip.open(p, 'rt') as f: bars = json.load(f)['bars']
    if len(bars) < min_bars: return None
    for b in bars: b['dt'] = datetime.fromtimestamp(b['t'], ET)
    return bars

# ---- daily bars (added for the time-of-day study) ----
def parse_daily(raw_bars):
    """Connector daily 'bars' -> [{d, o, h, l, c, v}], real bars only (drops interpolated filler and zero volume)."""
    return [dict(d=b['begins_at'][:10], o=float(b['open_price']), h=float(b['high_price']), l=float(b['low_price']),
                 c=float(b['close_price']), v=int(b['volume'])) for b in raw_bars if not b.get('interpolated') and b.get('volume')]

def save_daily(symbol, raw_bars, root=RH_CACHE):
    """Merge parsed daily bars into <root>/daily/<SYM>.json.gz (keyed by date, so several windowed calls can be saved in turn)."""
    p = os.path.join(root, 'daily', f'{symbol}.json.gz'); os.makedirs(os.path.dirname(p), exist_ok=True)
    have = {}
    if os.path.exists(p):
        with gzip.open(p, 'rt') as f: have = {x['d']: x for x in json.load(f)}
    have.update({x['d']: x for x in parse_daily(raw_bars)})
    with gzip.open(p, 'wt') as f: json.dump([have[k] for k in sorted(have)], f)
    return p

def load_daily(symbol, root=RH_CACHE):
    p = os.path.join(root, 'daily', f'{symbol}.json.gz')
    if not os.path.exists(p): return None
    with gzip.open(p, 'rt') as f: return json.load(f)
