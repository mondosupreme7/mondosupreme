#!/usr/bin/env python3
"""Phase 1 (Dev 2016-2020): Alpaca SIP daily bars + candidate scan + EDGAR dilution filter.
Paper-only research. 1 light process, full on-disk checkpoints.
"""
import os, sys, json, time, csv, re, gzip, math, pickle
import urllib.request, urllib.parse, urllib.error
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

ET = ZoneInfo("America/New_York")
UTC = ZoneInfo("UTC")

BASE = "/workspace/catalyst-gap-dilution"
CACHE = f"{BASE}/cache"
SPLIT_DIR = f"{CACHE}/dev_bars_split"
RAW_DIR = f"{CACHE}/dev_bars_raw"
EDGAR_DIR = f"{CACHE}/edgar"
OLD_EDGAR = "/workspace/catalyst-study/work/edgar"
for d in (SPLIT_DIR, RAW_DIR, f"{EDGAR_DIR}/sub", f"{EDGAR_DIR}/shares"):
    os.makedirs(d, exist_ok=True)

ALPACA_H = {
    "APCA-API-KEY-ID": os.environ["ALPACA_API_KEY_ID"],
    "APCA-API-SECRET-KEY": os.environ["ALPACA_API_SECRET_KEY"],
}
SEC_H = {
    "User-Agent": "mondosupreme paper-trading research bot research@mondosupreme.com",
    "Accept-Encoding": "gzip",
}

def log(msg):
    ts = datetime.now(ET).strftime("%H:%M:%S ET")
    print(f"[{ts}] {msg}", flush=True)

def update_status(stage, detail):
    ts = datetime.now(ET).strftime("%Y-%m-%d %H:%M:%S ET")
    with open(f"{BASE}/STATUS.md", "w") as f:
        f.write(f"# Catalyst Gap-Up Dilution Study Status\n\n- Updated: {ts}\n- Stage: {stage}\n- Detail: {detail}\n")

_last_alpaca = [0.0]
def alpaca_get(url, min_gap=0.35, tries=6):
    for a in range(tries):
        w = _last_alpaca[0] + min_gap - time.time()
        if w > 0:
            time.sleep(w)
        _last_alpaca[0] = time.time()
        try:
            req = urllib.request.Request(url, headers=ALPACA_H)
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(5 + 5 * a)
            elif e.code == 400:
                log(f"HTTP 400 on {url[:120]}")
                return None
            else:
                time.sleep(3 + 4 * a)
        except Exception as e:
            log(f"Alpaca err ({a}): {e}")
            time.sleep(3 + 4 * a)
    raise RuntimeError(f"Failed Alpaca GET after {tries} tries: {url[:120]}")

_last_sec = [0.0]
def sec_get(url, tries=5):
    for a in range(tries):
        w = _last_sec[0] + 0.14 - time.time()
        if w > 0:
            time.sleep(w)
        _last_sec[0] = time.time()
        try:
            req = urllib.request.Request(url, headers=SEC_H)
            with urllib.request.urlopen(req, timeout=60) as r:
                b = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    b = gzip.decompress(b)
                return b
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            time.sleep(3 + 5 * a)
        except Exception:
            time.sleep(3 + 5 * a)
    return None

def sec_cached(rel_path, url):
    p = f"{EDGAR_DIR}/{rel_path}"
    if os.path.exists(p):
        return open(p, "rb").read()
    old_p = f"{OLD_EDGAR}/{rel_path}"
    if os.path.exists(old_p):
        b = open(old_p, "rb").read()
        open(p, "wb").write(b)
        return b
    b = sec_get(url)
    if b is not None:
        open(p, "wb").write(b)
    return b

def fetch_bars_batch(syms, start, end, adjustment, feed="sip"):
    out = {}
    tok = None
    while True:
        p = dict(symbols=",".join(syms), timeframe="1Day", start=start, end=end,
                 limit=10000, feed=feed, adjustment=adjustment)
        if tok:
            p["page_token"] = tok
        data = alpaca_get("https://data.alpaca.markets/v2/stocks/bars?" + urllib.parse.urlencode(p))
        if data is None:
            # Fallback: split batch if bad symbol
            if len(syms) == 1:
                return out
            mid = len(syms) // 2
            a = fetch_bars_batch(syms[:mid], start, end, adjustment, feed)
            b = fetch_bars_batch(syms[mid:], start, end, adjustment, feed)
            a.update(b)
            return a
        for s, bars in (data.get("bars") or {}).items():
            out.setdefault(s, []).extend(bars)
        tok = data.get("next_page_token")
        if not tok:
            break
    return out

def step1a_fetch_split_bars():
    # SPY benchmark (adjustment=all)
    spy_path = f"{CACHE}/spy_dev_all.pkl"
    if not os.path.exists(spy_path):
        log("Fetching SPY daily bars (SIP, adjustment=all)...")
        spy_raw = fetch_bars_batch(["SPY"], "2015-11-01T00:00:00Z", "2021-02-15T00:00:00Z", "all")
        df = pd.DataFrame(spy_raw["SPY"])
        df["date"] = pd.to_datetime(df["t"]).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
        df = df.set_index("date")[["o", "h", "l", "c", "v"]].astype(float)
        df.to_pickle(spy_path)
        log(f"Saved SPY dev bars: {len(df)} rows")

    uni = json.load(open(f"{CACHE}/universe.json"))
    syms = [u["symbol"] for u in uni]
    bs = 100
    nb = (len(syms) + bs - 1) // bs
    log(f"Step 1A: {len(syms)} symbols in {nb} batches (SIP split-adjusted, 2015-11-15..2021-02-05)")
    for i in range(nb):
        out_p = f"{SPLIT_DIR}/batch_{i:03d}.pkl"
        if os.path.exists(out_p):
            continue
        chunk = syms[i*bs:(i+1)*bs]
        bars = fetch_bars_batch(chunk, "2015-11-15T00:00:00Z", "2021-02-05T00:00:00Z", "split")
        with open(out_p, "wb") as f:
            pickle.dump(bars, f)
        if (i + 1) % 10 == 0 or i == nb - 1:
            log(f"  split batch {i+1}/{nb} done (got {len(bars)} syms)")
            update_status("Step 1A: Dev SIP Split Daily Bars", f"{i+1}/{nb} batches")

def step1b_scan_candidates():
    out_p = f"{CACHE}/dev_pre_price_candidates.csv"
    if os.path.exists(out_p):
        df = pd.read_csv(out_p)
        log(f"Step 1B already done: {len(df)} pre-price candidates across {df['symbol'].nunique()} symbols")
        return df

    log("Step 1B: Scanning split-adjusted daily bars for Section 2 gap-up events (2016-01-01..2020-12-31)...")
    rows = []
    batch_files = sorted(f for f in os.listdir(SPLIT_DIR) if f.endswith(".pkl"))
    for bf in batch_files:
        bars_dict = pickle.load(open(f"{SPLIT_DIR}/{bf}", "rb"))
        for sym, blist in bars_dict.items():
            if len(blist) < 22:
                continue
            df = pd.DataFrame(blist)
            df["date"] = pd.to_datetime(df["t"]).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
            df = df.sort_values("date").drop_duplicates("date").reset_index(drop=True)
            o = df["o"].astype(float).values
            h = df["h"].astype(float).values
            l = df["l"].astype(float).values
            c = df["c"].astype(float).values
            v = df["v"].astype(float).values
            dates = df["date"].values

            # 20-day prior mean volume (strictly prior 20 sessions)
            # Use cumulative sum for speed
            csum = np.concatenate([[0.0], np.cumsum(v)])
            for idx in range(20, len(df)):
                dt = dates[idx]
                if dt < "2016-01-01" or dt > "2020-12-31":
                    continue
                pc = c[idx - 1]
                if pc <= 0:
                    continue
                mean20_v = (csum[idx] - csum[idx - 20]) / 20.0
                if mean20_v <= 0:
                    continue
                gap = o[idx] / pc - 1.0
                if gap < 0.04:
                    continue
                rvol = v[idx] / mean20_v
                if rvol < 2.0:
                    continue
                hold = c[idx] / pc - 1.0
                if hold < 0.02:
                    continue
                entry = c[idx]
                stop = l[idx]
                if entry <= 0 or stop >= entry:
                    continue
                risk_pct = (entry - stop) / entry
                if risk_pct < 0.005 or risk_pct > 0.10:
                    continue

                # Precompute exit for H=8 and H=20 on split-adjusted bars
                res_h = {}
                for H in (8, 20):
                    exit_px = None
                    exit_dt = None
                    exit_reason = None
                    end_i = min(idx + H, len(df) - 1)
                    if end_i == idx:
                        exit_px = entry
                        exit_dt = dt
                        exit_reason = "no_next_bar"
                    else:
                        for j in range(idx + 1, end_i + 1):
                            if o[j] <= stop:
                                exit_px = o[j]
                                exit_dt = dates[j]
                                exit_reason = "stop_gap"
                                break
                            if l[j] <= stop:
                                exit_px = stop
                                exit_dt = dates[j]
                                exit_reason = "stop"
                                break
                            if j == end_i:
                                exit_px = c[j]
                                exit_dt = dates[j]
                                exit_reason = "time" if (j - idx) == H else "delist_last"
                                break
                    res_h[H] = (exit_px, exit_dt, exit_reason)

                rows.append({
                    "symbol": sym, "date": dt, "prev_date": dates[idx - 1],
                    "prior_close_split": pc, "open_split": o[idx], "high_split": h[idx],
                    "low_split": l[idx], "close_split": c[idx], "vol_split": v[idx],
                    "gap": gap, "rvol": rvol, "hold": hold, "risk_pct": risk_pct,
                    "exit8_px": res_h[8][0], "exit8_date": res_h[8][1], "exit8_reason": res_h[8][2],
                    "exit20_px": res_h[20][0], "exit20_date": res_h[20][1], "exit20_reason": res_h[20][2],
                })
    cdf = pd.DataFrame(rows)
    cdf.to_csv(out_p, index=False)
    log(f"Step 1B done: {len(cdf)} pre-price candidates across {cdf['symbol'].nunique()} unique symbols")
    update_status("Step 1B: Candidate Scan Done", f"{len(cdf)} pre-price candidates, {cdf['symbol'].nunique()} syms")
    return cdf

def step1c_fetch_raw_and_filter_price(cdf):
    out_p = f"{CACHE}/dev_unfiltered_events.csv"
    if os.path.exists(out_p):
        df = pd.read_csv(out_p)
        log(f"Step 1C already done: {len(df)} unfiltered events (raw prior_close > $5) across {df['symbol'].nunique()} syms")
        return df

    syms = sorted(cdf["symbol"].unique())
    bs = 100
    nb = (len(syms) + bs - 1) // bs
    log(f"Step 1C: Fetching SIP raw daily bars (2014-06-01..2021-01-15) for {len(syms)} candidate symbols in {nb} batches...")
    for i in range(nb):
        p = f"{RAW_DIR}/batch_{i:03d}.pkl"
        if os.path.exists(p):
            continue
        chunk = syms[i*bs:(i+1)*bs]
        bars = fetch_bars_batch(chunk, "2014-06-01T00:00:00Z", "2021-01-15T00:00:00Z", "raw")
        with open(p, "wb") as f:
            pickle.dump(bars, f)
        if (i + 1) % 5 == 0 or i == nb - 1:
            log(f"  raw batch {i+1}/{nb} done")
            update_status("Step 1C: Dev SIP Raw Daily Bars", f"{i+1}/{nb} batches")

    # Build lookup (sym, date) -> raw close
    raw_close = {}
    for i in range(nb):
        d = pickle.load(open(f"{RAW_DIR}/batch_{i:03d}.pkl", "rb"))
        for s, blist in d.items():
            m = {}
            for b in blist:
                dt = b["t"][:10]
                m[dt] = float(b["c"])
            raw_close[s] = m

    # Also save raw_close lookup for split-factor computation in EDGAR step
    with open(f"{CACHE}/dev_raw_close_map.pkl", "wb") as f:
        pickle.dump(raw_close, f)

    raw_pcs = []
    for r in cdf.itertuples(index=False):
        rc = raw_close.get(r.symbol, {}).get(r.prev_date, np.nan)
        raw_pcs.append(rc)
    cdf = cdf.copy()
    cdf["prior_close_raw"] = raw_pcs
    # Strict filter: prior_close_raw > 5.0
    kept = cdf[cdf["prior_close_raw"] > 5.0].reset_index(drop=True)
    kept.to_csv(out_p, index=False)
    log(f"Step 1C done: {len(kept)}/{len(cdf)} pass raw prior_close > $5 across {kept['symbol'].nunique()} symbols")
    update_status("Step 1C: Unfiltered Gap Events Built", f"{len(kept)} events, {kept['symbol'].nunique()} syms")
    return kept

DIL_FORM_RE = re.compile(r"^(S-1|S-3|F-3|424B[0-9A-Z]*)(/A|ASR)?$", re.I)

def parse_acc_dt(s):
    if not s:
        return None
    try:
        # Format like 2020-05-04T16:15:23.000Z
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.astimezone(ET)
    except Exception:
        return None

def step1d_edgar_dilution(events_df):
    out_p = f"{CACHE}/dev_edgar_flags.csv"
    if os.path.exists(out_p):
        df = pd.read_csv(out_p)
        log(f"Step 1D already done: {len(df)} rows")
        return df

    log("Step 1D: Fetching SEC EDGAR submissions & XBRL shares for candidate symbols...")
    tick_b = sec_cached("company_tickers.json", "https://www.sec.gov/files/company_tickers.json")
    tick = json.loads(tick_b)
    cik_map = {}
    for v in tick.values():
        t = v["ticker"].upper()
        cik_map.setdefault(t, int(v["cik_str"]))
        cik_map.setdefault(t.replace("-", ""), int(v["cik_str"]))

    # Also load company_tickers_exchange.json for extra coverage
    ex_b = sec_cached("company_tickers_exchange.json", "https://www.sec.gov/files/company_tickers_exchange.json")
    if ex_b:
        ex_j = json.loads(ex_b)
        for row in ex_j.get("data", []):
            # [cik, name, ticker, exchange]
            if len(row) >= 3 and row[2]:
                cik_map.setdefault(str(row[2]).upper(), int(row[0]))

    syms = sorted(events_df["symbol"].unique())
    sym_cik = {s: cik_map.get(s) for s in syms if cik_map.get(s)}
    log(f"EDGAR CIK mapped: {len(sym_cik)}/{len(syms)} symbols ({100*len(sym_cik)/max(1,len(syms)):.1f}%)")

    # Fetch submissions + historical archive files covering 2015-01-01..2020-12-31 + shares concept
    done_ciks = set()
    for idx, (s, c) in enumerate(sym_cik.items()):
        if c in done_ciks:
            continue
        done_ciks.add(c)
        b = sec_cached(f"sub/{c}.json", f"https://data.sec.gov/submissions/CIK{c:010d}.json")
        if b:
            try:
                j = json.loads(b)
                for f in j.get("filings", {}).get("files", []):
                    # Need filings up to 2020-12-31 and back to 2014-01-01
                    if f.get("filingTo", "") >= "2014-01-01" and f.get("filingFrom", "") <= "2021-01-01":
                        sec_cached(f"sub/{f['name']}", f"https://data.sec.gov/submissions/{f['name']}")
            except Exception:
                pass
        sec_cached(f"shares/{c}.json", f"https://data.sec.gov/api/xbrl/companyconcept/CIK{c:010d}/dei/EntityCommonStockSharesOutstanding.json")
        if (idx + 1) % 100 == 0 or idx == len(sym_cik) - 1:
            log(f"  EDGAR fetched {idx+1}/{len(sym_cik)} symbols")
            update_status("Step 1D: EDGAR Submissions & Shares", f"{idx+1}/{len(sym_cik)} syms")

    # Load split-factor maps: sf(d) = raw_close(d) / split_close(d)
    raw_close = pickle.load(open(f"{CACHE}/dev_raw_close_map.pkl", "rb"))
    split_close = {}
    for bf in sorted(f for f in os.listdir(SPLIT_DIR) if f.endswith(".pkl")):
        d = pickle.load(open(f"{SPLIT_DIR}/{bf}", "rb"))
        for s, blist in d.items():
            if s in sym_cik:
                m = {}
                for b in blist:
                    dt = b["t"][:10]
                    m[dt] = float(b["c"])
                split_close[s] = m

    def get_sf(sym, target_date):
        rm = raw_close.get(sym)
        sm = split_close.get(sym)
        if not rm or not sm:
            return None
        # Find nearest common date <= target_date (or closest available)
        common = sorted(k for k in sm.keys() if k in rm and sm[k] > 0 and rm[k] > 0)
        if not common:
            return None
        # binary search for <= target_date
        lo, hi = 0, len(common) - 1
        best = common[0]
        while lo <= hi:
            mid = (lo + hi) // 2
            if common[mid] <= target_date:
                best = common[mid]
                lo = mid + 1
            else:
                hi = mid - 1
        return rm[best] / sm[best]

    # Parse per-CIK filings and shares once
    cik_dil_filings = {}  # cik -> list of (acc_dt_ET, form)
    cik_acc_map = {}      # cik -> {accn: acc_dt_ET}
    cik_shares = {}       # cik -> list of (acc_dt_ET, end_date, val)
    cik_8k_202 = {}       # cik -> list of acc_dt_ET for 8-K item 2.02 (for P2!)

    for c in done_ciks:
        p = f"{EDGAR_DIR}/sub/{c}.json"
        if not os.path.exists(p):
            continue
        j = json.loads(open(p).read())
        blocks = [j.get("filings", {}).get("recent", {})]
        for f in j.get("filings", {}).get("files", []):
            fp = f"{EDGAR_DIR}/sub/{f['name']}"
            if os.path.exists(fp):
                try:
                    blocks.append(json.loads(open(fp).read()))
                except Exception:
                    pass
        dils = []
        amap = {}
        k202 = []
        for b in blocks:
            accs = b.get("accessionNumber") or []
            forms = b.get("form") or []
            adts = b.get("acceptanceDateTime") or []
            items_list = b.get("items") or []
            for i in range(len(accs)):
                adt = parse_acc_dt(adts[i]) if i < len(adts) else None
                if adt is None:
                    continue
                amap[accs[i]] = adt
                fm = (forms[i] if i < len(forms) else "") or ""
                if DIL_FORM_RE.match(fm.strip()):
                    dils.append((adt, fm.strip()))
                if fm in ("8-K", "8-K/A") and i < len(items_list):
                    its = items_list[i]
                    if isinstance(its, list) and "2.02" in its:
                        k202.append(adt)
                    elif isinstance(its, str) and "2.02" in its:
                        k202.append(adt)
        cik_dil_filings[c] = dils
        cik_acc_map[c] = amap
        cik_8k_202[c] = k202

        sp = f"{EDGAR_DIR}/shares/{c}.json"
        sh_list = []
        if os.path.exists(sp):
            try:
                sj = json.loads(open(sp).read())
                for unit_vals in (sj.get("units") or {}).values():
                    for x in unit_vals:
                        val = x.get("val")
                        if val is None or val <= 0:
                            continue
                        accn = x.get("accn")
                        adt = amap.get(accn)
                        if adt is None:
                            filed = x.get("filed")
                            if filed:
                                # Conservative: assume accepted at 16:00 ET on filed date so it only counts on strictly later days
                                adt = datetime.fromisoformat(filed + "T16:00:00").replace(tzinfo=ET)
                        if adt is not None:
                            sh_list.append((adt, x.get("end") or x.get("filed") or "", float(val)))
            except Exception:
                pass
        sh_list.sort(key=lambda x: (x[0], x[1]))
        cik_shares[c] = sh_list

    # Evaluate each event
    out_rows = []
    for r in events_df.itertuples(index=False):
        s = r.symbol
        dt = r.date
        prev_dt = r.prev_date
        c = sym_cik.get(s)
        cutoff = datetime.fromisoformat(dt + "T16:00:00").replace(tzinfo=ET)
        lo_30d = cutoff - timedelta(days=30)
        lo_12m = cutoff - timedelta(days=365)
        lo_8k = datetime.fromisoformat(prev_dt + "T16:00:00").replace(tzinfo=ET)

        has_cik = c is not None
        dil_30d = False
        dil_30d_forms = ""
        dil_shares = False
        shares_chg = np.nan
        is_earnings_8k = False

        if has_cik:
            matched_forms = [fm for adt, fm in cik_dil_filings.get(c, []) if lo_30d <= adt < cutoff]
            if matched_forms:
                dil_30d = True
                dil_30d_forms = ";".join(sorted(set(matched_forms)))

            # Shares outstanding 12m change, split-adjusted
            shs = cik_shares.get(c, [])
            before_entry = [x for x in shs if x[0] < cutoff]
            before_12m = [x for x in shs if x[0] <= lo_12m]
            if before_entry and before_12m:
                _, end_now, val_now = before_entry[-1]
                _, end_old, val_old = before_12m[-1]
                if val_old > 0:
                    sf_now = get_sf(s, end_now)
                    sf_old = get_sf(s, end_old)
                    if sf_now and sf_old and sf_now > 0:
                        # 1 old share = (sf_old / sf_now) new shares
                        val_old_adj = val_old * (sf_old / sf_now)
                    else:
                        val_old_adj = val_old
                    shares_chg = val_now / val_old_adj - 1.0
                    if shares_chg > 0.10:
                        dil_shares = True

            # P2 earnings 8-K Item 2.02 accepted between prev close 16:00 ET and entry close 16:00 ET
            for adt in cik_8k_202.get(c, []):
                if lo_8k <= adt < cutoff:
                    is_earnings_8k = True
                    break

        out_rows.append({
            "symbol": s, "date": dt, "has_cik": has_cik, "cik": c or "",
            "dil_30d": dil_30d, "dil_30d_forms": dil_30d_forms,
            "dil_shares": dil_shares, "shares_chg_12m": shares_chg,
            "dil_flag": bool(dil_30d or dil_shares),
            "is_earnings_8k": is_earnings_8k,
        })

    edf = pd.DataFrame(out_rows)
    edf.to_csv(out_p, index=False)
    log(f"Step 1D done: has_cik={edf['has_cik'].sum()}/{len(edf)}, dil_30d={edf['dil_30d'].sum()}, dil_shares={edf['dil_shares'].sum()}, dil_flag={edf['dil_flag'].sum()}, earnings_8k={edf['is_earnings_8k'].sum()}")
    update_status("Step 1D: EDGAR Dilution Done", f"{len(edf)} events, {edf['dil_flag'].sum()} flagged")
    return edf

if __name__ == "__main__":
    update_status("Step 1A: Starting", "Fetching dev SIP split daily bars")
    step1a_fetch_split_bars()
    cdf = step1b_scan_candidates()
    ev = step1c_fetch_raw_and_filter_price(cdf)
    step1d_edgar_dilution(ev)
    log("PHASE 1A-1D COMPLETE.")
    update_status("Phase 1A-1D Complete", f"{len(ev)} unfiltered dev events ready for SIP quote pull")
