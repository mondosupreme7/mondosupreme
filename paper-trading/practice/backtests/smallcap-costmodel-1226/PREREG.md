# Pre-registered cost spec: small-cap spread-based cost model (smallcap-costmodel-1226)

Frozen Sat Dec 26, 2026 (ET), before any small-cap or fast-signal study uses it. Simulated paper-trading research only. No trading code, live rule or swing gate is changed by this spec. Infrastructure only: no strategy returns were computed to set these values.

## 1. Scope
- Applies to studies of US common stocks listed on NYSE, NASDAQ or NYSE American, including names outside the S&P 500, with holds of about 1-10 days, overnight, or intraday-to-close.
- Universe source and coverage: see RESULTS.md. Data stays on the box and is not committed.

## 2. Spread estimator (fixed)
- Primary estimator: Corwin-Schultz (2012) two-day high-low spread, computed on split-adjusted daily OHLC.
  - beta = ln(H_t/L_t)^2 + ln(H_{t+1}/L_{t+1})^2; gamma = ln(H_{t,t+1}/L_{t,t+1})^2.
  - alpha = (sqrt(2 beta) - sqrt(beta)) / (3 - 2 sqrt(2)) - sqrt(gamma / (3 - 2 sqrt(2))).
  - S = 2 (e^alpha - 1) / (1 + e^alpha). Negative S is set to 0.
- S20 = mean of the daily S values over the 20 trading days ending at the prior close (at least 15 valid values; otherwise the name-day is not eligible).
- Estimated half-spread h = S20 / 2.
- Abdi-Ranaldo (2017) is computed as a secondary check only and is not used in the cost.
- Split adjustment uses Alpaca corporate actions (forward splits, reverse splits, stock dividends).

## 3. Per-side cost (fixed)
Per side, as a fraction of price:

    cost_side = max(0.10%, 1.5 x h + impact)
    impact    = 0.10 x sigma20 x sqrt(order_$ / ADV20_$)

- 0.10% per side is the existing stressed floor; the model can only be more conservative.
- k = 1.5 multiplies the estimated half-spread.
- sigma20 = standard deviation of daily close-to-close log returns over the 20 trading days ending at the prior close.
- ADV20_$ = median daily dollar volume (raw close x raw volume) over the same 20 days.
- Order sizes assumed for the $1,000 -> $1M paper challenge, reported as separate lines:
  - $200 per order (early challenge, about 20% of a $1,000 book),
  - $10,000 per order (about 10% of a $100,000 book),
  - $100,000 per order (about 10% of a $1,000,000 book).
  - Primary line: $10,000. Every line must be reported.
- Round trip = entry side + exit side, each using the inputs known at the prior close of that side's day.

## 4. Stress lines (fixed)
- Stress A: 1.5 x cost_side.
- Stress B: 2.0 x cost_side.
- A candidate must stay positive at the base model cost; Stress A and Stress B are reported alongside.

## 5. Eligibility tied to the cost model
- Default liquidity filter: prior close >= $5 and prior 20-day median dollar volume >= $1M.
- Names with prior 20-day median dollar volume below $1M are excluded: in validation the estimator fell below the quoted half-spread for most of that bucket.
- price >= $5 and dollar volume >= $5M is reported as a stricter sensitivity, not a replacement.

## 6. Validation basis (see RESULTS.md)
- Alpaca SIP quotes, 10:00-11:00 ET, time-weighted quoted spread, 330 sampled name-days (2 random days per year 2016-2026, 15 random common-stock universe names per day, seed 20261226). 290 name-days had both quotes and estimators.
- The sample covers the test years as well as dev years. It measures quoted spreads only; no strategy returns were computed.

## 7. Change control
- Any change to k, the floor, the estimator, the impact coefficient, the order sizes or the eligibility filter is a new spec with a new file, fixed before the study that uses it.
- Report metrics to Director.
