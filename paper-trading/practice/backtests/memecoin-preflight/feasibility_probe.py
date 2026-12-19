#!/usr/bin/env python3
"""
Feasibility probe for the pre-registered memecoin "pre-flight checklist" study.

Tests whether any free, public, read-only data source can supply a complete,
point-in-time, survivorship-bias-free sample of all Solana pump.fun -> PumpSwap
graduations in the post-publication window (2026-11-05 to 2026-12-18) along with
the on-chain inputs required for gates G1, G3, G4, G5, G6, G7 and 24h returns.

Hard limits enforced:
  - Read-only HTTP/JSON-RPC only (no wallets, no keys, no orders, no simulateTransaction).
  - Free public endpoints only (no paid API keys or credentials).
"""

from __future__ import annotations

import datetime
import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

SOLANA_RPC = "https://api.mainnet-beta.solana.com"
WITHDRAW_AUTH = "39azUYFWPz3VHgKCf3VChUwbpURdCHRxjWVowf5jUJjg"
WSOL_MINT = "So11111111111111111111111111111111111111112"
OUT_PATH = Path(__file__).resolve().parent / "feasibility_results.json"


def http_get(url: str, timeout: int = 15) -> tuple[int, str]:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", errors="replace")


def rpc_post(url: str, payload: object, timeout: int = 30) -> tuple[int, object]:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        return e.code, body[:300]
    except Exception as e:
        return -1, str(e)


def probe_independent_tally() -> dict:
    """Query pumpdata.fun public daily stats as an independent graduation tally."""
    status, body = http_get("https://pumpdata.fun/stats/days.json")
    if status != 200:
        return {"status": status, "error": body[:200]}
    data = json.loads(body)
    all_days = data.get("days", data) if isinstance(data, dict) else data
    in_win = [d for d in all_days if "2026-11-05" <= d <= "2026-12-18"]
    sample_dates = []
    if in_win:
        idxs = sorted({0, len(in_win) // 4, len(in_win) // 2, (3 * len(in_win)) // 4, len(in_win) - 1})
        sample_dates = [in_win[i] for i in idxs]
    samples = []
    for d in sample_dates:
        st, b = http_get(f"https://pumpdata.fun/stats/{d}.json")
        if st == 200:
            j = json.loads(b)
            t = j.get("totals", {})
            samples.append({
                "day": j.get("day", d),
                "launched": t.get("launched"),
                "graduated": t.get("graduated"),
                "trades_curve": t.get("trades_curve"),
                "trades_pool": t.get("trades_pool"),
            })
    avg_grad = sum(s["graduated"] for s in samples if s["graduated"]) / max(1, len(samples))
    return {
        "source": "https://pumpdata.fun/stats/{YYYY-MM-DD}.json",
        "window_days_available": len(in_win),
        "window_range": [min(in_win), max(in_win)] if in_win else [],
        "sampled_days": samples,
        "mean_graduations_per_day": round(avg_grad, 1),
        "implied_44d_graduations": round(avg_grad * 44),
    }


def probe_solana_public_rpc() -> dict:
    """Measure archive availability, migration signature rate, and getTransaction rate limit."""
    out: dict = {"endpoint": SOLANA_RPC}
    _, first_blk = rpc_post(SOLANA_RPC, {"jsonrpc": "2.0", "id": 1, "method": "getFirstAvailableBlock"})
    out["first_available_block"] = first_blk.get("result") if isinstance(first_blk, dict) else first_blk

    _, bt_nov = rpc_post(SOLANA_RPC, {"jsonrpc": "2.0", "id": 2, "method": "getBlockTime", "params": [473750000]})
    bt_val = bt_nov.get("result") if isinstance(bt_nov, dict) else None
    out["slot_473750000_utc"] = (
        datetime.datetime.fromtimestamp(bt_val, datetime.timezone.utc).isoformat() if bt_val else bt_nov
    )

    t0 = time.time()
    st, sig_res = rpc_post(
        SOLANA_RPC,
        {"jsonrpc": "2.0", "id": 3, "method": "getSignaturesForAddress", "params": [WITHDRAW_AUTH, {"limit": 1000}]},
    )
    dt = time.time() - t0
    sigs = sig_res.get("result", []) if isinstance(sig_res, dict) else []
    if sigs:
        span_h = (sigs[0]["blockTime"] - sigs[-1]["blockTime"]) / 3600.0
        sigs_per_day = 1000.0 / (span_h / 24.0) if span_h > 0 else 0.0
        out["withdraw_auth_page1"] = {
            "count": len(sigs),
            "elapsed_s": round(dt, 2),
            "span_hours": round(span_h, 2),
            "implied_sigs_per_day": round(sigs_per_day),
            "implied_44d_sigs": round(sigs_per_day * 44),
        }

        # Rate-limit probe: 4 consecutive batches of 15 getTransaction calls
        ok_batches = 0
        rl_batches = 0
        rl_sample = None
        t_rl = time.time()
        for b in range(4):
            chunk = sigs[b * 15 : (b + 1) * 15]
            batch = [
                {
                    "jsonrpc": "2.0",
                    "id": i,
                    "method": "getTransaction",
                    "params": [s["signature"], {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 0}],
                }
                for i, s in enumerate(chunk)
            ]
            bst, bres = rpc_post(SOLANA_RPC, batch)
            if bst == 200:
                ok_batches += 1
            elif bst == 429:
                rl_batches += 1
                if rl_sample is None:
                    rl_sample = bres
        out["getTransaction_4x15_batch_probe"] = {
            "ok_batches": ok_batches,
            "http_429_batches": rl_batches,
            "elapsed_s": round(time.time() - t_rl, 2),
            "http_429_sample": rl_sample,
        }
    return out


def probe_alternatives() -> dict:
    """Verify limitations of other free public Solana sources."""
    alts = {}
    for name, url in [
        ("publicnode", "https://solana-rpc.publicnode.com"),
        ("drpc", "https://solana.drpc.org"),
        ("ankr", "https://rpc.ankr.com/solana"),
    ]:
        st, res = rpc_post(url, {"jsonrpc": "2.0", "id": 1, "method": "getBlockTime", "params": [473750000]}, timeout=10)
        alts[name] = {"status": st, "response": res}

    gt_st, gt_body = http_get("https://api.geckoterminal.com/api/v2/networks/solana/dexes/pumpswap/pools?page=11")
    alts["geckoterminal_page11"] = {"status": gt_st, "response": gt_body[:250]}

    aws_st, aws_body = http_get("https://aws-public-blockchain.s3.amazonaws.com/?list-type=2&delimiter=/&prefix=v1.1/")
    alts["aws_public_blockchain_v1_1"] = {
        "status": aws_st,
        "prefixes": re.findall(r"<Prefix>(.*?)</Prefix>", aws_body) if aws_st == 200 else [],
    }
    return alts


def main() -> None:
    report = {
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "study": "memecoin-preflight",
        "post_publication_window": ["2026-11-05", "2026-12-18"],
        "independent_tally": probe_independent_tally(),
        "solana_public_rpc": probe_solana_public_rpc(),
        "alternative_free_sources": probe_alternatives(),
    }
    OUT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
