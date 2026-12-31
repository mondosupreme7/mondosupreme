# Paper day-trade book (private)

Paper only: no broker, no live orders, no money. Informational only, not financial advice. Separate from the swing-stock book and the crypto sleeve. Rules: `rules.md`.

## Book

- Created **2026-11-30T13:03:18-05:00** (no trades simulated from bars before this time).
- Starting equity **$1,000.00**. Equity **$926.56** (-7.34% vs start). Cash $926.56.
- Paper buying power is cash only ($926.56). Notional cannot exceed cash. No leverage.
- As of 2026-12-31 4:10 PM ET.
- New entries are paused since 2026-12-11. No edge found: the v1.1 baseline was +0.039R (95% CI -0.062 to +0.142), negative at 0.10% per-side costs, and every pre-registered variant failed. Entries resume only after a variant passes the pre-registered bar and holds on fresh forward paper data, confirmed by the independent strategy tester.
- Peak equity (high-water mark) $1,010.14.
- Live mean R flag: -0.3991R over 11 trades is below -0.062R (v1.1 baseline backtest, 640 trades, Alpaca IEX 1-minute bars, 2024-2026, 0.05% per side. Day-clustered 95% CI lower bound (-0.062 to +0.142)). 11 closed trades is under the 30-trade note. This flag does not block entries.

## Today

- Session 2026-12-31: trades 0/3, realized $0.00, halted: no. Last bar processed: 2026-12-31 3:59 PM ET.

## Open positions

None. The book is flat.

## Closed trades (latest 20)

| Date | Symbol | Side | Setup | Qty | Entry | Exit | Reason | P&L | R |
|---|---|---|---|---:|---:|---:|---|---:|---:|
| 2026-12-01 | CPRT | short | ORB | 35 | 30.25 | 30.84 | stop | -$20.32 | -1.03 |
| 2026-12-03 | DXCM | long | VWAP reclaim | 19 | 72.08 | 72.04 | breakeven stop | -$0.68 | -0.04 |
| 2026-12-03 | HRL | long | VWAP reclaim | 65 | 19.21 | 19.50 | flatten | $18.89 | +0.97 |
| 2026-12-04 | DOCU | short | VWAP rejection | 41 | 89.95 | 90.49 | stop | -$21.74 | -1.09 |
| 2026-12-04 | HRB | long | VWAP reclaim | 58 | 50.20 | 49.84 | stop | -$20.88 | -1.07 |
| 2026-12-07 | COLD | short | ORB | 83 | 16.32 | 16.00 | flatten | $26.88 | +1.42 |
| 2026-12-07 | TDS | short | ORB | 25 | 35.91 | 34.79 | flatten | $27.99 | +1.49 |
| 2026-12-08 | AGCO | short | VWAP rejection | 41 | 98.23 | 98.77 | stop | -$22.08 | -1.80 |
| 2026-12-09 | NAVN | short | VWAP rejection | 74 | 33.86 | 34.15 | stop | -$21.01 | -1.06 |
| 2026-12-09 | SAIL | short | VWAP rejection | 123 | 24.25 | 24.42 | stop | -$20.82 | -1.08 |
| 2026-12-10 | ADBE | short | VWAP rejection | 17 | 201.67 | 202.83 | stop | -$19.67 | -1.10 |

## Daily log and process score

Process score is 0-10 rule adherence, graded separately from P&L.

| Date | Trades | W/L | Day P&L | Equity | Process | Rolling process (5d) |
|---|---:|---:|---:|---:|---:|---:|
| 2026-11-30 | 0 | 0/0 | $0.00 | $1,000.00 | 10/10 | 10.0 |
| 2026-12-01 | 1 | 0/1 | -$20.32 | $979.68 | 10/10 | 10.0 |
| 2026-12-04 | 2 | 0/2 | -$42.62 | $955.27 | 10/10 | 10.0 |
| 2026-12-07 | 2 | 2/0 | $54.87 | $1,010.14 | 10/10 | 10.0 |
| 2026-12-08 | 1 | 0/1 | -$22.08 | $988.06 | 10/10 | 10.0 |
| 2026-12-09 | 2 | 0/2 | -$41.83 | $946.23 | 10/10 | 10.0 |
| 2026-12-10 | 1 | 0/1 | -$19.67 | $926.56 | 10/10 | 10.0 |
| 2026-12-11 | 0 | 0/0 | $0.00 | $926.56 | 10/10 | 10.0 |
| 2026-12-14 | 0 | 0/0 | $0.00 | $926.56 | 10/10 | 10.0 |
| 2026-12-15 | 0 | 0/0 | $0.00 | $926.56 | 10/10 | 10.0 |
| 2026-12-16 | 0 | 0/0 | $0.00 | $926.56 | 10/10 | 10.0 |
| 2026-12-17 | 0 | 0/0 | $0.00 | $926.56 | 10/10 | 10.0 |
| 2026-12-18 | 0 | 0/0 | $0.00 | $926.56 | 10/10 | 10.0 |
| 2026-12-21 | 0 | 0/0 | $0.00 | $926.56 | 10/10 | 10.0 |
| 2026-12-22 | 0 | 0/0 | $0.00 | $926.56 | 10/10 | 10.0 |
| 2026-12-24 | 0 | 0/0 | $0.00 | $926.56 | 10/10 | 10.0 |
| 2026-12-28 | 0 | 0/0 | $0.00 | $926.56 | 10/10 | 10.0 |
| 2026-12-29 | 0 | 0/0 | $0.00 | $926.56 | 10/10 | 10.0 |
| 2026-12-30 | 0 | 0/0 | $0.00 | $926.56 | 10/10 | 10.0 |
| 2026-12-31 | 0 | 0/0 | $0.00 | $926.56 | 10/10 | 10.0 |
