# Forward holdout (paper only, simulated money, informational, not advice)

Written 2026-12-11 (ET). Measurement policy only. It changes no gate, entry rule, stop, target or size on either book.

## 1. The Jul 2025 to Nov 2026 window is spent

The window Jul 1, 2025 to Nov 30, 2026 was the "untouched" test window of study 1 (day-trade ORB/VWAP v1.1). Since then it has been
looked at **18 times** (Director's audit count across studies 1 to 4), plus the SIP re-measurement of study 1 on 2026-12-11 (a re-measurement,
not a variant, but still a look). Any result chosen or tuned with that window in view is in-sample. The Jun 2024 to Jun 2025 "dev" window has
also been used for debugging and descriptive checks, so it is not clean either. Neither window can approve a variant any more. They stay
useful for sanity checks and for estimating costs and data-feed effects.

## 2. Development data

New variants are developed **only on data dated before 2024-01-01** (Alpaca SIP daily from 2016; SIP 1-minute bars for intraday ideas).
All of 2024-01-01 onward counts as spent. A study may look at the spent window only to measure, never to choose a parameter.

## 3. The forward holdout

- **Starts at the first regular NYSE session after this document is merged to main, and no earlier than Monday 2026-12-14.**
  I did not start it on 2026-12-01 because Dec 1 to Dec 11 were already looked at: study 1 validated against the Dec 1 to 9 ledger, and
  the SIP re-measurement reproduced the Dec 1 to 10 trades trade by trade. Those eleven sessions are validation data only.
- **Runs until at least 150 trades per approved variant** counted after that variant was frozen (not 150 trades for the whole book). It also runs at
  least 40 sessions, so one hot week cannot decide it.
- The live paper books produce the holdout trades for the rules in force (the v1.2 day-trade book and the swing book). For a proposed variant,
  signals are logged forward at the open from a **frozen** spec (a shadow log), so no variant ever sees data from before its freeze time.
- Sessions are scored on the same engine, costs (0.05% per side, stressed 0.10%) and day-clustered bootstrap as the backtests. Two data feeds are
  recorded for every trade, SIP 1-minute and what the live engine actually read (Yahoo volume with Alpaca IEX prices), so the feed gap is visible
  (see `study1-sip/REPORT-sip.md`).

## 4. Approval rule

**No variant, filter or rule change is approved without passing on the forward holdout.** Passing means the standing bar:

1. at least 150 forward trades,
2. expectancy of at least +0.20R per trade at 0.05% per side,
3. a day-clustered 95% lower bound above 0,
4. still positive at 0.10% per side,
5. positive in most calendar quarters (if the holdout spans fewer than three quarters, positive in most calendar months).

Rule 5 is the only adaptation, because a 150-trade forward run may not cover many quarters. Everything else is unchanged.
A pass on the spent window, however strong, is a hypothesis, not an approval. Only the owner approves a live change, through Director.

## 5. Discipline

- Pre-register each variant (spec, code hash, date) **before** the holdout start for it. At most 6 variants per study.
- One scored look per variant, at the end. Interim looks may only stop a variant early for harm (a day-clustered upper bound below 0),
  never to approve it, and every look is added to the log below.
- A failed variant is reported as failed. No re-tuning on the holdout, no re-using it for a second variant spec after seeing it.
- Gates are never loosened to chase the $1,000,000 goal.

## 6. Look log

| Date (ET) | Window | What | Notes |
|---|---|---|---|
| 2026-12-09 to 2026-12-10 | Jul 2025 to Nov 2026 | Studies 1 to 4 (variants and ideas tested) | 18 looks in total; all failed |
| 2026-12-10 | n/a | Study 3 sizing (Monte Carlo, no window look) | recommendation only |
| 2026-12-11 | Jun 2024 to Nov 2026, Dec 1 to 10 live | Study 1 SIP re-measurement and live reproduction | look 19; not a new variant; nothing tuned |
| (forward holdout starts here) | | | |
