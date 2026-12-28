# Dropped Event-Driven Small-Cap Candidates — 2026-12-27

All 4 candidates were screened under the frozen `/workspace/smallcap-universe/` PIT non-S&P-500 common-stock universe and `smallcap-costmodel-1226/PREREG.md` (PR #462) cost model. See `runs/2026-12-27-event-screen.md` for full tables.

1. **Russell reconstitution (June adds/drops, R1000→R2000 migrations) — DROPPED (no free PIT 2016+ data).**
   - Sources: Chang, Hong & Liskovich (2015, RFS, SSRN 2288184); Dimensional (May 2025).
   - Audit: LSEG only hosts 2023/2025/2026 PDFs (2016–2022 & 2024 404); iShares retired historical `asOfDate` CSVs; EDGAR N-PORT XML starts 2019. Stopped per free-data rule.

2. **Spin-offs (first 1–10d & post-spin index-selling rebound) — DROPPED.**
   - Source: Cusatis, Miles & Woolridge (1993, JFE).
   - Data: 224 EDGAR Form 10-12B CIKs (163 mapped = 72.8% via FTD + EDGAR submissions API) + Alpaca `corp_actions.json` `spin_offs` -> 144 non-S&P-500 common spin-offs; only **77–81** eligible at primary $5M (32–33 dev, 44–48 test) and **89–96** at $1M — below 150.
   - Edge: Dev trimmed means negative across all Day0–10 and Day+5/+10/+20 windows; costs ~0.95%–1.34%/side ($10k); net returns -1.7% to -3.4% dev & test. Long-only not viable.

3. **EDGAR 8-K Item 2.02 post-earnings drift & reaction (retest) — DROPPED.**
   - Source: Martineau (2022, CFR, SSRN 3111607).
   - Coverage: 1,599/3,448 (46.4%) dev `elig5` symbols after FTD name matching (up from 37.6% ticker-only); 43,723 events at $5M (18,336 dev, 25,387 test).
   - Edge: Best drift arm (`Top 20% EAR, c->+10d`) dev +0.256% mean / -0.147% trim1% / -0.107% med / -1.083% net (cost/side 0.669%); `Bot 20% Gap, o->+5d` dev +0.489% mean / +0.121% trim1% / -0.849% net, flipping to -0.078% gross (-1.541% net) in test. Fails trimmed mean, net cost, and OOS.

4. **Forward splits outside the S&P 500, post-ex-date 1–10d (retest) — DROPPED.**
   - Source: Ikenberry, Rankine & Stice (1996, JFQA, SSRN 7929).
   - Recount: **n = 125** at primary $5M (55 dev, 70 test) — fails >=150 (sensitivity $1M n=159 cannot rescue primary).
   - Edge: Post-ex-date long returns negative across every 1–10d window (`oc_5` dev -1.228% / -2.068% net, test -2.541% / -3.904% net; `cc_5` dev -1.433%, test -0.668%). Long-only not viable.
