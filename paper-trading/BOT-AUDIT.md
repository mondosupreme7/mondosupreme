# Paper-trading bot audit

Audit of the existing paper-trading system against a generic “build a stock + crypto trading bot” checklist. Inspected on `main` as of 2026-12-24. Docs only. No code, rules, or `/cruises/` files change in this note.

## Hard limits

- Simulated money only. No real broker or exchange orders, and no broker or exchange API keys used for trading.
- Alpaca is a paper account used for market data only. The client talks to `https://data.alpaca.markets` and never to the paper trading host (`scripts/alpaca_data.py`; `scripts/test_alpaca_prices.py`).
- Robinhood is read-only (historical bars and calendars in research notes). It is not a live feed and it does not place orders.
- Crypto is price data and paper positions only. No wallets, keys, or orders.
- No live deployment beyond what already runs (GitHub Actions, the Cloudflare Worker `mondosupreme-site`, and the existing Cloudflare cron dispatcher).
- Secrets never go in the repo, logs, or chat. Workflows pass secret *names* only.
- Guardrails (`scripts/paper_guardrails.py`) are on `main`. Swing candidate checks in `consider_swing_paper_order` do not write `stocks/paper/ledger.json`. Day-trade guardrails stay off.

## Architecture

**Have.** Three separate paper books, cash only, published as static JSON on mondosupreme.com:

- Day-trade engine: `stocks/day-trade/engine/scripts/` (`run.py`, `premarket_plan.py`, `intraday_step.py`, `eod_review.py`, `dtlib.py`), rules in `stocks/day-trade/engine/rules.md`, public book `stocks/day-trade/book.json`.
- Swing / paper book: screener `scripts/update-oversold-stocks.py` → `stocks/oversold.json`; ledger `stocks/paper/ledger.json`; settlement `scripts/paper_settlement.py`.
- Crypto watchlist: `scripts/update_crypto.py` → `stocks/crypto.json`.
- Schedulers: `.github/workflows/day-trade.yml`, `stock-screener.yml`, `stock-quote-refresh.yml`, `paper-settlement.yml`, `crypto-refresh.yml`, `grade-day-trades.yml`; on-time dispatch in `workers/cron-dispatch/`.
- Scorecard: `scripts/scorecard.py` → `stocks/scorecard.json`.

**Missing.** No shared runtime across the three books. Crypto has a published sleeve snapshot and rules, but no settlement engine like the swing book. No repo workflow creates a new swing working order on `stocks/paper/ledger.json`. Settlement only fills or expires orders already on that file. The screener sizes and guards candidates and writes `stocks/picks-history.json`, not the paper ledger. See [Swing working orders](#swing-working-orders).

**One fix.** Add a crypto paper settlement script that marks the sleeve from the 00:00 UTC close already written by `scripts/update_crypto.py`, without adding wallets or orders.

## Market data

**Have.** Failover is source-to-next-source, and a miss is not invented:

- Stocks (screener and quote refresh): Alpaca IEX daily OHLC when a bar exists, else Yahoo’s public chart. Volume gates stay on Yahoo because IEX volume is not consolidated (`scripts/update-oversold-stocks.py`, `scripts/alpaca_data.py`). A missing latest session is filled from Alpaca SIP daily, then Yahoo 1-minute bars (`scripts/daily_bar_fill.py`). Freshness fails closed (`scripts/data_freshness.py`).
- Day-trade: Alpaca IEX OHLC over Yahoo volume; Yahoo’s full bar is the fallback. If Yahoo volume is missing, the engine raises rather than using IEX volume (`stocks/day-trade/engine/scripts/dtlib.py` `chart()`).
- Crypto: Alpaca crypto bars, then Yahoo (`BTC-USD` and peers), then CoinGecko. SHIB and Canton stay on CoinGecko when Alpaca has no pair. The $20M volume gate stays on Yahoo or CoinGecko volume (`scripts/update_crypto.py`).
- Swing settlement: Yahoo-first daily chart. When Yahoo is missing, stale, or fails validation, Alpaca SIP daily bars are the fallback. A missing latest Yahoo session is filled by `daily_bar_fill.fill_settlement_bars` (Alpaca SIP, then Yahoo 1-minute). The settlement log records `yahoo` or `alpaca_sip_fallback` per symbol (`scripts/paper_settlement.py`).
- Research only: Alpaca SIP history and Robinhood read-only bars (`paper-trading/practice/backtests/`).

**Missing.** Live day-trade OHLC is IEX, not SIP. Alpaca Basic real-time coverage is IEX; historical SIP is delayed (see Sources).

**One fix.** Keep swing settlement Yahoo-first. `.github/workflows/paper-settlement.yml` passes `ALPACA_API_KEY_ID` and `ALPACA_API_SECRET_KEY` only, and a Yahoo miss, stale series, or failed validation reads Alpaca SIP daily bars from `https://data.alpaca.markets` before the settle fails closed.

## Strategies

**Have.** Only currently approved / running rules:

- Day-trade v1.3: 5-minute opening-range breakout and VWAP reclaim / rejection, with the regime, window, and blackout rules in `stocks/day-trade/engine/rules.md`. **New entries are paused:** `stocks/day-trade/book.json` `entryGate.entriesPaused` is `true` (since 2026-12-11). Watchlist, shadow log, scoring, and equity updates still run. An open position would still be managed.
- Swing: gates in `scripts/swing-params.json` (liquidity, RSI / stochastic / MACD / Bollinger, score, 2:1 reward-to-risk, SPY 200-day regime). Official list from `scripts/update-oversold-stocks.py`. Book rules on `stocks/paper/ledger.json`.
- Crypto: published rules on `stocks/crypto.json` (BTC above its 200-day, coin above a rising 200-day, 2:1, 1% risk, $20M volume, long-only). The 2026-12-24 mark says no coin is eligible.
- New strategies go Strategy Scout (`research/idea-queue.md`) → Strategy Tester (`paper-trading/practice/backtests/`, `paper-trading/practice/hypotheses.md`) → paper book. Nothing is promoted automatically (`stocks/day-trade/engine/scripts/shadow_log.py`).

**Missing.** The checklist’s market-making, arbitrage, and generic trend / mean-reversion samples are not approved rules here. Crypto rules are published, but no engine opens or closes sleeve positions.

**One fix.** Keep the day-trade pause in force until a variant clears the pre-registered bar in `stocks/day-trade/engine/rules.md` and the independent strategy tester confirms it. Do not add a new live rule from this audit.

## Risk management

**Have.**

- Day-trade: 0.5% of equity per trade, cash only, max 3 trades/day, max 2 open, −4% daily loss stop, stop width cap 2.5%, 10% peak-equity drawdown block, live mean-R flag that does not block (`stocks/day-trade/engine/rules.md`, `ledger.json` `riskState`).
- Swing: 0.5% risk from 2026-12-11, cash only, sector cap 1, 5-session fill window, 8-session time stop (`stocks/paper/ledger.json` `rules`).
- Crypto: 1% default / 2% max, 25% position cap, at most 3 positions (`stocks/crypto.json`).
- Config drift check: `scripts/config_drift.py`.

**Missing.** Short borrow is not checked (`rules.md`). Crypto has no automated stop / target engine. Swing guardrails can reject a pick; they still do not place a working order on the paper ledger.

**One fix.** Keep swing placement as a documented gap until Director decides who writes the next working order. Do not treat a picks-history row as a ledger order.

## Order execution

**Have.** Simulated fills only. No broker or exchange order API.

- Day-trade (`stocks/day-trade/engine/rules.md`, `intraday_step.py`): completed 1-minute bars; entry at trigger (or the open if it gapped through) plus 0.05% slippage against the book; stops at the stop or the gap open, then 0.05%; flatten at the 3:55 bar open minus 0.05%; targets fill at the target (or better on a gap); same-bar stop and target → stop first. Idempotent replay.
- Swing (`scripts/paper_settlement.py`): working buy limits only. Fill when the session low is at or below the limit; fill price `min(open, limit)`, including a gap through the limit at the open. Stop `min(open, stop)`; target `max(open, target)` except on a fill bar that opened above the limit, where the target needs the close and the exit is the target. Same bar → stop first. Unfilled limits expire after `fillWindowTradingDays` NYSE sessions. Time stop exits at the close. Settlement does not create or cancel orders. Full lifecycle: [Swing working orders](#swing-working-orders) and `paper-trading/SWING-WORKING-ORDERS.md`.
- Crypto: daily mark only. No fill model in the repo.

**Missing.** No simulated crypto fills. No swing order placer, cancel path, or partial-fill / queue model (daily / 1-minute bars only).

**One fix.** Document and test a crypto paper fill on the 00:00 UTC bar already fetched by `scripts/update_crypto.py`, still with no exchange order.

## Backtesting

**Have.** In-repo studies, not a third-party engine: `paper-trading/practice/backtests/` (pre-registration, holdout policy in `HOLDOUT.md`, SIP vs IEX in `study1-sip/REPORT-sip.md`). Pass bar and queue: `paper-trading/practice/hypotheses.md`. Day-trade shadow measurement: `stocks/day-trade/shadow.json`. Swing replay fixtures: `scripts/replay-swing-scan.py`.

**Missing.** vectorbt, backtrader, and zipline-reloaded are not dependencies. The Jul 2025–Nov 2026 window is spent (`HOLDOUT.md`). Live day-trade bars are IEX + Yahoo volume; study 1’s SIP re-measure did not match the IEX baseline.

**One fix.** Keep new tests on the holdout rules in `paper-trading/practice/backtests/HOLDOUT.md`. Do not adopt a new library unless a study needs it.

## Deployment and monitoring

**Have.** GitHub Actions on the public repo; the site is deployed by Cloudflare Workers Builds on every push to `main`. Cloudflare Worker `workers/cron-dispatch/` fires `workflow_dispatch` on New York slots because GitHub `schedule` can delay or drop under load. Backup GitHub crons remain for the day-trade review and settlement. Stale marks on failed publishes. Scorecard after settlement. CI: `.github/workflows/ci.yml` (`ci-gate`). Process reviews: `stocks/day-trade/engine/reviews/`.

**Missing.** Crypto refresh and the screener are not on the Worker (`workers/cron-dispatch/README.md`). No pager beyond a failed workflow and the public stale mark. The guardrails decision log is written under `paper-trading/logs/`, but the public scorecard does not surface a `NO_TRADE` day.

**One fix.** Point the scorecard or a public status field at that JSON decision log so a `NO_TRADE` day is visible without reading workflow logs.

## Security

**Have.** Market-data keys only in Actions secrets. `scripts/alpaca_data.py` redacts key material. Tests assert the trading host and `/orders` are unused. CI uses `pull_request`, read-only token, no secrets. Actions pinned to commit SHAs. Worker secret `GH_DISPATCH_TOKEN` is a Cloudflare secret, not a repo file (`workers/cron-dispatch/wrangler.toml`). App token for data-bot pushes.

**Missing.** Several data workflows set `permissions: contents: write` at workflow level. No automated secret scan is defined in-repo beyond review rules in `ops/automation.yaml`.

**One fix.** Keep trading-host calls forbidden in tests. Settlement already passes `ALPACA_API_KEY_ID` and `ALPACA_API_SECRET_KEY` as market-data env vars, never as trading credentials.

## Regulatory notes

**Have.** Every book states paper / informational / not advice. No customer accounts, no recommendations engine, no live margin.

**Missing.** This system is not a broker-dealer. If it ever left paper, US day-trading margin rules would apply at the broker: FINRA has replaced the pattern-day-trader count and $25,000 PDT minimum with intraday margin standards effective 2026-06-04, with a phase-in through 2027-10-20 (Investor.gov still describes the old PDT test during that transition). Crypto paper marks are not a custody or trading relationship; SEC / FINRA alerts still apply to real crypto activity.

**One fix.** Keep the paper-only banners on the public books, and do not add a live-trading path.

## Swing working orders

Paper swing orders live on `stocks/paper/ledger.json` `workingOrders`. The live file currently holds one expired ZD limit (`paper-2026-11-10-ZD`). Detail and line citations: `paper-trading/SWING-WORKING-ORDERS.md`.

- **Create.** No workflow or script appends a new working order. The ZD order was seeded as JSON in commit `561b9c14`. `scripts/update-oversold-stocks.py` `consider_swing_paper_order` (lines 3130–3191) sizes and guards a candidate and does not write the ledger. `record_picks` writes `stocks/picks-history.json`.
- **Update / fill / expire.** `.github/workflows/paper-settlement.yml` runs `scripts/paper_settlement.py` after the close (Worker 4:35 p.m. ET, GitHub backup `45 21` UTC weekdays). `apply_session` fills when the session low is at or below the limit at `min(open, limit)`, or expires an untouched limit when the fill window ends. A fill or expiry appends a later record with the same id. Bars are Yahoo-first daily OHLC, with Alpaca SIP when Yahoo cannot supply the session.
- **Cancel.** `cancel_working_order` appends a canceled copy after the ledger is settled through the last completed session. Settlement honors that cancel only on `cancelSession` and later. A weekend or holiday cancel maps `cancelSession` to the next trading session. A cancel at or after the 09:30 ET open also maps to the next session, so a same-day touch still fills. A pre-open cancel applies that session. A cancel whose `cancelSession` is not yet settled stays working for the slot count, reserved cash, freshness, and settlement, so a later order cannot make settlement skip the sessions in between.
- **Partial fills.** A touch that cash can fill only in part fills the whole shares that fit, records `filledQty` and `remainingQty`, and leaves the remainder working on a later record with the same id. Zero shares is still no fill. The remainder can fill later, expire at the fill window, or be canceled.
- **Latent.** An order with no id cannot be canceled or expired, and the screener slot count still includes it. No committed ledger record is missing an id.
- **Stops / exits.** After a fill, the same session loop applies stop `min(open, stop)`, target `max(open, target)` (close-only target on a fill-from-above bar), stop-first if both hit, then the time stop at the close.
- **Failure.** A bad or missing quote marks the ledger stale and leaves working orders unchanged. It does not exit a position.

## Code pointers

| Area | Path |
| --- | --- |
| Day-trade rules / engine | `stocks/day-trade/engine/rules.md`, `stocks/day-trade/engine/scripts/` |
| Day-trade public book | `stocks/day-trade/book.json` |
| Swing params / screener | `scripts/swing-params.json`, `scripts/update-oversold-stocks.py` |
| Swing ledger / settlement | `stocks/paper/ledger.json`, `scripts/paper_settlement.py`, `paper-trading/SWING-WORKING-ORDERS.md` |
| Crypto watchlist | `scripts/update_crypto.py`, `stocks/crypto.json` |
| Alpaca data client | `scripts/alpaca_data.py` |
| Daily hole fill / freshness | `scripts/daily_bar_fill.py`, `scripts/data_freshness.py` |
| Scorecard | `scripts/scorecard.py` |
| Workflows | `.github/workflows/` |
| Cron dispatcher | `workers/cron-dispatch/` |
| Studies / holdout | `paper-trading/practice/backtests/` |
| Idea queue | `research/idea-queue.md` |

## Resources

Use the Sources list below. Prefer the official docs over blog posts. Backtest libraries are references only; this repo’s studies are the current research path.

## Sources

Checked 2026-12-24. Each URL loaded.

- Alpaca Market Data API overview: https://docs.alpaca.markets/docs/about-market-data-api
- Alpaca historical stock data (IEX vs SIP): https://docs.alpaca.markets/docs/historical-stock-data-1
- Alpaca historical stock bars: https://docs.alpaca.markets/reference/stockbars
- Alpaca historical crypto bars: https://docs.alpaca.markets/reference/cryptobars-1
- Alpaca market data FAQ (hosts, 403, recent SIP): https://docs.alpaca.markets/docs/market-data-faq
- GitHub Actions secure use: https://docs.github.com/en/actions/reference/security/secure-use
- GitHub Actions `schedule` delays: https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule
- Cloudflare Workers Cron Triggers: https://developers.cloudflare.com/workers/configuration/cron-triggers/
- Investor.gov pattern day trader (includes the 2026 rule change note): https://www.investor.gov/introduction-investing/investing-basics/glossary/pattern-day-trader
- FINRA Regulatory Notice 26-10 (intraday margin replaces PDT): https://www.finra.org/rules-guidance/notices/26-10
- FINRA investor insight on the new intraday margin requirements: https://www.finra.org/investors/insights/intraday-margin-requirements
- FINRA crypto assets: https://www.finra.org/investors/investing/investment-products/crypto-assets
- SEC investor alert, crypto asset securities: https://www.investor.gov/introduction-investing/general-resources/news-alerts/alerts-bulletins/investor-alerts/crypto-asset-securities
- SEC investor alert, crypto scams: https://www.investor.gov/introduction-investing/general-resources/news-alerts/alerts-bulletins/investor-alerts/crypto-scams
- CoinGecko API docs: https://docs.coingecko.com/
- vectorbt: https://vectorbt.dev/
- backtrader: https://www.backtrader.com/docu/
- zipline-reloaded: https://zipline.ml4trading.io/

## Open questions for Director

1. Should swing settlement get the same Alpaca market-data secrets the screener already uses, or stay Yahoo-first with SIP fill only after that secret is added?
2. Should live day-trade OHLC stay on IEX (Basic real-time) or move to delayed SIP for paper fills, given study 1’s IEX vs SIP gap?
3. Is the crypto sleeve meant to stay a marked watchlist, or should a paper settlement engine open and close simulated positions under the published rules?
4. Who places new swing working orders on `stocks/paper/ledger.json` today, and should that stay a bot step outside this repo’s workflows? Code on `main` has no placer: the only order was seeded in `561b9c14`, and settlement only fills or expires. Whether a repo workflow should place the next order is still a Director decision.
5. Should `NO_TRADE` also pause swing and crypto marks, or only new paper entries?
6. Should Strategy Tester studies stay on the in-repo scripts, or is a library such as vectorbt wanted for later sweeps?
7. Confirm Robinhood stays research-only and read-only, with no connector in the live refresh jobs.
