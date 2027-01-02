# Pre-registration: <study title> (<study-id>)

<!-- Copy the _TEMPLATE folder contents into backtests/<study-id>/. Replace every placeholder before freezing.
If the idea fails a dev gate, write SKIP.md and RESULTS.md with the outcome line; do not open the test window. -->

Frozen <YYYY-MM-DD HH:MM> ET. Source: Scout | Stock Trader | Tester. Simulated paper money only; free data only. No real brokerage accounts. Live rule changes require approval through Director. Do not loosen the swing gates.

## Hypothesis and rule

- **Mechanism:** <why the effect exists and persists>
- **Novelty:** <closest entries in the Closed log of paper-trading/practice/STUDY-QUEUE.md and how this differs>
- **Universe:** <point-in-time universe including delisted names; price and liquidity filters>. Small caps default to non-S&P 500, prior close ≥ $5 and prior 20-day dollar volume ≥ $5M; $1M is a no-rescue sensitivity arm only.
- **Event definition:** <exact causal signal, including publication lag>
- **Entry, exit, stop and hold:** <fill timing, delisting handling, overlap rule>
- **Definition of 1R:** <initial stop distance or fixed return equivalent, fixed before testing>
- **Data source and feed:** <free source; provider and feed, e.g. Alpaca SIP primary, IEX sensitivity; loader>

## Windows and contamination check

- **Dev:** 2016-01-01 to 2020-12-31 (or <state other dev window and its justification>).
- **Test:** 2021-01-01 to 2026-11-30, or a forward holdout if the historical window is spent. See ../HOLDOUT.md.
- **2021+ ever computed before this pre-registration:** No. <evidence; check Scout, Stock Trader and Tester records>
- Commit this PREREG.md and record its sha256 and the study code hash before unlocking the test window. Run the test once. Never change a frozen pre-registration.

**Before freezing:** check this file for secrets and personal names. Write "report metrics"; do not include a person's name.

## Variants and family variant count

At most 6 variants per study, including the primary and its neighbours. Only V1 (primary) decides the verdict. No other variant or sensitivity arm can rescue a failed primary.

| ID | Role | Parameter 1 | Parameter 2 | Hold |
| --- | --- | --- | --- | --- |
| V1 | Primary | <value> | <value> | <hold> |
| V2 | −1 step | <value> | <value> | <hold> |
| V3 | +1 step | <value> | <value> | <hold> |

- **This study:** <n> variants.
- **Family:** <family name and shared dev/test split>. Studies sharing a dev/test split count as one family.
- **Prior and scout variants in this family:** <n>, including quick looks and screens.
- **Other variants run the same day:** <n>.
- **Total family variant count:** <n>. Report the day's total too.

## Costs

- Base: 0.05% per side, stressed at 0.10% per side. Small caps: use the frozen smallcap-costmodel-1226 (PR #462), $10,000 order, never recalibrated (typical round trip about 1.35%), plus 2× stress and flat 0.10% per side. Use the higher applicable cost; do not loosen costs.
- Shorts, if any: include borrow costs.

## Same-date random control

On each signal date, draw random eligible names from the same universe, with the same entry, exit, holding period and costs as the strategy trades. Use <200> pre-declared seeds, base seed <seed>. Average across draws. Also report SPY over the same holding windows. For a market-wide single-asset strategy, pre-declare an equivalent exposure-matched random-timing control and explain why.

## Development gates (all required before freezing)

| Gate | Required | Dev result |
| --- | --- | --- |
| Duplicate | Not a near-duplicate of a closed idea | <value> |
| Coverage | ≥ 90%, or below 90% only if the missing-name loser bound remains positive; report delisted coverage separately | <value> |
| Control excess | Gross excess vs same-date random control ≥ +0.5% on the quick look; never ≤ 0 | <value> |
| Cost | Gross ≥ 0.40% and net excess after costs ≥ 0.40% | <value> |
| Ex-2020 dev gate | Dev excluding 2020: net result > 0 **and** strategy beats the same-date random control | <net = value; excess vs control = value> |
| Power | Dev MDE IR = 2.8 / √(independent clusters) ≤ 0.8 | <value> |
| Contamination | Test window never computed for this idea | <yes/no with evidence> |

The ex-2020 gate excludes every 2020 entry. For a historical dev window that does not include 2020, pre-declare an equivalent stability split before computing results; the original robustness requirement still applies.

## Adopted study gates (effective for new pre-registrations from Jan 1, 2027)

See ../../METHODOLOGY.md §8. These add to the existing gates above.

### Adopted dev gates — P4 and P2 (Jan 1, 2027, Director)

- [ ] **P4 median excess:** dev median excess > 0 vs the equal-weight universe / same-date control. Control used: <equal-weight universe / same-date control>. Median excess = <value>.
- [ ] **P4 10%-trimmed excess:** dev 10%-trimmed excess > 0 vs the equal-weight universe / same-date control. Control used: <equal-weight universe / same-date control>. 10%-trimmed excess = <value>.
- [ ] **P4 ex-2020 net excess:** dev ex-2020 net excess > 0. Ex-2020 net excess = <value>.
- [ ] **P2 calendar-time Newey–West (holds ≥ 10 trading days):** NW LB95 > 0. NW LB95 = <value>; NW t-stat = <value> (report t; t > 3 is not required yet).
- [ ] **P2 non-overlapping blocks (holds ≥ 10 trading days):** non-overlapping block LB95 > 0. Block LB95 = <value>; number of blocks = <n>.
- For holds shorter than 10 trading days, mark the two P2 items "N/A — hold < 10 trading days".

### Report-only metrics — P1 and P3 (every dev pass)

P1 and P3 are report-only and do not block, pending Director's review around Jan 15, 2027.

| Metric | Trial count | Value |
| --- | --- | --- |
| P1 DSR — cumulative raw N | <N> | <DSR> |
| P1 DSR — cumulative effective N | <N_eff> | <DSR> |
| P1 DSR — per-family/month N | <family / month; N> | <DSR> |
| P3 CSCV PBO | <number of variants> | <PBO> |

If the study failed dev, mark P1 and P3 "not computed; dev failed" unless they were computed.

### Trial logging — P5 adopted (Jan 1, 2027, Director)

Every trial and pre-screen cell (Tester and Scout) must be appended to `paper-trading/practice/TRIAL-LOG.csv`.

- [ ] **TRIAL-LOG rows appended:** <n> rows appended by this study (Tester: <n>; Scout pre-screen cells: <n>); cumulative rows: <N>.

## Pass bar on the untouched test window

All must pass for V1:

1. At least **150 independent trades**. For overlapping holds, count independent trades using clustered or non-overlapping observations; report the method.
2. Net expectancy **≥ +0.2R** at base costs (small caps: frozen 1× cost).
3. **Day-clustered 95% lower bound > 0**. For overlapping multi-day holds, also report non-overlapping block results.
4. Still **positive at 0.10% per side** (small caps: also positive at 2× frozen costs).
5. **Most quarters positive** (> 50% of calendar quarters).
6. **Beats the control:** the strategy beats the same-date random control over the same trades and holding periods. Multi-day and small-cap studies also need net excess after costs ≥ 0.40% versus that control.
7. **±1-step neighbours:** every pre-declared neighbour in both directions is positive net.
8. Walk-forward: <pre-declared windows and method>; pooled out-of-sample result must be positive net.

## Kill condition

- Stop during dev, before freezing, if any development gate fails.
- Stop if the pre-registered test fails any pass-bar item. Record a failure; do not retune or rerun on the test window.
- **Stop date:** <YYYY-MM-DD, Eastern Time>. If unfinished by then, record the outcome and stop.
- If approved for a simulated forward test, kill it when: <e.g. after 30 closed paper trades or 2 full quarters, net expectancy ≤ 0 or net return trails the control>, or paper drawdown exceeds <20%> from peak.
- An interim forward look may only stop a strategy for harm, never approve it.

## Outcome

Outcome: PASS | SKIP <CODE> | FAIL <CODE> — <metric> = <value>

Keep this placeholder in the frozen pre-registration; fill in the outcome in RESULTS.md (or SKIP.md if stopped before pre-registration). Use only codes from ../../STUDY-QUEUE.md.
