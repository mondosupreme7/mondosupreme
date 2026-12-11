# Study 3: position sizing and risk (paper only, simulated money, informational, not advice)

Run Dec 10, 2026 (ET). Nothing committed or pushed. No ledger, rule, or swing gate was changed. Inputs were read only.

## 1. Is the swing book's "25–50%" risk per trade or position size?
**It is risk per trade: the share of equity lost if the stop is hit.** It is not position size. The cash cap then cuts it down in practice.
- `stocks/paper/ledger.json` lines 57–60: `"minRiskPerTradePct": 25`, `"maxRiskPerTradePct": 50`, and the sizing text: "Each new paper trade aims to risk at least 25% of equity, and up to 50% for the strongest swing score. Shares are floor(risk dollars / (entry - stop)), then capped by available cash and by 100% of the book. No margin."
- `scripts/paper_settlement.py` line 899: `risk_budget = equity × target%`. Line 900: `raw_shares = risk_budget // distance`, where `distance = entry − stop`. Lines 901–902: `cash_shares` and `book_shares = equity // entry`, the caps. The module docstring at lines 101–106 says the same: "at least 25% of equity at risk."
- `stocks/paper/paper.js` lines 776–779: the same formula.
- Commit 93ebf50 (#84): "New orders risk at least a quarter of the paper book, up to half for the strongest swing score, then stop at available cash and at the whole book."
- **In practice the cap binds.** To put 25% of equity at risk, the position as a share of equity would be 0.25 ÷ stop%. With the v1.1 stream's median stop of 1.35% of price, that is about 18× equity. The only recorded swing order, ZD, had an 8.4% stop, so 25% risk would have needed about 3× equity. ZD was placed at 5 shares: 23% of the book, 1.95% at risk.
- **So on a no-margin cash book, the swing sizing works out to about 100% of equity in one position. The actual risk per trade is roughly the stop distance as a % of price.** On the v1.1 stream that is a median of about 1.3% and a mean of about 1.2%, with two positions at most overlapping.

## 2. Method
- **Streams:** v1.1 baseline at 0.05%/side.
  - Test window: 640 trades over 297 days, +0.039R, sd 1.24R.
  - Dev window: 433 trades, −0.059R.
  - Hypothetical: the same trades with every R shifted so the mean is +0.20R. Same dispersion, clearly hypothetical.
  - Zero-edge: shifted to 0R.
  - The study 2 G4 gap stream was not used. It has about 138 correlated names per day and no daily cap, so it can't be sized as one book.
- **Bootstrap:** day-clustered. Whole trading days are drawn with replacement, keeping every trade of the day in time order, until 5,000 stream trades. That is about 2,320 days, or about 9.2 years at 2.15 trades/day. 10,000 paths, seed 20261210. Every rule sees the same draws.
- **Whole shares:** the code's formula is used, plus the buying-power cap. Buying power is L × mark-to-market equity minus open notional, with L = 1 (cash) or L = 4 (v1.1 day-trade paper buying power). If the result is 0 shares, the trade is skipped.
- **Overlap:** intraday overlap is kept, using linear mark-to-market between entry and exit. 36% of v1.1 entries happen while another position is open, and at most 2 are open at once.
- **Rules compared:**
  - Fixed-fractional 0.5%, 1%, 2%, cash only.
  - v1.1 day-trade: 2% with 4× buying power.
  - Swing 25% and swing 50%, cash only.
  - Fixed-fractional with a 25%-of-equity position cap.
  - Drawdown-scaled: 2% base, halved while 10% below the peak, restored at a new high.
- **v1.1 portfolio limits** (max 3 trades/day, max 2 open, −4% realized daily stop) were run as a variant. The stream already has at most 3 trades a day and 2 open, so they changed only the 4× rule.
- Nothing was tuned. The streams are used as they are, and the edge scenarios are constant shifts.

## 3. Results: whole-share Monte Carlo, v1.1 test stream (+0.039R), 5,000-trade horizon
| Rule | Avg effective risk | Max DD median / 95th pct | Ruin <50% / <20% | Median equity @250 / @1,000 / @5,000 trades | P(reach $1M in 5,000 trades) |
|---|---:|---|---|---|---:|
| FF 0.5% (cash) | 0.44% | 23.5% / 37.7% | 0% / 0% | $1,035 / $1,156 / $2,226 | 0% |
| FF 1% (cash) | 0.74% | 36.4% / 55.4% | 1.5% / 0% | $1,071 / $1,316 / $4,128 | 0% |
| FF 2% (cash) | 1.05% | 41.4% / 59.1% | 1.2% / 0% | $1,153 / $1,768 / $18,159 | 0.01% |
| v1.1 day-trade 2% (4× BP) | 1.87% | 71.3% / 89.6% | 25.8% / 4.0% | $1,135 / $1,666 / $14,200 | 1.1% |
| Swing 25% (cash) = swing 50% | 1.17% | 41.0% / 58.1% | 0.8% / 0% | $1,177 / $1,958 / $30,395 | 0.07% |
| FF 2% + position cap 25% | 0.31% | 13.5% / 21.3% | 0% / 0% | $1,048 / $1,212 / $2,784 | 0% |
| Drawdown-scaled 2% | 0.81% | 38.1% / 56.5% | 1.6% / 0% | $1,090 / $1,409 / $5,642 | 0% |

Swing 25% and swing 50% give identical results because the 100%-of-book cash cap binds on every trade.

### Other scenarios (P(reach $1M in 5,000 trades) / ruin <50% / median equity @5,000)
| Rule | Dev −0.059R | Zero-edge | Hypothetical +0.2R (test shape) |
|---|---|---|---|
| FF 0.5% | 0% / 96% / $322 | 0% / 3.9% / $993 | 0% / 0% / $97.7k |
| FF 1% | 0% / 95% / $245 | 0% / 30.8% / $1,027 | 74.5% / 0% / $1.56M |
| FF 2% (cash) | 0% / 62% / $610 | 0% / 14.8% / $3,045 | 99.95% / 0% / $27M |
| v1.1 day-trade 2% 4× | 0% / 99.99% / $25 | 0% / 82.6% / $438 | 100% / 0% / $58B |
| Swing cash | 0% / 39% / $1,247 | 0% / 9.5% / $4,850 | 99.98% / 0% / $56M |
| FF + 25% position cap | 0% / 57% / $512 | 0% / 0% / $1,494 | 0% / 0% / $39k |
| Drawdown-scaled 2% | 0% / 94% / $252 | 0% / 29.4% / $1,091 | 99.6% / 0% / $14.6M |

Hypothetical +0.2R, trades needed for the median path to reach $1M:
- v1.1 4×: 1,922 trades (about 3.5 years).
- Swing cash: 3,153.
- FF 2%: 3,371.
- Drawdown-scaled: 3,584.
- FF 1%: 4,531.
- FF 0.5% and the 25% position cap: not reached within 5,000.

### Edge needed for $1M to be plausible (fractional-share sequential scan, test stream)
| Edge (mean R) | FF 1% P($1M) / trades for median | FF 2% cash | v1.1 2% 4× | Swing cash |
|---|---|---|---|---|
| 0 | 0% / ~1.1M | 0% / ~38k | 0% (ruin 83%) | 0% / ~28k |
| +0.039 (observed) | 0% / ~19.5k | 0.4% / ~9.9k | 1.7% (ruin 27%) | 1.5% / ~8.8k |
| +0.05 | 0% | 1.9% | 6.2% | 5.1% |
| +0.10 | 0.1% / ~7.8k | 70% / ~4.6k | 88% / ~3.9k | 84% / ~4.3k |
| +0.20 | 99% / ~3.9k | 100% / ~2.5k | 100% / ~1.9k | 100% / ~2.3k |

"Trades for median" is ln(1000) ÷ the median path's log growth per trade.

## 4. Recommendation
- **Sizing cannot create edge.** With the observed ~0 to +0.04R per trade, no sizing rule makes $1M plausible. Bigger risk mainly raises drawdown and ruin. The v1.1 day-trade 2% with 4× buying power has a 71% median max drawdown and a 26% chance of halving on the test stream. On the dev stream (−0.059R) it is wiped out.
- **Adopt now: fixed-fractional risk of 0.5% of equity per trade, cash only (no leverage), for both paper books.** It had 0% ruin below 50% in every scenario. Its median max drawdown was 23.5% on the test stream and 36% at zero edge. The trade-off is growth: even at a hypothetical +0.2R it does not reach $1M within 5,000 trades.
  - If the owner wants faster compounding once an edge is shown, 1% is the ceiling to consider.
- **Swing book:** the 25–50% setting is a target risk that the cash cap turns into about a fully invested position, risking roughly the stop distance. It behaves like about 1.2% effective risk on the v1.1 stop widths. Changing it needs the owner's decision. This study does not change it, and nothing here loosens any gate.
- **Day-trade book:** consider dropping the 4× buying-power allowance in paper. It is the one setting that turns a near-zero edge into a high chance of ruin.
- **Edge needed:** $1M becomes plausible (over 50% within about 5,000 trades, about 9 years) only with a sustained edge of roughly **+0.10R per trade or more**, at about 1–2% effective risk. At +0.20R, the median path reaches $1M in about 1,900–3,400 trades (about 3.5–6 years). No tested strategy has shown that edge. Studies 1 and 2 both failed.

## 5. Caveats
- Whole-share rounding at $1k equity matters. On the test stream at the start, the share of trades that size to 0 shares is 6.9% at 0.5% risk and 1.7% at 1%. Over full paths the skip rate rises to 14–20% for 2% and swing, because equity falls. Skipped trades are slightly bad on average, which flatters the bigger cash rules a little.
- Because effective risk depends on stop width, demeaned (zero-edge) R is not perfectly independent of size. That is why some zero-edge medians are above $1,000.
- The v1.1 stream is intraday. Using it to describe the swing book assumes swing trades have a similar R distribution. There is no swing R history: the swing ledger has 0 closed trades, and the replay has 3.
- Mark-to-market between entry and exit is linear in time, an approximation.
- Gap-through losses beyond −1R exist (min −1.8R to −2R).
- No borrow, PDT, or margin-interest costs are modeled. The 4× buying power is paper-only.
- Monte Carlo resamples history. It assumes the future looks like 2024–2026.
- The store path named in the brief was empty. The study 1 streams were read from `/workspace/dt-backtest/results/`.

## Files (untracked)
- `streams.py`: stream loader.
- `mc_sizing.py`: whole-share, overlap-aware, day-clustered Monte Carlo. Needs numba, installed in `/workspace/.venv-sizing`.
- `edge_scan.py`: edge-needed scan.
- `results_sizing_mc.json`, `results_sizing_mc_table.csv`, `results_edge_scan.json`, `results_edge_scan.csv`.
