# Swing working orders

Lifecycle of `workingOrders` on `stocks/paper/ledger.json`, traced from the code on `main` as of 2026-12-24 (`762b29c3`). Docs only. Paper money. This note does not change gates, settlement, or `/cruises/`.

The public page reads the ledger and does not write it (`stocks/paper/paper.js` lines 1, 2129).

## Who writes the ledger

| Action | Writer | Workflow / slot | Writes `workingOrders`? |
| --- | --- | --- | --- |
| Create a new working order | No current script or workflow. The only live order, `paper-2026-11-10-ZD`, was seeded as JSON in commit `561b9c14` (`stocks/paper/ledger.json` lines 97–137, `order_placed` event lines 147–151). | None | Seed commit only |
| Size a candidate | `size_paper_order` in `scripts/paper_settlement.py` lines 982–1053. Does not write the ledger (line 983). | Called from the screener, not from settlement of an existing order | No |
| Guard a candidate | `consider_swing_paper_order` in `scripts/update-oversold-stocks.py` lines 3130–3191. Docstring: “Does not write the ledger.” | `.github/workflows/stock-screener.yml` close scan | No. It reads `ledger.json` at line 3210 |
| Record an official pick | `record_picks` in `scripts/update-oversold-stocks.py` lines 3194–3277, called at line 3883 | Screener crons `30 20`, `30 21`, `37 22`, `41 23` UTC weekdays; `43 1` UTC Tue–Sat; Sunday `15 12`; `workflow_dispatch`; push of `stocks/.rerun/screener` | No. Writes `stocks/picks-history.json` |
| Evaluate pick fills | `evaluate_picks` in `scripts/update-oversold-stocks.py` lines 3367–3433, also from quote refresh at line 3744 | Screener, and `.github/workflows/stock-quote-refresh.yml` (Worker 9:35 a.m. ET then every 30 min to 4:00 p.m.) | No. Updates picks only |
| Fill or expire a working order | `apply_session` → `apply_fill` / `apply_expiry` in `scripts/paper_settlement.py` | `.github/workflows/paper-settlement.yml` settle job. Cloudflare Worker `workers/cron-dispatch/` at 4:35 p.m. America/New_York; GitHub backup cron `45 21 * * 1-5` (4:45 p.m. EST / 5:45 p.m. EDT). Script settles only at or after 16:30 ET (`paper_settlement.py` lines 36–38, 561–567) | Yes. Appends a later record with the same id |
| Apply stops / targets / time stop | `apply_session` → `exit_fill` / `record_exit` | Same settlement job | No. Removes the open position and appends a closed trade |
| Mark stale on quote failure | `data_freshness.mark_stale` lines 322–344, called from `paper_settlement.main` lines 1778–1785 | Same settlement job, failure path | No. Sets `stale`, `staleReason`, `staleAt`. Leaves orders, positions, events, and balances as they were |
| Config drift | `scripts/config_drift.py` lines 4–5, 217–231 | Settlement `main` lines 1786–1791 | No. Writes `stocks/config-drift.json` and `.md` |
| Cancel | `cancel_working_order` in `scripts/paper_settlement.py`, CLI `scripts/cancel_working_order.py` | Manual. Dry-run writes nothing | Yes. Appends a later `status: canceled` record with the same id |

`latest_orders` (`paper_settlement.py` lines 579–584) keeps the last record for each id. `working_orders` (lines 587–588) then keeps records that `is_working` (lines 570–576) still treats as live: no `fillPrice` / `filledAt` / `filled`, and status not in `TERMINAL` (line 169: `filled`, `partial`, `canceled`, `cancelled`, `expired`, `rejected`, `closed`).

Settlement refuses any working order that is not a buy limit, or that is missing `limitPrice`, `stop`, `target`, `shares`, `firstEligibleSession`, `id`, or `symbol` (`require_buy_limit`, lines 591–597). That failure does not write the ledger.

## Create

No function appends a new `status: working` record. Settlement’s module docstring says it does not create orders (`paper_settlement.py` lines 48–50). The screener may log a BUY/NO_TRADE decision and may append a pick, but `record_picks` never writes `stocks/paper/ledger.json`.

`size_paper_order` is the share-count helper a future placer would use. From `rules.sizingEffectiveFrom` (ledger line 60, `2026-12-11`) the risk percent is `riskPerTradePct` 0.5. Shares are `floor(risk dollars / (entry - stop))`, then capped by available cash and by 100% of equity (`paper_settlement.py` lines 1011–1021). Settlement does not resize an order already on the ledger (lines 119–120, test `test_new_paper_orders_risk_half_a_percent_and_the_zd_order_stays`).

The seeded ZD order stored: `id`, `status: working`, `side: buy`, `symbol`, `orderType: limit`, `limitPrice` 46.65, `stop` 42.75, `target` 55.81, `shares` 5, `reservedCash` 233.25, `firstEligibleSession` 2026-11-11, `fillWindowTradingDays` 5, `timeStopTradingDaysAfterFill` 8, `placedAt` (`ledger.json` lines 98–132). Book rules default the fill window to 5 and the time stop to 8 (lines 68–69).

## Update

Settlement does not edit the original working record’s shares, limit, stop, target, or reserved cash (`paper_settlement.py` lines 49–53). A fill or an expiry appends a deepcopy of the latest working record with a new status (`apply_fill` lines 781–792, `apply_expiry` lines 852–859).

On a fill it also writes `status`, `at`, `filledAt`, `filledOn`, `fillPrice`, `note`, and, when costs apply, `entryCostUsd` (lines 783–800). If cash cannot pay the fill cost for every share, the filled record’s `shares` is trimmed and `costTrimmedFromShares` stores the original count (lines 1319–1325). The remainder is not left working.

On expiry it writes `status: expired`, `at`, `expiredOn`, `note`, and `reason` (`Expired unfilled. Not a fill.`) (lines 854–858).

`#125` later dropped the earlier working copy of the ZD id and kept only the expired record. The live file therefore stores one record per id, even though the module docstring still says the original record stays (lines 52–53) and the ledger policy still says to keep the earlier record (`ledger.json` lines 414–424). Replay tests rebuild the opening working copy in `scripts/test_paper_settlement.py` `opening_order` / `load_book`.

## Fill

A working limit is not a fill. Settlement does not fill before `firstEligibleSession` and does not fill on the signal close (`paper_settlement.py` lines 54–55, 1311–1312).

On a due session, `apply_session` loads that session’s daily bar (`require_bar`, lines 706–711, 1313). Fill when `low <= limit`. Fill price is `min(open, limit)` (lines 1316–1317). A gap through the limit fills at the open. A last-day touch still fills (lines 56–57). Prices are rounded half-up to cents before comparison (`to_cents`, lines 218–224).

The bar comes from the settlement fetch, Yahoo-first (`fetch_symbol`, lines 1544–1579):

1. Yahoo daily chart (`yahoo_daily_bars`, lines 1432–1474).
2. If Yahoo returned a series, `daily_bar_fill.fill_settlement_bars` (lines 808–824) fills a missing latest session from Alpaca SIP, then Yahoo 1-minute bars (`daily_bar_fill.py` lines 1–13, 696–760).
3. If Yahoo is missing, stale, or fails validation, Alpaca SIP daily bars from `https://data.alpaca.markets` (`fetch_alpaca_sip_symbol`, lines 1511–1532).
4. If both fail, `main` marks the ledger stale and does not fill, expire, or exit (lines 1778–1785).

From `COST_EFFECTIVE_FROM` 2026-12-14 (line 175; `rules.costEffectiveFrom` can override, lines 253–264) a fill also debits `slippagePerSidePct` (default 0.05) as a separate cash cost. Raw fill price is unchanged (lines 121–127).

A successful fill appends an `openPositions` row (`position_from_fill`, lines 756–778) and a `fill` event, and `publish_fill` records `stocks/buys.json` (lines 836–849). Expiry never calls `publish_fill` (line 837).

## Partial fills

A limit touch fills `fit_shares_to_cash` whole shares at the shared fill price. If that count is at least 1 and less than the working shares, settlement appends a `status: partial` record with `filledQty` and `remainingQty`, opens or adds to the position, then appends a working remainder with the same id. The remainder keeps its slot and reserved cash. A later touch can fill more of it. If cash covers zero shares, there is no fill, same as before. If that partial fill happens on the last window session, the remainder expires in the same session. When the filled slice exits, the remainder is canceled in that same settlement step with cancelReason `partial slice exited`. A partial position and its working remainder count as one slot, and filled shares plus the remainder never exceed the original order size or its original reserved cash. Non-whole share orders keep the earlier trim behavior.

## Expiry

If the session low stays above the limit, and `session_count(firstEligibleSession, day) >= fillWindowTradingDays`, the order expires (`apply_session` lines 1341–1342, `session_count` lines 450–451). The window counts NYSE sessions from `firstEligibleSession` inclusive. Holidays are not sessions. Reserved cash is released because `working_orders` no longer includes the expired id (`reserved_cents`, lines 1213–1220). Expiry is not a fill.

The ZD order’s first eligible session was 2026-11-11. Sessions 11-11, 11-12, 11-13, 11-16, and 11-17 are five sessions, so it expired on 2026-11-17 (`ledger.json` lines 178–184).

## Cancel

`cancel_working_order` appends a `status: canceled` copy of the latest working record, with `canceledAt`, `cancelReason`, and `cancelSession`. It refuses an unknown id, a latest record that is already filled, expired, or canceled, and a ledger that is not settled through the last completed trading session before now (`settle first`). `cancelSession` is a trading session. A weekend or holiday cancel maps to the next session. On a trading day, a cancel at or after the 09:30 ET open maps to the next session, including on an early-close day. A pre-open cancel applies that same session. Settlement honors the cancel only on `cancelSession` and later, so a touch on an earlier session still fills. Until `cancelSession` has been settled, `is_effectively_working` treats that canceled order as still working for settlement, the screener slot count, reserved cash, freshness, and `paper.js`. The slot and reserved cash release when `cancelSession` settles. The CLI is `python3 scripts/cancel_working_order.py <order_id> --reason "..." [--dry-run]`. Dry-run writes nothing. This does not create orders.

## Stops and exits

After the fill loop, `apply_session` walks `openPositions` (lines 1343–1354). `exit_fill` (lines 743–753):

- Stop if `low <= stop`. Exit price `min(open, stop)`. A gap down through the stop exits at the open.
- Else target: if the fill bar opened above the limit (`from_above`), the target counts only when `close >= target`, and the exit price is the target, not the open. Otherwise the target counts when `high >= target`, exit price `max(open, target)`. A gap through the target exits at the open.
- If stop and target both print on the same bar, the stop wins (lines 747–748).
- Fill-bar rule (`paper_settlement.py` lines 69–74, 1340, 1346): when the open is above the limit, the high is not a target on that bar.

If neither stop nor target hits, and `session_count(filledOn, day) >= timeStopTradingDaysAfterFill` (order field, else book `timeStopTradingDays`, else 8; lines 1296–1300, 1348–1350), the position exits at that session’s close. Otherwise the position is marked at the close (`mark_position`, lines 1201–1210).

`record_exit` removes the position, appends a closed trade and an `exit` event, and applies the stamped exit cost (lines 1107–1198).

## Idempotence and failure

A session that already has a `mark` event is not filled, exited, expired, or marked again (`already_marked`, lines 681–687; `apply_session` lines 1303–1305). The ledger file is replaced only after every due session has been applied (`settle_path` lines 1725–1749). A quote or freshness failure raises, `main` marks stale, and working orders stay as they were.

## Related but separate books

`evaluate_picks` uses the same fill and exit prices as ledger settlement, through `scripts/swing_fill_price.py`. A limit pick fills when the session low is at or below `entryHigh`, at `min(open, entryHigh)`. Stop and target exits use the settlement prices, including a gap through the open. Slippage stays a separate ledger cash cost and does not change the recorded price. That journal is `stocks/picks-history.json`. It does not fill or expire `stocks/paper/ledger.json` working orders.
