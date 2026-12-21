#!/usr/bin/env python3
"""Day-trade shadow-candidate auto-grader (PAPER ONLY, informational, not advice).

Grades the candidates logged in stocks/day-trade/ideas against 1-minute bars and
writes stocks/day-trade/grades/<session>.json plus a running summary.json.
No orders are placed. A grade is shadow research, not a book trade.

Inputs (per session):
  * <ideas-dir>/<session>.json  -> {"session": ..., "candidates": [...]}
  * <ideas-dir>/*.md            -> the LAST fenced ```json block containing "candidates";
                                   its "session" field names the session (file names may be the night written).
Data: Alpaca market data v2 1-minute bars. The primary grade uses the SIP feed
(source alpaca_sip_1m). Next-day grading is older than 15 minutes, so the free
plan serves SIP. IEX is graded a second time as a sensitivity line only. Keys
are ALPACA_API_KEY_ID and ALPACA_API_SECRET_KEY, the same names
scripts/alpaca_data.py reads. Key values are never printed or written. If SIP
or IEX fails for a ticker, the row is left ungraded: bars are never filled in
or guessed, and SIP never falls back to IEX. Yahoo v8 chart volume is still
read for derived VWAP setups when it is available (recorded as vwap_volume);
Yahoo prices are not used as a bar source.

Each session file records top-level "feed": "sip". summary.json records
top-level "feed": "sip" and "sensitivity_feed": "iex". Row source and the
per-row iex block are unchanged.

Candidate modes:
  * fixed level: trigger.price set and condition break_below/break_above -> stop-entry at that price.
  * open entry: condition open_* and no setup_rule -> enters at the 09:30 open if the condition holds.
  * derived setup: setup_rule in {orb, vwap_rejection, orb_then_vwap} (nightly ideas whose levels are
    dynamic: OR low-0.01, signal-bar low-0.01, ...). Replays the book's rules v1.1 signal logic.
    An open_* trigger or filters.open_* then acts as an opening qualifier, not as the entry.

Headline R is the managed result when breakeven_at_r is set (stop to breakeven at
+1R). The raw no-breakeven result is the secondary `raw` field. Net R follows the
paper engine fill in intraday_step.py: 0.05% slippage and the risk locked at entry.
"""
import argparse, glob, json, math, os, re, sys, time
from datetime import datetime, timedelta, date as ddate, time as dtime
from zoneinfo import ZoneInfo

try:
    import requests
except ImportError:  # pragma: no cover
    requests = None
    import urllib.request, urllib.parse

ET = ZoneInfo("America/New_York")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SLIP = 0.0005
OR_MIN, OR_MAX = 0.003, 0.025
LAST_ENTRY = dtime(15, 30)
ORB_LAST = dtime(11, 0)
VWAP_FIRST = dtime(10, 30)
BLACKOUTS = [(dtime(9, 58), dtime(10, 2))]
EXTRA_BLACKOUTS = {"2026-12-09": [(dtime(13, 58), dtime(14, 2))]}
HOLIDAYS = {"2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25", "2026-06-19",
            "2026-07-03", "2026-09-07", "2026-11-26", "2026-12-25", "2027-01-01"}


def now_et():
    s = os.environ.get("GRADER_NOW")
    return datetime.fromisoformat(s).astimezone(ET) if s else datetime.now(ET)


def hm(s):
    h, m = s.split(":")
    return dtime(int(h), int(m))


def tmin(t):
    return t.hour * 60 + t.minute


# ---------------------------------------------------------------- HTTP
def http_json(url, params=None, headers=None, tries=3):
    last = None
    for i in range(tries):
        try:
            if requests is not None:
                r = requests.get(url, params=params, headers=headers, timeout=30)
                if r.status_code != 200:
                    raise RuntimeError(f"HTTP {r.status_code}")
                return r.json()
            q = ("?" + urllib.parse.urlencode(params)) if params else ""
            req = urllib.request.Request(url + q, headers=headers or {})
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode())
        except Exception as e:  # noqa
            last = e
            time.sleep(1.5 * (i + 1))
    raise RuntimeError(redact(last))


def _secret_values():
    values = []
    for name in ("ALPACA_API_KEY_ID", "ALPACA_API_SECRET_KEY"):
        raw = (os.environ.get(name) or "").strip()
        if len(raw) < 4 or raw in values:
            continue
        values.append(raw)
    return values


def redact(text):
    """Remove key material from a message before it is printed or stored."""
    value = str(text)
    for secret in _secret_values():
        value = value.replace(secret, "[redacted]")
    return value


def alpaca_keys():
    """Same env names as scripts/alpaca_data.py. Never a file, and never logged."""
    key = (os.environ.get("ALPACA_API_KEY_ID") or "").strip()
    secret = (os.environ.get("ALPACA_API_SECRET_KEY") or "").strip()
    if key and secret:
        return key, secret
    return None, None


def _bar(ts_iso_or_epoch, o, h, l, c, v):
    if isinstance(ts_iso_or_epoch, str):
        t = datetime.fromisoformat(ts_iso_or_epoch.replace("Z", "+00:00")).astimezone(ET)
    else:
        t = datetime.fromtimestamp(ts_iso_or_epoch, ET)
    return dict(dt=t.replace(second=0, microsecond=0), o=float(o), h=float(h), l=float(l), c=float(c), v=float(v or 0))


def fetch_alpaca(sym, day, feed="sip"):
    if feed not in ("sip", "iex"):
        raise RuntimeError(f"unsupported alpaca feed {feed!r}")
    k, s = alpaca_keys()
    if not k:
        raise RuntimeError("alpaca keys not available")
    hdr = {"APCA-API-KEY-ID": k, "APCA-API-SECRET-KEY": s}
    bars, tok = [], None
    while True:
        p = dict(timeframe="1Min", start=f"{day}T09:30:00-05:00", end=f"{day}T16:00:00-05:00",
                 feed=feed, limit=10000, adjustment="raw")
        # use ET offset for the date (DST-safe)
        off = datetime.combine(ddate.fromisoformat(day), dtime(12), ET).strftime("%z")
        p["start"] = f"{day}T09:30:00{off[:3]}:{off[3:]}"
        p["end"] = f"{day}T16:00:00{off[:3]}:{off[3:]}"
        if tok:
            p["page_token"] = tok
        j = http_json(f"https://data.alpaca.markets/v2/stocks/{sym}/bars", p, hdr)
        for b in j.get("bars") or []:
            bars.append(_bar(b["t"], b["o"], b["h"], b["l"], b["c"], b.get("v")))
        tok = j.get("next_page_token")
        if not tok:
            break
    return regular(bars)


def fetch_yahoo(sym, day, interval="1m"):
    d = ddate.fromisoformat(day)
    p1 = int(datetime.combine(d, dtime(0), ET).timestamp())
    p2 = p1 + 86400
    j = http_json(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}",
                  dict(interval=interval, period1=p1, period2=p2, includePrePost="false"),
                  {"User-Agent": "Mozilla/5.0"})
    res = (j.get("chart") or {}).get("result")
    if not res:
        raise RuntimeError(f"yahoo: no chart for {sym}")
    r = res[0]
    q = r["indicators"]["quote"][0]
    bars = []
    for i, ts in enumerate(r.get("timestamp") or []):
        o, h, l, c = (q[k][i] for k in ("open", "high", "low", "close"))
        if None in (o, h, l, c):
            continue
        bars.append(_bar(ts, o, h, l, c, q["volume"][i]))
    return regular(bars), interval


def regular(bars):
    return sorted([b for b in bars if dtime(9, 30) <= b["dt"].time() < dtime(16, 0)], key=lambda b: b["dt"])


_CACHE = {}
_YV_CACHE = {}
FEED_SOURCE = {"sip": "alpaca_sip_1m", "iex": "alpaca_iex_1m"}
GRADE_FEED = "sip"
SENSITIVITY_FEED = "iex"


def _yahoo_volume(sym, day):
    """Yahoo volume map for VWAP. Prices from Yahoo are not used as bars."""
    key = (sym, day)
    if key in _YV_CACHE:
        return _YV_CACHE[key]
    yv = None
    try:
        yb, _iv = fetch_yahoo(sym, day)
        yv = {b["dt"]: b["v"] for b in yb}
    except Exception:
        yv = None
    _YV_CACHE[key] = yv
    return yv


def get_bars(sym, day, feed="sip"):
    """Return (bars, source, yahoo_volume_map or None) for one Alpaca feed.

    A failed or empty feed returns no bars. Callers must not substitute the
    other feed or invent a series.
    """
    if feed not in FEED_SOURCE:
        raise RuntimeError(f"unsupported alpaca feed {feed!r}")
    key = (sym, day, feed)
    if key in _CACHE:
        return _CACHE[key]
    bars, source = None, None
    try:
        bars = fetch_alpaca(sym, day, feed=feed)
        if not bars:
            raise RuntimeError("alpaca returned no bars")
        source = FEED_SOURCE[feed]
    except Exception as e:
        bars = None
        source = None
        print(redact(f"error: alpaca {feed} 1m bars failed for {sym} {day}: {e}"), file=sys.stderr)
    yv = _yahoo_volume(sym, day)
    out = (bars or [], source or "none", yv)
    _CACHE[key] = out
    return out


# ---------------------------------------------------------------- indicators
def with_vwap(bars, yv):
    """Attach cumulative session VWAP; use Yahoo volume when available for that minute."""
    used_yahoo = False
    pv = vv = 0.0
    out = []
    for b in bars:
        v = b["v"]
        if yv is not None and b["dt"] in yv and yv[b["dt"]]:
            v = yv[b["dt"]]
            used_yahoo = True
        x = dict(b)
        tp = (b["h"] + b["l"] + b["c"]) / 3
        pv += tp * v
        vv += v
        x["vw"] = pv / vv if vv else tp
        out.append(x)
    return out, used_yahoo


def five_min(bars):
    out = {}
    for b in bars:
        k = b["dt"].replace(minute=b["dt"].minute - b["dt"].minute % 5)
        x = out.get(k)
        if not x:
            out[k] = dict(dt=k, o=b["o"], h=b["h"], l=b["l"], c=b["c"])
        else:
            x["h"] = max(x["h"], b["h"]); x["l"] = min(x["l"], b["l"]); x["c"] = b["c"]
    return [out[k] for k in sorted(out)]


def in_blackout(day, t):
    tt = t.time()
    return any(a <= tt <= b for a, b in BLACKOUTS + EXTRA_BLACKOUTS.get(day, []))


# ---------------------------------------------------------------- input parsing
def parse_md(path):
    txt = open(path).read()
    blocks = re.findall(r"```json\s*\n(.*?)```", txt, flags=re.S)
    for blk in reversed(blocks):
        if '"candidates"' in blk:
            return json.loads(blk)
    return None


def load_sessions(ideas_dir):
    sessions = {}
    for p in sorted(glob.glob(os.path.join(ideas_dir, "*.json"))):
        name = os.path.basename(p)[:-5]
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", name) and name != "summary":
            continue
        try:
            obj = json.load(open(p))
        except Exception as e:
            print(f"skip {p}: {e}", file=sys.stderr); continue
        if isinstance(obj, dict) and "candidates" in obj:
            sessions[obj.get("session") or name] = (obj, p)
    for p in sorted(glob.glob(os.path.join(ideas_dir, "*.md"))):
        name = os.path.basename(p)[:-3]
        try:
            obj = parse_md(p)
        except Exception as e:
            print(f"skip {p}: bad json block: {e}", file=sys.stderr); continue
        if obj is None:
            print(f"note: {p} has no grader json block; skipped", file=sys.stderr); continue
        s = obj.get("session") or (name if re.fullmatch(r"\d{4}-\d{2}-\d{2}", name) else None)
        if not s or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
            print(f"note: {p} block has no session date; skipped", file=sys.stderr); continue
        if s in sessions and sessions[s][1].endswith(".json"):
            continue  # explicit json wins
        sessions[s] = (obj, p)
    return sessions


def plan_grade(session, ideas_dir, out_dir, now, event, is_session):
    """Return a skip reason, or "" when this run should grade.

    A missing ideas file, a day that is not an NYSE session, and a session
    that is still open are skips (the workflow exits 0). A schedule run also
    skips a date that already has a grade file, so the 20:30 UTC and 21:30 UTC
    clocks write each ET date once. workflow_dispatch regrades a closed session.
    """
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", session or ""):
        return f"date {session!r} is not YYYY-MM-DD"
    day = ddate.fromisoformat(session)
    if not is_session(day):
        return f"{session} is not an NYSE session"
    if not os.path.isfile(os.path.join(ideas_dir, session + ".json")):
        return f"no ideas file for {session}"
    if day > now.date() or (day == now.date() and now.time() < dtime(16, 0)):
        return f"{session} is still open"
    if event == "schedule" and os.path.isfile(os.path.join(out_dir, session + ".json")):
        return f"{session} already graded"
    return ""


def session_closed(session, now):
    d = ddate.fromisoformat(session)
    if d > now.date():
        return False, "future session"
    if d == now.date() and now.time() < dtime(16, 0):
        return False, "session is today and not closed (before 16:00 ET)"
    return True, ""


def family(cand):
    if cand.get("setup_rule"):
        return cand["setup_rule"]
    return (cand.get("trigger") or {}).get("condition") or "unknown"


# ---------------------------------------------------------------- grading core
def walk_exit(bars, i_entry, entry, stop, target, side, end_t, be_at_r=None):
    """Walk bars from the entry bar. Returns dict(exit, exit_time, status, mfe_r, mae_r)."""
    short = side == "short"
    risk = (stop - entry) if short else (entry - stop)
    cur_stop = stop
    moved = False
    one_r = None
    if be_at_r:
        one_r = entry - be_at_r * risk if short else entry + be_at_r * risk
    mfe = mae = 0.0
    last = None
    for k in range(i_entry, len(bars)):
        b = bars[k]
        if b["dt"].time() >= end_t:
            px = b["o"]
            return dict(exit=px, exit_time=b["dt"].strftime("%H:%M"), status="time_exit", mfe=mfe, mae=mae, risk=risk)
        last = b
        fav = (entry - b["l"]) if short else (b["h"] - entry)
        adv = (b["h"] - entry) if short else (entry - b["l"])
        stop_hit = b["h"] >= cur_stop if short else b["l"] <= cur_stop
        if stop_hit:  # conservative: stop first if stop and target share a bar
            px = max(b["o"], cur_stop) if short else min(b["o"], cur_stop)
            mae = max(mae, adv)
            status = "breakeven" if moved else "stop"
            return dict(exit=px, exit_time=b["dt"].strftime("%H:%M"), status=status, mfe=mfe, mae=mae, risk=risk)
        if target is not None and k > i_entry:  # no target credit on the entry bar
            if (b["l"] <= target) if short else (b["h"] >= target):
                px = min(b["o"], target) if short else max(b["o"], target)
                mfe = max(mfe, fav); mae = max(mae, adv)
                return dict(exit=px, exit_time=b["dt"].strftime("%H:%M"), status="target", mfe=mfe, mae=mae, risk=risk)
        mfe = max(mfe, fav); mae = max(mae, adv)
        if one_r is not None and not moved and ((b["l"] <= one_r) if short else (b["h"] >= one_r)):
            moved = True
            cur_stop = entry
    px = last["c"] if last else entry
    return dict(exit=px, exit_time=last["dt"].strftime("%H:%M") if last else None, status="time_exit", mfe=mfe, mae=mae, risk=risk)


def r_of(entry, exit_px, risk, side, slip=0.0):
    short = side == "short"
    e = entry * (1 - slip) if short else entry * (1 + slip)
    x = exit_px * (1 + slip) if short else exit_px * (1 - slip)
    g = (e - x) if short else (x - e)
    return g / risk


def engine_net_r(side, entry, stop, exit_px, status):
    """Net R from the paper engine's fill, measured against the risk locked at entry.

    Mirrors stocks/day-trade/engine/scripts/intraday_step.py: the entry is slipped
    0.05% (worse), initialRiskPerShare is that fill versus the planned stop, and
    close_pos divides by that risk even after a breakeven move. A stop, breakeven
    stop, or time exit is slipped 0.05%. A target fill is the target price itself.
    Stored entry and risk are rounded to 4 decimals; the trade R is rounded to 2,
    the same rounding close_pos writes onto the ledger.
    """
    if entry is None or stop is None or exit_px is None or side not in ("long", "short"):
        return None
    short = side == "short"
    entry_raw = entry * ((1 - SLIP) if short else (1 + SLIP))
    stored_entry = round(entry_raw, 4)
    rps = round((stop - entry_raw) if short else (entry_raw - stop), 4)
    if rps <= 0 or stored_entry <= 0:
        return None
    px = exit_px
    if status != "target":
        px = exit_px * ((1 + SLIP) if short else (1 - SLIP))
    sign = -1 if short else 1
    return round(sign * (px - stored_entry) / rps, 2)


def _scored(entry, stop, walked, side):
    risk = walked["risk"]
    gross = round(r_of(entry, walked["exit"], risk, side), 3)
    net = engine_net_r(side, entry, stop, walked["exit"], walked["status"])
    return gross, net


def finish(res, bars, i_entry, entry, stop, target, side, end_t, cand):
    raw = walk_exit(bars, i_entry, entry, stop, target, side, end_t)
    managed = raw
    if cand.get("breakeven_at_r"):
        managed = walk_exit(bars, i_entry, entry, stop, target, side, end_t, be_at_r=cand["breakeven_at_r"])
    gross, net = _scored(entry, stop, managed, side)
    res.update(entry=round(entry, 4), stop=round(stop, 4), target=round(target, 4) if target is not None else None,
               exit=round(managed["exit"], 4), exit_time=managed["exit_time"], status=managed["status"],
               r=gross, r_net=net,
               mfe_r=round(managed["mfe"] / managed["risk"], 3), mae_r=round(managed["mae"] / managed["risk"], 3))
    if cand.get("breakeven_at_r"):
        raw_gross, raw_net = _scored(entry, stop, raw, side)
        res["raw"] = dict(status=raw["status"], exit=round(raw["exit"], 4), exit_time=raw["exit_time"],
                          r=raw_gross, r_net=raw_net,
                          note="no breakeven move; the stop stays at the initial stop")
    return res


def empty_result(cand, status, reason=None):
    r = dict(ticker=cand.get("ticker"), side=cand.get("side"), setup=cand.get("setup"), pick=bool(cand.get("pick")), setup_family=family(cand),
             triggered=False, status=status, trigger_time=None, minutes_to_trigger=None,
             entry=None, stop=cand.get("stop"), target=cand.get("target"), exit=None, exit_time=None,
             r=None, r_net=None, mfe_r=None, mae_r=None)
    if reason:
        r["reason"] = reason
    return r


def base_result(cand):
    return dict(ticker=cand.get("ticker"), side=cand.get("side"), setup=cand.get("setup"), pick=bool(cand.get("pick")), setup_family=family(cand),
                triggered=True)


def open_condition_holds(cond, price, pmax, open_px):
    if cond == "open_at_or_below":
        return open_px <= price
    if cond == "open_at_or_above":
        return open_px >= price
    if cond == "open_between":
        return price <= open_px <= pmax
    return True


def grade_fixed(cand, bars, session):
    side = cand["side"]
    trig = cand.get("trigger") or {}
    cond = trig.get("condition")
    price = trig.get("price")
    stop = cand.get("stop")
    win = cand.get("window") or {}
    start = hm(win.get("start") or "09:30")
    end = hm(win.get("end") or "15:55")
    nb = hm(trig["not_before"]) if trig.get("not_before") else start
    if price is None:
        return empty_result(cand, "invalid", "no trigger price and no setup_rule to derive one")
    if stop is None:
        stop_missing = True
    else:
        stop_missing = False
    i_entry = None
    entry = None
    if cond in ("open_at_or_below", "open_at_or_above", "open_between"):
        b0 = bars[0]
        op = b0["o"]
        if not open_condition_holds(cond, price, trig.get("price_max"), op):
            r = empty_result(cand, "not_triggered", f"open {op} failed {cond} {price}" + (f"-{trig.get('price_max')}" if trig.get("price_max") else ""))
            r["open"] = op
            return r
        i_entry, entry = 0, op
    elif cond in ("break_below", "break_above"):
        for i, b in enumerate(bars):
            t = b["dt"].time()
            if t < nb or t < start:
                continue
            if t >= LAST_ENTRY or t >= end:
                break
            if cond == "break_below" and b["l"] <= price:
                i_entry = i
                entry = min(price, b["o"])  # gap through the trigger fills at the open
                break
            if cond == "break_above" and b["h"] >= price:
                i_entry = i
                entry = max(price, b["o"])
                break
    else:
        return empty_result(cand, "invalid", f"unknown trigger condition {cond}")
    if i_entry is None:
        return empty_result(cand, "not_triggered")
    ttime = bars[i_entry]["dt"]
    mins = tmin(ttime) - tmin(start)
    if stop_missing:
        r = base_result(cand)
        r.update(status="invalid", reason="triggered but no stop written; R undefined",
                 trigger_time=ttime.strftime("%H:%M"), minutes_to_trigger=mins, entry=round(entry, 4),
                 exit=None, exit_time=None, r=None, r_net=None, mfe_r=None, mae_r=None)
        return r
    if (side == "short" and stop <= entry) or (side == "long" and stop >= entry):
        r = empty_result(cand, "invalid", "stop on wrong side of entry")
        r.update(triggered=True, trigger_time=ttime.strftime("%H:%M"), entry=round(entry, 4))
        return r
    risk = abs(entry - stop)
    target = cand.get("target")
    if target is None and cand.get("target_r"):
        target = entry - cand["target_r"] * risk if side == "short" else entry + cand["target_r"] * risk
    res = base_result(cand)
    res.update(trigger_time=ttime.strftime("%H:%M"), minutes_to_trigger=mins, trigger_price=price, mode="fixed")
    return finish(res, bars, i_entry, entry, stop, target, side, end, cand)


def grade_derived(cand, bars, session, spy, day_filters_note):
    side = cand["side"]
    short = side == "short"
    rule = cand["setup_rule"]
    trig = cand.get("trigger") or {}
    filt = dict(cand.get("filters") or {})
    win = cand.get("window") or {}
    start = hm(win.get("start") or "09:35")
    end = hm(win.get("end") or "15:55")
    notes = []
    op = bars[0]["o"]
    # opening qualifiers
    quals = []
    if trig.get("condition") in ("open_at_or_below", "open_at_or_above", "open_between") and trig.get("price") is not None:
        quals.append((trig["condition"], trig["price"], trig.get("price_max")))
    if filt.get("open_at_or_above") is not None:
        quals.append(("open_at_or_above", filt["open_at_or_above"], None))
    if filt.get("open_at_or_below") is not None:
        quals.append(("open_at_or_below", filt["open_at_or_below"], None))
    if filt.get("open_gap_pct_min") is not None and filt.get("prev_close"):
        pc = filt["prev_close"]
        gap = (op / pc - 1) * 100
        if abs(gap) < filt["open_gap_pct_min"]:
            r = empty_result(cand, "not_triggered", f"open gap {gap:+.2f}% under the {filt['open_gap_pct_min']}% bar")
            r.update(open=op, mode="derived")
            return r
    for cond, p, pmax in quals:
        if not open_condition_holds(cond, p, pmax, op):
            r = empty_result(cand, "not_triggered", f"open {op} failed {cond} {p}" + (f"-{pmax}" if pmax else ""))
            r.update(open=op, mode="derived")
            return r
    orb = [b for b in bars if b["dt"].time() < dtime(9, 35)]
    if len(orb) < 1:
        return empty_result(cand, "no_data", "no opening-range bars")
    orh = max(b["h"] for b in orb); orl = min(b["l"] for b in orb)
    or_w = (orh - orl) / ((orh + orl) / 2)
    orb_ok = OR_MIN <= or_w <= OR_MAX
    spyi = {b["dt"]: k for k, b in enumerate(spy)} if spy else {}
    blocked = []
    r201 = filt.get("rule201_level")
    for i, b in enumerate(bars):
        t = b["dt"]
        tt = t.time()
        if tt < dtime(9, 35) or i < 5:
            continue
        if tt >= LAST_ENTRY or tt >= end:
            break
        sig = None
        if rule in ("orb", "orb_then_vwap") and tt < ORB_LAST and tt >= start and orb_ok:
            if short:
                st = round(orl - 0.01, 2)
                if b["l"] <= st and all(x["l"] > st for x in bars[5:i]):
                    sig = ("ORB", st, round(orh + 0.01, 2))
            else:
                lt = round(orh + 0.01, 2)
                if b["h"] >= lt and all(x["h"] < lt for x in bars[5:i]):
                    sig = ("ORB", lt, round(orl - 0.01, 2))
        if sig is None and rule in ("vwap_rejection", "orb_then_vwap") and tt >= VWAP_FIRST and tt >= start:
            bucket = t.replace(minute=t.minute - t.minute % 5)
            fm = five_min(bars[:i])
            done = [x for x in fm if x["dt"] + timedelta(minutes=5) <= bucket]
            if len(done) >= 4 and done[-1]["dt"] + timedelta(minutes=5) == bucket:
                def va(end_dt):
                    j = max(k for k, x in enumerate(bars) if x["dt"] < end_dt)
                    return bars[j]["vw"]
                B = done[-1]
                prior = done[-4:-1]
                vB = va(B["dt"] + timedelta(minutes=5))
                pv = [va(x["dt"] + timedelta(minutes=5)) for x in prior]
                earlier = [x for x in bars[:i] if x["dt"] >= bucket]
                if short and all(x["c"] < v for x, v in zip(prior, pv)) and B["h"] >= vB and B["c"] < vB:
                    tp = round(B["l"] - 0.01, 2)
                    if b["l"] <= tp and all(x["l"] > tp for x in earlier):
                        sig = ("VWAP rejection", tp, round(B["h"] + 0.01, 2))
                elif (not short) and all(x["c"] <= v for x, v in zip(prior, pv)) and B["c"] > vB:
                    tp = round(B["h"] + 0.01, 2)
                    if b["h"] >= tp and all(x["h"] < tp for x in earlier):
                        sig = ("VWAP reclaim", tp, round(min(B["l"], prior[-1]["l"]) - 0.01, 2))
        if sig is None:
            continue
        setup, tp, stp = sig
        why = None
        if in_blackout(session, t):
            why = "data-release blackout"
        elif filt.get("spy_below_vwap") and spy:
            k = spyi.get(t)
            if k:
                if short and not spy[k - 1]["vw"] > spy[k - 1]["c"]:
                    why = "SPY above VWAP"
                if (not short) and not spy[k - 1]["c"] > spy[k - 1]["vw"]:
                    why = "SPY below VWAP"
        if why is None and filt.get("below_own_vwap"):
            if short and not bars[i - 1]["c"] < bars[i - 1]["vw"]:
                why = "not below own VWAP"
            if (not short) and not bars[i - 1]["c"] > bars[i - 1]["vw"]:
                why = "not above own VWAP"
        if why is None and short and r201 is not None and min(x["l"] for x in bars[:i + 1]) <= r201:
            why = f"Rule 201 (traded at/below {r201})"
        entry = min(tp, b["o"]) if short else max(tp, b["o"])
        if why is None and ((short and stp <= entry) or ((not short) and stp >= entry)):
            why = "gap through stop at entry"
        if why is None and abs(stp - entry) / entry > 0.025:
            why = "stop wider than 2.5% of entry"
        if why:
            blocked.append(dict(time=t.strftime("%H:%M"), setup=setup, trigger=tp, stop=stp, reason=why))
            continue
        risk = abs(entry - stp)
        target = cand.get("target")
        if target is None:
            tr = cand.get("target_r") or 2.0
            target = entry - tr * risk if short else entry + tr * risk
        res = base_result(cand)
        res.update(mode="derived", setup_fired=setup, trigger_price=tp, trigger_time=t.strftime("%H:%M"),
                   minutes_to_trigger=tmin(t) - tmin(start), open=op,
                   opening_range=dict(low=orl, high=orh, width_pct=round(or_w * 100, 2), orb_valid=orb_ok))
        if blocked:
            res["blocked_signals"] = blocked
        return finish(res, bars, i, entry, stp, target, side, end, cand)
    r = empty_result(cand, "not_triggered", "no valid ORB/VWAP signal in the window")
    r.update(open=op, mode="derived", opening_range=dict(low=orl, high=orh, width_pct=round(or_w * 100, 2), orb_valid=orb_ok))
    if blocked:
        r["blocked_signals"] = blocked
    return r


def _grade_on_feed(cand, session, bars, yv, feed):
    derived = cand.get("setup_rule") in ("orb", "vwap_rejection", "orb_then_vwap")
    if derived:
        bars, used_y = with_vwap(bars, yv)
        spy = None
        if (cand.get("filters") or {}).get("spy_below_vwap"):
            sb, _ssrc, syv = get_bars("SPY", session, feed)
            if sb:
                spy, _ = with_vwap(sb, syv)
        res = grade_derived(cand, bars, session, spy, None)
        res["vwap_volume"] = "yahoo" if used_y else "same as bars"
    else:
        res = grade_fixed(cand, bars, session)
        res.setdefault("mode", "fixed")
    return res


def grade_candidate(cand, session):
    sym = cand["ticker"]
    side = cand.get("side")
    if side not in ("long", "short"):
        return empty_result(cand, "invalid", "side must be long or short"), "none"
    sip_bars, sip_source, sip_yv = get_bars(sym, session, "sip")
    iex_bars, _iex_source, iex_yv = get_bars(sym, session, "iex")
    if not sip_bars or not iex_bars:
        missing = [name for name, series in (("sip", sip_bars), ("iex", iex_bars)) if not series]
        print(redact(f"error: {sym} {session}: missing {' and '.join(missing)} bars; no grade"), file=sys.stderr)
        return empty_result(cand, "no_data", "no bars from Alpaca SIP and IEX"), "none"
    res = _grade_on_feed(cand, session, sip_bars, sip_yv, "sip")
    iex_res = _grade_on_feed(cand, session, iex_bars, iex_yv, "iex")
    res["source"] = sip_source
    res["iex"] = dict(triggered=bool(iex_res.get("triggered")), r_gross=iex_res.get("r"), r_net=iex_res.get("r_net"))
    return res, sip_source


# ---------------------------------------------------------------- summary
def agg(rows):
    trig = [r for r in rows if r.get("triggered") and r.get("r") is not None]
    rs = [r["r"] for r in trig]
    nets = [r["r_net"] for r in trig if r.get("r_net") is not None]
    mfe = [r["mfe_r"] for r in trig if r.get("mfe_r") is not None]
    mae = [r["mae_r"] for r in trig if r.get("mae_r") is not None]
    out = dict(count=len(rows), triggered=sum(1 for r in rows if r.get("triggered")),
               graded=len(trig),
               trigger_rate=round(sum(1 for r in rows if r.get("triggered")) / len(rows), 3) if rows else None,
               wins=sum(1 for x in rs if x > 0), losses=sum(1 for x in rs if x < 0), scratches=sum(1 for x in rs if x == 0),
               total_r=round(sum(rs), 3), avg_r=round(sum(rs) / len(rs), 3) if rs else None,
               total_r_net=round(sum(nets), 3),
               avg_mfe_r=round(sum(mfe) / len(mfe), 3) if mfe else None,
               avg_mae_r=round(sum(mae) / len(mae), 3) if mae else None)
    # Headline r / r_net are the managed path when breakeven_at_r was set.
    # raw is the same trade with the stop left at the initial stop.
    raw_r = [r["raw"]["r"] for r in trig if isinstance(r.get("raw"), dict) and r["raw"].get("r") is not None]
    raw_net = [r["raw"]["r_net"] for r in trig if isinstance(r.get("raw"), dict) and r["raw"].get("r_net") is not None]
    if raw_r:
        out["total_r_raw"] = round(sum(raw_r), 3)
    if raw_net:
        out["total_r_raw_net"] = round(sum(raw_net), 3)
    return out


def _iex_row(row):
    """Shape an IEX sensitivity block like a primary row so agg() can total it."""
    block = row.get("iex")
    if not isinstance(block, dict):
        return None
    return dict(ticker=row.get("ticker"), side=row.get("side"), setup=row.get("setup"),
                pick=bool(row.get("pick")), setup_family=row.get("setup_family"),
                triggered=bool(block.get("triggered")), r=block.get("r_gross"), r_net=block.get("r_net"),
                mfe_r=None, mae_r=None)


def build_summary(out_dir):
    days = {}
    for p in sorted(glob.glob(os.path.join(out_dir, "*.json"))):
        n = os.path.basename(p)[:-5]
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", n):
            continue
        try:
            days[n] = json.load(open(p))
        except Exception:
            pass
    rows = []
    for s, d in days.items():
        for r in d.get("results", []):
            rows.append(r)
    by_setup, by_side = {}, {}
    for r in rows:
        by_setup.setdefault(r.get("setup_family") or r.get("setup") or "?", []).append(r)
        by_side.setdefault(r.get("side") or "?", []).append(r)
    iex_rows, iex_by_setup, iex_by_side, iex_per_session = [], {}, {}, {}
    for s, d in days.items():
        day_iex = []
        for r in d.get("results", []):
            shaped = _iex_row(r)
            if shaped is None:
                continue
            iex_rows.append(shaped)
            day_iex.append(shaped)
            iex_by_setup.setdefault(shaped.get("setup_family") or shaped.get("setup") or "?", []).append(shaped)
            iex_by_side.setdefault(shaped.get("side") or "?", []).append(shaped)
        if day_iex:
            iex_per_session[s] = day_iex
    return dict(updated_at=now_et().isoformat(timespec="seconds"),
                feed=GRADE_FEED, sensitivity_feed=SENSITIVITY_FEED,
                sessions=sorted(days),
                overall=agg(rows), picks=agg([r for r in rows if r.get("pick")]),
                non_picks=agg([r for r in rows if not r.get("pick")]),
                by_setup={k: agg(v) for k, v in sorted(by_setup.items())},
                by_side={k: agg(v) for k, v in sorted(by_side.items())},
                per_session={s: agg(d.get("results", [])) for s, d in sorted(days.items())},
                iex_sensitivity=dict(overall=agg(iex_rows),
                                     picks=agg([r for r in iex_rows if r.get("pick")]),
                                     non_picks=agg([r for r in iex_rows if not r.get("pick")]),
                                     by_setup={k: agg(v) for k, v in sorted(iex_by_setup.items())},
                                     by_side={k: agg(v) for k, v in sorted(iex_by_side.items())},
                                     per_session={s: agg(v) for s, v in sorted(iex_per_session.items())}))


def grade_session(session, obj, src_path, out_dir):
    results, sources = [], set()
    for cand in obj.get("candidates", []):
        res, source = grade_candidate(cand, session)
        results.append(res)
        sources.add(source)
    out = dict(session=session, feed=GRADE_FEED, graded_at=now_et().isoformat(timespec="seconds"),
               ideas_file=os.path.basename(src_path), source=sorted(sources)[0] if len(sources) == 1 else sorted(sources),
               results=results)
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, f"{session}.json"), "w") as f:
        json.dump(out, f, indent=2)
        f.write("\n")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--date", help="session date YYYY-MM-DD (default: today ET)")
    ap.add_argument("--ideas-dir", default=os.path.join(ROOT, "stocks", "day-trade", "ideas"))
    ap.add_argument("--out-dir", default=os.path.join(ROOT, "stocks", "day-trade", "grades"))
    ap.add_argument("--all", action="store_true", help="grade every ideas session that has no grade file yet")
    ap.add_argument("--regrade", action="store_true", help="with --all, also regrade sessions that already have a grade")
    a = ap.parse_args()
    now = now_et()
    sessions = load_sessions(a.ideas_dir)
    os.makedirs(a.out_dir, exist_ok=True)
    if a.all:
        todo = [s for s in sorted(sessions) if a.regrade or not os.path.exists(os.path.join(a.out_dir, f"{s}.json"))]
    else:
        d = a.date or now.date().isoformat()
        todo = [d]
    for s in todo:
        if s not in sessions:
            print(f"{s}: no candidates found in {a.ideas_dir}")
            continue
        ok, why = session_closed(s, now)
        if not ok:
            print(f"{s}: skipped ({why})")
            continue
        obj, p = sessions[s]
        out = grade_session(s, obj, p, a.out_dir)
        for r in out["results"]:
            print(f"{s} {r['ticker']:5s} {r['status']:13s} R={r['r']} MFE={r['mfe_r']} MAE={r['mae_r']} src={r.get('source')}")
        if not out["results"]:
            print(f"{s}: no candidates")
    summ = build_summary(a.out_dir)
    with open(os.path.join(a.out_dir, "summary.json"), "w") as f:
        json.dump(summ, f, indent=2)
        f.write("\n")
    print("summary:", json.dumps(summ["overall"]))


if __name__ == "__main__":
    main()
