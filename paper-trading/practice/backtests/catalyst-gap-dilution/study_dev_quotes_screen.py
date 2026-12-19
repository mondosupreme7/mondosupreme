#!/usr/bin/env python3
"""Phase 1E-1F (Dev 2016-2020): Alpaca SIP NBBO 15:59 ET quotes + MDE lock + Post-Publication Screen.
Paper-only research. 1 light process, full on-disk checkpoints.
"""
import os, sys, json, time, math, pickle
import urllib.request, urllib.parse, urllib.error
from datetime import datetime
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
from scipy.stats import norm, skew, kurtosis

ET = ZoneInfo("America/New_York")
UTC = ZoneInfo("UTC")

BASE = "/workspace/catalyst-gap-dilution"
CACHE = f"{BASE}/cache"
SPLIT_DIR = f"{CACHE}/dev_bars_split"
QUOTES_PATH = f"{CACHE}/dev_sip_quotes.jsonl"

ALPACA_H = {
    "APCA-API-KEY-ID": os.environ["ALPACA_API_KEY_ID"],
    "APCA-API-SECRET-KEY": os.environ["ALPACA_API_SECRET_KEY"],
}

def log(msg):
    ts = datetime.now(ET).strftime("%H:%M:%S ET")
    print(f"[{ts}] {msg}", flush=True)

def update_status(stage, detail):
    ts = datetime.now(ET).strftime("%Y-%m-%d %H:%M:%S ET")
    with open(f"{BASE}/STATUS.md", "w") as f:
        f.write(f"# Catalyst Gap-Up Dilution Study Status\n\n- Updated: {ts}\n- Stage: {stage}\n- Detail: {detail}\n")

_last_alpaca = [0.0]
def alpaca_get(url, min_gap=0.33, tries=6):
    for a in range(tries):
        w = _last_alpaca[0] + min_gap - time.time()
        if w > 0:
            time.sleep(w)
        _last_alpaca[0] = time.time()
        try:
            req = urllib.request.Request(url, headers=ALPACA_H)
            with urllib.request.urlopen(req, timeout=45) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(5 + 5 * a)
            elif e.code == 400:
                return None
            else:
                time.sleep(2 + 4 * a)
        except Exception as e:
            time.sleep(2 + 4 * a)
    return None

def fetch_sip_quote_1559(sym, date_str):
    # Convert 09:30:00 ET and 15:59:00 ET to UTC ISO
    t_start = datetime.fromisoformat(date_str + "T09:30:00").replace(tzinfo=ET).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    t_end = datetime.fromisoformat(date_str + "T15:59:00").replace(tzinfo=ET).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    p = urllib.parse.urlencode(dict(symbols=sym, start=t_start, end=t_end, feed="sip", limit=15, sort="desc"))
    data = alpaca_get("https://data.alpaca.markets/v2/stocks/quotes?" + p)
    if not data:
        return {"symbol": sym, "date": date_str, "status": "err", "bp": None, "ap": None, "spread": None, "t": None}
    qs = (data.get("quotes") or {}).get(sym) or []
    for q in qs:
        bp = q.get("bp") or 0.0
        ap = q.get("ap") or 0.0
        if bp > 0 and ap > 0 and ap >= bp:
            mid = 0.5 * (ap + bp)
            sp = (ap - bp) / mid
            return {"symbol": sym, "date": date_str, "status": "ok", "bp": bp, "ap": ap, "spread": sp, "t": q.get("t")}
    return {"symbol": sym, "date": date_str, "status": "no_valid_quote", "bp": None, "ap": None, "spread": None, "t": None}

def step_quotes(ev, edf):
    m = ev.merge(edf, on=["symbol", "date"], how="left")
    # Pull SIP quotes for all events where dil_flag == False (required for P0)
    need_df = m[m["dil_flag"] == False][["symbol", "date"]].drop_duplicates().reset_index(drop=True)
    have = {}
    if os.path.exists(QUOTES_PATH):
        with open(QUOTES_PATH) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                have[(rec["symbol"], rec["date"])] = rec

    todo = [(r.symbol, r.date) for r in need_df.itertuples(index=False) if (r.symbol, r.date) not in have]
    log(f"Step 1E: SIP NBBO quotes needed for dil_flag==False: {len(need_df)} total, {len(have)} cached, {len(todo)} remaining")
    update_status("Step 1E: Dev SIP NBBO Quotes", f"{len(have)}/{len(need_df)} cached, {len(todo)} remaining")

    if todo:
        # Pass 1: group by date, query chunks of 8 symbols in [15:58:45, 15:59:00] ET with sort=desc
        by_date = {}
        for sym, dt in todo:
            by_date.setdefault(dt, []).append(sym)
        fallback = []
        dates_sorted = sorted(by_date.keys())
        log(f"  Pass 1 (batched 15s window): {len(todo)} events across {len(dates_sorted)} dates")
        with open(QUOTES_PATH, "a") as out_f:
            for di, dt in enumerate(dates_sorted):
                syms_d = by_date[dt]
                t0 = datetime.fromisoformat(dt + "T15:58:45").replace(tzinfo=ET).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
                t1 = datetime.fromisoformat(dt + "T15:59:00").replace(tzinfo=ET).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
                for ci in range(0, len(syms_d), 8):
                    chunk = syms_d[ci:ci+8]
                    p_q = urllib.parse.urlencode(dict(symbols=",".join(chunk), start=t0, end=t1, feed="sip", limit=10000, sort="desc"))
                    data = alpaca_get("https://data.alpaca.markets/v2/stocks/quotes?" + p_q)
                    if not data or data.get("next_page_token"):
                        for sym in chunk:
                            fallback.append((sym, dt))
                        continue
                    qs_map = data.get("quotes") or {}
                    for sym in chunk:
                        arr = qs_map.get(sym) or []
                        found = None
                        for q in arr:
                            bp = q.get("bp") or 0.0
                            ap = q.get("ap") or 0.0
                            if bp > 0 and ap > 0 and ap >= bp:
                                sp = (ap - bp) / (0.5 * (ap + bp))
                                found = {"symbol": sym, "date": dt, "status": "ok", "bp": bp, "ap": ap, "spread": sp, "t": q.get("t")}
                                break
                        if found:
                            out_f.write(json.dumps(found) + "\n")
                            have[(sym, dt)] = found
                        else:
                            fallback.append((sym, dt))
                if (di + 1) % 50 == 0 or di == len(dates_sorted) - 1:
                    out_f.flush()
                    log(f"  Pass 1 date {di+1}/{len(dates_sorted)} | resolved={len(have)}/{len(need_df)}, fallback_q={len(fallback)}")
                    update_status("Step 1E: Dev SIP NBBO Quotes (Pass 1)", f"{di+1}/{len(dates_sorted)} dates, {len(have)}/{len(need_df)} resolved")

            log(f"  Pass 2 (full-day 09:30..15:59 ET fallback): {len(fallback)} events")
            for idx, (sym, dt) in enumerate(fallback):
                rec = fetch_sip_quote_1559(sym, dt)
                out_f.write(json.dumps(rec) + "\n")
                have[(sym, dt)] = rec
                if (idx + 1) % 50 == 0 or idx == len(fallback) - 1:
                    out_f.flush()
                    log(f"  Pass 2 {idx+1}/{len(fallback)} | total={len(have)}/{len(need_df)}")
                    update_status("Step 1E: Dev SIP NBBO Quotes (Pass 2)", f"{idx+1}/{len(fallback)}, total={len(have)}/{len(need_df)}")

    qdf = pd.DataFrame(list(have.values()))
    return m.merge(qdf[["symbol", "date", "status", "bp", "ap", "spread", "t"]].rename(columns={"status": "quote_status", "t": "quote_t"}), on=["symbol", "date"], how="left")

def calc_r(entry, stop, exit_px, cost):
    net_pnl = exit_px * (1.0 - cost) - entry * (1.0 + cost)
    risk = entry - stop
    r = net_pnl / risk
    ret = (exit_px * (1.0 - cost)) / (entry * (1.0 + cost)) - 1.0
    return r, ret

def day_cluster_boot(df, col, n_boot=10000, seed=20261218):
    if len(df) == 0:
        return (np.nan, np.nan, np.nan)
    rng = np.random.default_rng(seed)
    groups = [g[col].values for _, g in df.groupby("date")]
    sums = np.array([g.sum() for g in groups], dtype=float)
    cnts = np.array([len(g) for g in groups], dtype=float)
    nd = len(groups)
    idx = rng.integers(0, nd, size=(n_boot, nd))
    means = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return float(df[col].mean()), float(lo), float(hi)

def diff_cluster_boot(df_all, mask_p0, col, n_boot=10000, seed=20261218):
    if mask_p0.sum() == 0 or len(df_all) == 0:
        return (np.nan, np.nan, np.nan)
    rng = np.random.default_rng(seed)
    dates = sorted(df_all["date"].unique())
    d_idx = {d: i for i, d in enumerate(dates)}
    nd = len(dates)
    all_sum = np.zeros(nd); all_cnt = np.zeros(nd)
    p0_sum = np.zeros(nd); p0_cnt = np.zeros(nd)
    vals = df_all[col].values
    mvals = mask_p0.values
    for i, d in enumerate(df_all["date"].values):
        k = d_idx[d]
        all_sum[k] += vals[i]; all_cnt[k] += 1
        if mvals[i]:
            p0_sum[k] += vals[i]; p0_cnt[k] += 1
    idx = rng.integers(0, nd, size=(n_boot, nd))
    p0_c = p0_cnt[idx].sum(axis=1)
    valid = p0_c > 0
    diffs = (p0_sum[idx][valid].sum(axis=1) / p0_c[valid]) - (all_sum[idx][valid].sum(axis=1) / all_cnt[idx][valid].sum(axis=1))
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    obs = float(df_all.loc[mask_p0, col].mean() - df_all[col].mean())
    return obs, float(lo), float(hi)

def compute_dsr(r_arr, n_trials=3):
    n = len(r_arr)
    if n < 5:
        return np.nan
    sd = np.std(r_arr, ddof=1)
    if sd <= 0:
        return np.nan
    sr = np.mean(r_arr) / sd
    g3 = float(skew(r_arr, bias=False))
    k4 = float(kurtosis(r_arr, fisher=False, bias=False))  # Pearson kurtosis
    se = math.sqrt(max(1e-12, (1.0 - g3 * sr + ((k4 - 1.0) / 4.0) * sr * sr) / (n - 1)))
    if n_trials <= 1:
        sr_star = 0.0
    else:
        euler = 0.5772156649015329
        sr_star = math.sqrt(1.0 / max(1, n - 1)) * ((1.0 - euler) * norm.ppf(1.0 - 1.0 / n_trials) + euler * norm.ppf(1.0 - 1.0 / (n_trials * math.e)))
    return float(norm.cdf((sr - sr_star) / se))

def any_eligible_day_control(p0_df, cost=0.0010, n_draws=1000, seed=20261218):
    """Section 8.5: same names as P0, same entry=close, stop=low, exit=8 sessions or stop,
    same costs, entered on random non-gap eligible days (prior_close_raw > 5, gap < 4%, risk in [0.5%, 10%])."""
    sym_counts = p0_df["symbol"].value_counts().to_dict()
    if not sym_counts:
        return {"ctrl_mean_R": np.nan, "p_value": np.nan, "names_matched": 0}
    raw_close = pickle.load(open(f"{CACHE}/dev_raw_close_map.pkl", "rb"))
    sym_pools = {}
    need_syms = set(sym_counts.keys())
    for bf in sorted(f for f in os.listdir(SPLIT_DIR) if f.endswith(".pkl")):
        d = pickle.load(open(f"{SPLIT_DIR}/{bf}", "rb"))
        for sym in need_syms.intersection(d.keys()):
            blist = d[sym]
            if len(blist) < 22:
                continue
            df = pd.DataFrame(blist)
            df["date"] = pd.to_datetime(df["t"]).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
            df = df.sort_values("date").drop_duplicates("date").reset_index(drop=True)
            o = df["o"].astype(float).values
            l = df["l"].astype(float).values
            c = df["c"].astype(float).values
            dates = df["date"].values
            rm = raw_close.get(sym, {})
            rs = []
            for idx in range(20, len(df)):
                dt = dates[idx]
                if dt < "2016-01-01" or dt > "2020-12-31":
                    continue
                pc_raw = rm.get(dates[idx - 1], 0.0)
                if pc_raw <= 5.0:
                    continue
                pc = c[idx - 1]
                if pc <= 0:
                    continue
                gap = o[idx] / pc - 1.0
                if gap >= 0.04:
                    continue  # non-gap eligible day
                entry = c[idx]; stop = l[idx]
                if entry <= 0 or stop >= entry:
                    continue
                rp = (entry - stop) / entry
                if rp < 0.005 or rp > 0.10:
                    continue
                end_i = min(idx + 8, len(df) - 1)
                if end_i == idx:
                    exit_px = entry
                else:
                    exit_px = c[end_i]
                    for j in range(idx + 1, end_i + 1):
                        if o[j] <= stop:
                            exit_px = o[j]; break
                        if l[j] <= stop:
                            exit_px = stop; break
                r_val, _ = calc_r(entry, stop, exit_px, cost)
                rs.append(r_val)
            if rs:
                sym_pools[sym] = np.array(rs, dtype=float)

    rng = np.random.default_rng(seed)
    p0_mean = float(p0_df["r_010" if abs(cost - 0.0010) < 1e-6 else "r_005"].mean())
    draw_means = np.zeros(n_draws)
    total_k = sum(k for s, k in sym_counts.items() if s in sym_pools)
    for d_i in range(n_draws):
        tot = 0.0
        for s, k in sym_counts.items():
            pool = sym_pools.get(s)
            if pool is None:
                continue
            repl = len(pool) < k
            tot += rng.choice(pool, size=k, replace=repl).sum()
        draw_means[d_i] = tot / max(1, total_k)
    pval = float((1 + np.sum(draw_means >= p0_mean)) / (n_draws + 1))
    return {
        "ctrl_mean_R": float(draw_means.mean()),
        "ctrl_sd_R": float(draw_means.std(ddof=1)),
        "p_value": pval,
        "names_matched": len(sym_pools),
        "names_total": len(sym_counts),
        "trades_matched": int(total_k),
    }

def main():
    ev = pd.read_csv(f"{CACHE}/dev_unfiltered_events.csv")
    edf = pd.read_csv(f"{CACHE}/dev_edgar_flags.csv")
    df = step_quotes(ev, edf)

    # Filter masks (BEFORE computing any returns!)
    m_nodil = (df["dil_flag"] == False)
    m_quote_ok = (df["quote_status"] == "ok")
    m_spread_ok = m_quote_ok & (df["spread"] <= 0.003)
    m_p0 = m_nodil & m_spread_ok

    n_unf = int(len(df))
    n_nodil = int(m_nodil.sum())
    n_quote_ok = int((m_nodil & m_quote_ok).sum())
    n_p0 = int(m_p0.sum())

    # Section 8.3: Lock MDE BEFORE any return is computed!
    mde_p0 = 1.96 * 1.239 * math.sqrt(1.13) / math.sqrt(max(1, n_p0))
    mde_lock = {
        "locked_at_ET": datetime.now(ET).strftime("%Y-%m-%d %H:%M:%S ET"),
        "window": "dev (2016-01-01..2020-12-31)",
        "n_unfiltered": n_unf,
        "n_after_dilution": n_nodil,
        "n_with_valid_sip_quote": n_quote_ok,
        "n_P0": n_p0,
        "MDE_P0_R": round(mde_p0, 6),
        "formula": "1.96 * 1.239 * sqrt(1.13) / sqrt(n_P0)",
    }
    with open(f"{CACHE}/dev_mde_lock.json", "w") as f:
        json.dump(mde_lock, f, indent=2)
    log(f"MDE LOCKED BEFORE RETURNS: n_unf={n_unf}, n_nodil={n_nodil}, n_quote_ok={n_quote_ok}, n_P0={n_p0}, MDE={mde_p0:.4f}R")

    # Now compute returns and R for Unfiltered and P0
    spy = pd.read_pickle(f"{CACHE}/spy_dev_all.pkl")["c"].to_dict()
    for label, c in (("005", 0.0005), ("010", 0.0010)):
        rs, rets = [], []
        for r in df.itertuples(index=False):
            rv, rtv = calc_r(r.close_split, r.low_split, r.exit8_px, c)
            rs.append(rv); rets.append(rtv)
        df[f"r_{label}"] = rs
        df[f"ret_{label}"] = rets

    spy_rets = []
    for r in df.itertuples(index=False):
        s0 = spy.get(r.date)
        s1 = spy.get(r.exit8_date)
        spy_rets.append((s1 / s0 - 1.0) if (s0 and s1 and s0 > 0) else np.nan)
    df["spy_ret"] = spy_rets
    df["excess_ret_010"] = df["ret_010"] - df["spy_ret"]
    df["excess_ret_005"] = df["ret_005"] - df["spy_ret"]
    df["quarter"] = pd.to_datetime(df["date"]).dt.to_period("Q").astype(str)
    df["is_P0"] = m_p0

    df.to_csv(f"{CACHE}/dev_full_events.csv", index=False)

    p0 = df[m_p0].copy()
    unf = df.copy()

    def summarize(sub, name):
        m010, lo010, hi010 = day_cluster_boot(sub, "r_010")
        m005, lo005, hi005 = day_cluster_boot(sub, "r_005")
        q_means = sub.groupby("quarter")["r_010"].agg(["count", "mean"])
        pos_q = int((q_means["mean"] > 0).sum())
        tot_q = int(len(q_means))
        return {
            "name": name,
            "n": int(len(sub)),
            "unique_days": int(sub["date"].nunique()),
            "unique_symbols": int(sub["symbol"].nunique()),
            "mean_R_010": round(m010, 5),
            "ci95_010": [round(lo010, 5), round(hi010, 5)],
            "mean_R_005": round(m005, 5),
            "ci95_005": [round(lo005, 5), round(hi005, 5)],
            "win_rate_010": round(float((sub["r_010"] > 0).mean()), 4) if len(sub) else np.nan,
            "mean_net_ret_010": round(float(sub["ret_010"].mean()), 5) if len(sub) else np.nan,
            "mean_spy_ret": round(float(sub["spy_ret"].mean()), 5) if len(sub) else np.nan,
            "mean_excess_vs_spy_010": round(float(sub["excess_ret_010"].mean()), 5) if len(sub) else np.nan,
            "pos_quarters_010": f"{pos_q}/{tot_q}",
            "dsr_n3_010": round(compute_dsr(sub["r_010"].values, n_trials=3), 4) if len(sub) >= 5 else np.nan,
            "quarters": q_means.reset_index().to_dict(orient="records"),
        }

    sum_unf = summarize(unf, "Unfiltered_Gap_Control")
    sum_p0 = summarize(p0, "P0_Primary")
    d010, dlo010, dhi010 = diff_cluster_boot(df, m_p0, "r_010")
    d005, dlo005, dhi005 = diff_cluster_boot(df, m_p0, "r_005")
    ctrl_010 = any_eligible_day_control(p0, cost=0.0010, n_draws=1000)
    ctrl_005 = any_eligible_day_control(p0, cost=0.0005, n_draws=1000)

    # Post-publication screen check (Constraint #2)
    stop_n = (n_p0 < 75)
    stop_exp = (sum_p0["mean_R_010"] <= 0.05)
    stopped = bool(stop_n or stop_exp)

    out = {
        "mde_lock": mde_lock,
        "unfiltered": sum_unf,
        "P0": sum_p0,
        "P0_minus_unfiltered_010": {"diff": round(d010, 5), "ci95": [round(dlo010, 5), round(dhi010, 5)]},
        "P0_minus_unfiltered_005": {"diff": round(d005, 5), "ci95": [round(dlo005, 5), round(dhi005, 5)]},
        "any_eligible_day_control_010": ctrl_010,
        "any_eligible_day_control_005": ctrl_005,
        "post_publication_screen": {
            "rule": "STOP if P0 dev n < 75 OR P0 dev mean_R_010 <= +0.05R",
            "stopped": stopped,
            "reason": ("n_P0 < 75" if stop_n else "") + ("; " if (stop_n and stop_exp) else "") + ("mean_R_010 <= +0.05R" if stop_exp else ("PASSED_SCREEN" if not stopped else "")),
        },
    }
    with open(f"{CACHE}/dev_screen_results.json", "w") as f:
        json.dump(out, f, indent=2)

    log("=== DEV POST-PUBLICATION SCREEN SUMMARY ===")
    log(f"Unfiltered: n={sum_unf['n']}, E[R]@0.10%={sum_unf['mean_R_010']:+.4f}R CI={sum_unf['ci95_010']}, E[R]@0.05%={sum_unf['mean_R_005']:+.4f}R, excess_SPY={sum_unf['mean_excess_vs_spy_010']:+.4%}")
    log(f"P0 Primary: n={sum_p0['n']}, E[R]@0.10%={sum_p0['mean_R_010']:+.4f}R CI={sum_p0['ci95_010']}, E[R]@0.05%={sum_p0['mean_R_005']:+.4f}R, excess_SPY={sum_p0['mean_excess_vs_spy_010']:+.4%}, Q+={sum_p0['pos_quarters_010']}")
    log(f"P0 - Unf @0.10%: {d010:+.4f}R CI=[{dlo010:+.4f}, {dhi010:+.4f}]")
    log(f"Any-eligible-day ctrl @0.10%: ctrl={ctrl_010['ctrl_mean_R']:+.4f}R, p={ctrl_010['p_value']:.4f}")
    log(f"SCREEN VERDICT: {'STOPPED AT POST-PUBLICATION SCREEN' if stopped else 'PASSED SCREEN -> PROCEED TO TEST'}")
    update_status("Dev Post-Publication Screen Done", f"stopped={stopped}, P0 n={n_p0}, E[R]@0.10%={sum_p0['mean_R_010']:+.4f}R")

if __name__ == "__main__":
    main()
