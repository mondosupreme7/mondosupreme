# Feasibility Audit: Memecoin Pre-Flight Checklist Study (PAPER-ONLY)

- **Date:** 2026-12-18 (ET)
- **Verdict:** **BLOCKED at Step 1 (Feasibility)** — No free, public, read-only data source can supply a complete, point-in-time, survivorship-bias-free dataset for the pre-registered study window (**2026-11-05 to 2026-12-18**). Per the pre-registration brief and study rules, no biased sample was used and **no returns were computed or viewed**.
- **Hard limits observed:** Read-only HTTP/JSON-RPC only; no wallets, no keys, no orders, no `simulateTransaction`, no live-chain sends, free public endpoints only.

---

## 1. Universe Size & Independent Tally

The pre-registered universe is **every Solana pump.fun launch that graduated to a PumpSwap canonical pool** during **2026-11-05 to 2026-12-18** (44 days), including all rugged and dead tokens.

- **Independent daily tally** (`https://pumpdata.fun/stats/{YYYY-MM-DD}.json`, 43 completed UTC days available from `2026-11-05` through `2026-12-17`):
  - Sampled 5 evenly spaced days across the window:
    - `2026-11-05`: 43,012 launched, **827 graduated**, 4,150,559 curve trades, 8,036,100 pool trades
    - `2026-11-15`: 39,114 launched, **825 graduated**, 4,588,473 curve trades, 5,157,255 pool trades
    - `2026-11-26`: 41,936 launched, **806 graduated**, 4,371,251 curve trades, 6,516,384 pool trades
    - `2026-12-07`: 43,184 launched, **762 graduated**, 4,067,174 curve trades, 7,258,997 pool trades
    - `2026-12-17`: 52,661 launched, **925 graduated**, 5,053,748 curve trades, 7,650,442 pool trades
  - **Mean:** **829.0 graduations/day** → **~36,476 graduated launches** over the 44-day post-publication window, with **~8,300 PumpSwap pool trades/day per graduated launch** on average.
- **On-chain cross-check** (`api.mainnet-beta.solana.com`, `getSignaturesForAddress` on Pump.fun `withdraw_authority` `39azUYFWPz3VHgKCf3VChUwbpURdCHRxjWVowf5jUJjg`, which is required by `Migrate` / `MigrateV2`):
  - 1,000 signatures covered 13.52 hours → **~1,776 signatures/day** (~78,131 over 44 days), consisting of actual `CreatePool` migrations plus duplicate `Migrate` retries (~50% actual graduations, consistent with the ~829/day independent tally).

---

## 2. Free Public Data Sources Tested

| Source | Coverage & Historical Depth | Exact Limitation / Blocker |
| --- | --- | --- |
| **Solana Public RPC** (`https://api.mainnet-beta.solana.com`) | Full archive (`first_available_block = 0`; slot `473750000` resolves to `2026-11-25T12:41:17Z`). Can list all ~78k migration signatures without survivorship bias. | **Hard rate limit:** `getTransaction` hits HTTP 429 (`"Too many requests for a specific RPC call"`) after ~40 req/10s (**4 req/s**), even when batched (4×15 batch probe hit 429 in 3.1s). Rebuilding point-in-time gates G4, G5, and 24h drain checks is mathematically infeasible at 4 req/s (see Section 3). |
| **PublicNode Solana RPC** (`solana-rpc.publicnode.com`) | Pruned node (~2.5 days retention). | `Block 473750000 cleaned up, does not exist on node. First available block: 482724497`. Cannot cover Nov 5 – Dec 18. |
| **dRPC Solana** (`solana.drpc.org`) | None on free tier. | HTTP 400: `"chain is not available on free plan, please upgrade to paid plan"`. |
| **Ankr Solana** (`rpc.ankr.com/solana`) | None without paid/API key. | HTTP 403: `"API key is not allowed to access blockchain"`. |
| **GeckoTerminal Free API** (`api.geckoterminal.com`) | Active/recent pools only. | HTTP 401 at page 11: `"Your request exceeds the allowed max number for page (10)"` (200 pools max, ~12–24h of active pools). Excludes dead/rugged historical launches (severe survivorship bias) and lacks token transfer/funder history. |
| **DexScreener Free API** | Current snapshots / active pairs only. | No historical graduation list, no dead/rugged Nov–Dec archive, no point-in-time reserves or transfers. |
| **pumpdata.fun** | Complete archive, daily stats JSON free. | Free `/free` tier is capped at 30 calls/5 min (300/day, shared across cloud agents) and does not provide bulk historical graduations or trades; bulk daily Parquet and launch records are paid ($49+). |
| **AWS Open Data** (`aws-public-blockchain`) | `v1.0` (btc/eth), `v1.1` (bnb, cronos, hyperliquid, lighter, sonarx, stellar, ton). | **Solana is not hosted.** |
| **HuggingFace** (`loopholetape/pumpfun-launches`) | Gated / restricted. | Requires login/approval and does not cover Nov–Dec 2026 on-chain PumpSwap reserves. |
| **Dune / Flipside / BigQuery / Helius / Solscan** | Indexed SQL / RPC archives. | Require accounts, API keys, or billing; not free unauthenticated public endpoints (and Dune free tier is discovery-only per brief). |

---

## 3. Why Solana Public RPC Cannot Reconstruct the Pre-Registered Gates

Even though `api.mainnet-beta.solana.com` can enumerate every migration signature without survivorship bias, reconstructing the pre-registered gates and 24h returns from raw `getTransaction` calls at **4 req/s** is infeasible:

1. **Empirical per-token transaction volume:** On 5 sampled in-window (>24h old) `CreatePool` graduations from `2026-12-18 00:13–01:55 UTC`, **5 out of 5** mints had **3,000+ transactions** and **none** reached back to graduation time within 3,000 signatures. Just paginating 3 pages of signatures (fetching zero transactions) on 5 tokens took **170 seconds**.
2. **G4 (Holders + same-funder 24h clustering):** Requires replaying **every token transfer from creation through `grad + 5 min`** (~1,000–10,000+ `getTransaction` calls per launch) **plus** tracing the first SOL funder in the prior 24h for every holder wallet (~100–600 additional RPC calls per launch).
3. **G5 (Creator history):** Requires walking each creator's prior launches before entry and checking whether each prior launch's pool quote reserves fell ≥90% from peak within 24h.
4. **24h exit & ≥90% drain check:** Requires checking pool quote reserves across the 24h post-entry window (average ~8,300 swaps/day per pool).
5. **Wall-clock time at 4 req/s:**
   - Full 44-day universe (~36,476 graduations × ~3,000–10,000 RPC calls/launch): **110M–365M RPC calls → ~320–1,050 days**.
   - Even an unbiased uniform random sample of 1,000 graduations (likely needed to reach ≥150 P0-passing trades): **3M–10M RPC calls → ~9–29 days** of continuous 24/7 polling.

---

## 4. What Would Unblock This Study

1. **Indexed bulk historical dataset (paid/authenticated):** e.g., `pumpdata.fun` daily Parquet / launch records for 2026-11-05 to 2026-12-18, or SQL access to an indexed Solana warehouse (BigQuery `crypto_solana_mainnet_us`, Dune, or Flipside) with token transfers, PumpSwap pool reserves, and SOL funding transfers.
2. **Dedicated archive RPC / indexer API key** (e.g., Helius/Triton/QuickNode) paired with a pre-registered unbiased random-sampling design if full-universe replay is not needed.

No returns were computed, no biased sample was substituted, and no parameters were altered.

---

## 5. Reproducibility

Run `python3 feasibility_probe.py` in this directory to regenerate `feasibility_results.json`.
