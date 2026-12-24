# Paper-trading bot audit

Audit of the existing paper-trading system against a generic “build a stock + crypto trading bot” checklist. Inspected on `main` as of 2026-12-24. Docs only. No code, rules, or `/cruises/` files change in this note.

## Hard limits

- Simulated money only. No real broker or exchange orders, and no broker or exchange API keys used for trading.
- Alpaca is a paper account used for market data only. The client talks to `https://data.alpaca.markets` and never to the paper trading host (`scripts/alpaca_data.py`; `scripts/test_alpaca_prices.py`).
- Robinhood is read-only (historical bars and calendars in research notes). It is not a live feed and it does not place orders.
- Crypto is price data and paper positions only. No wallets, keys, or orders.
- No live deployment beyond what already runs (GitHub Actions, GitHub Pages, and the existing Cloudflare cron dispatcher).
- Secrets never go in the repo, logs, or chat. Workflows pass secret *names* only.
- A separate guardrails PR (risk caps, `NO_TRADE` data checks, JSON decision log) is in flight. It is pending, not done.

## Architecture

**Have.** Three separate paper books, cash only, published as static JSON on GitHub Pages:

- Day-trade engine: `stocks/day-trade/engine/scripts/` (`run.py`, `premarket_plan.py`, `intraday_step.py`, `eod_review.py`, `dtlib.py`), rules in `stocks/day-trade/engine/rules.md`, public book `stocks/day-trade/book.json`.
- Swing / paper book: screener `scripts/update-oversold-stocks.py` → `stocks/oversold.json`; ledger `stocks/paper/ledger.json`; settlement `scripts/paper_settlement.py`.
- Crypto watchlist: `scripts/update_crypto.py` → `stocks/crypto.json`.
- Schedulers: `.github/workflows/day-trade.yml`, `stock-screener.yml`, `stock-quote-refresh.yml`, `paper-settlement.yml`, `crypto-refresh.yml`, `grade-day-trades.yml`; on-time dispatch in `workers/cron-dispatch/`.
- Scorecard: `scripts/scorecard.py` → `stocks/scorecard.json`.

**Missing.** No shared runtime across the three books. Crypto has a published sleeve snapshot and rules, but no settlement engine like the swing book. Swing order *placement* is not a repo workflow; settlement only fills orders already on `stocks/paper/ledger.json`.

**One fix.** Add a crypto paper settlement script that marks the sleeve from the 00:00 UTC close already written by `scripts/update_crypto.py`, without adding wallets or orders.

## Market data

**Have.** Failover is source-to-next-source, and a miss is not invented:

- Stocks (screener and quote refresh): Alpaca IEX daily OHLC when a bar exists, else Yahoo’s public chart. Volume gates stay on Yahoo because IEX volume is not consolidated (`scripts/update-oversold-stocks.py`, `scripts/alpaca_data.py`). A missing latest session is filled from Alpaca SIP daily, then Yahoo 1-minute bars (`scripts/daily_bar_fill.py`). Freshness fails closed (`scripts/data_freshness.py`).
- Day-trade: Alpaca IEX OHLC over Yahoo volume; Yahoo’s full bar is the fallback. If Yahoo volume is missing, the engine raises rather than using IEX volume (`stocks/day-trade/engine/scripts/dtlib.py` `chart()`).
- Crypto: Alpaca crypto bars, then Yahoo (`BTC-USD` and peers), then CoinGecko. SHIB and Canton stay on CoinGecko when Alpaca has no pair. The $20M volume gate stays on Yahoo or CoinGecko volume (`scripts/update_crypto.py`).
- Swing settlement: Yahoo daily chart, then `daily_bar_fill.fill_settlement_bars` for a missing session (`scripts/paper_settlement.py`).
- Research only: Alpaca SIP history and Robinhood read-only bars (`paper-trading/practice/backtests/`).

**Missing.** `.github/workflows/paper-settlement.yml` does not pass `ALPACA_API_KEY_ID` / `ALPACA_API_SECRET_KEY`, so the SIP fill in `daily_bar_fill.py` is skipped on settlement runs. If the Yahoo chart request itself fails, settlement has no Alpaca series fallback. Live day-trade OHLC is IEX, not SIP. Alpaca Basic real-time coverage is IEX; historical SIP is delayed (see Sources).

**One fix.** Pass the existing market-data secrets into `paper-settlement.yml`, and if the Yahoo daily chart fails, read Alpaca daily bars for that symbol before failing the settle.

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

**Missing.** The pending guardrails PR (risk caps, `NO_TRADE` data checks, JSON decision log) is not on `main`. Short borrow is not checked (`rules.md`). Crypto has no automated stop / target engine.

**One fix.** Land the pending guardrails PR as its own change. Do not treat those caps or the decision log as already shipped.

## Order execution

**Have.** Simulated fills only. No broker or exchange order API.

- Day-trade (`stocks/day-trade/engine/rules.md`, `intraday_step.py`): completed 1-minute bars; entry at trigger (or the open if it gapped through) plus 0.05% slippage against the book; stops at the stop or the gap open, then 0.05%; flatten at the 3:55 bar open minus 0.05%; targets fill at the target (or better on a gap); same-bar stop and target → stop first. Idempotent replay.
- Swing (`scripts/paper_settlement.py`): working buy limits only. Fill when the session low is at or below the limit; fill price `min(open, limit)`. Stop `min(open, stop)`; target `max(open, target)`; same bar → stop first. Unfilled limits expire. Settlement does not create orders.
- Crypto: daily mark only. No fill model in the repo.

**Missing.** No simulated crypto fills. No partial-fill or queue model (daily / 1-minute bars only).

**One fix.** Document and test a crypto paper fill on the 00:00 UTC bar already fetched by `scripts/update_crypto.py`, still with no exchange order.

## Backtesting

**Have.** In-repo studies, not a third-party engine: `paper-trading/practice/backtests/` (pre-registration, holdout policy in `HOLDOUT.md`, SIP vs IEX in `study1-sip/REPORT-sip.md`). Pass bar and queue: `paper-trading/practice/hypotheses.md`. Day-trade shadow measurement: `stocks/day-trade/shadow.json`. Swing replay fixtures: `scripts/replay-swing-scan.py`.

**Missing.** vectorbt, backtrader, and zipline-reloaded are not dependencies. The Jul 2025–Nov 2026 window is spent (`HOLDOUT.md`). Live day-trade bars are IEX + Yahoo volume; study 1’s SIP re-measure did not match the IEX baseline.

**One fix.** Keep new tests on the holdout rules in `paper-trading/practice/backtests/HOLDOUT.md`. Do not adopt a new library unless a study needs it.

## Deployment and monitoring

**Have.** GitHub Actions on the public repo; Pages deploy from `day-trade.yml` and `pages.yml`. Cloudflare Worker `workers/cron-dispatch/` fires `workflow_dispatch` on New York slots because GitHub `schedule` can delay or drop under load. Backup GitHub crons remain for the day-trade review and settlement. Stale marks on failed publishes. Scorecard after settlement. CI: `.github/workflows/ci.yml` (`ci-gate`). Process reviews: `stocks/day-trade/engine/reviews/`.

**Missing.** Crypto refresh and the screener are not on the Worker (`workers/cron-dispatch/README.md`). No pager beyond a failed workflow and the public stale mark. Guardrails decision log is pending.

**One fix.** After the pending guardrails PR lands, point the scorecard or a public status field at that JSON decision log so a `NO_TRADE` day is visible without reading workflow logs.

## Security

**Have.** Market-data keys only in Actions secrets. `scripts/alpaca_data.py` redacts key material. Tests assert the trading host and `/orders` are unused. CI uses `pull_request`, read-only token, no secrets. Actions pinned to commit SHAs. Worker secret `GH_DISPATCH_TOKEN` is a Cloudflare secret, not a repo file (`workers/cron-dispatch/wrangler.toml`). App token for data-bot pushes.

**Missing.** Several data workflows set `permissions: contents: write` at workflow level. `paper-settlement.yml` cannot use Alpaca fill without the secrets (see Market data). No automated secret scan is defined in-repo beyond review rules in `ops/automation.yaml`.

**One fix.** Keep trading-host calls forbidden in tests, and add the settlement Alpaca secrets only as market-data env vars, never as trading credentials.

## Regulatory notes

**Have.** Every book states paper / informational / not advice. No customer accounts, no recommendations engine, no live margin.

**Missing.** This system is not a broker-dealer. If it ever left paper, US day-trading margin rules would apply at the broker: FINRA has replaced the pattern-day-trader count and $25,000 PDT minimum with intraday margin standards effective 2026-06-04, with a phase-in through 2027-10-20 (Investor.gov still describes the old PDT test during that transition). Crypto paper marks are not a custody or trading relationship; SEC / FINRA alerts still apply to real crypto activity.

**One fix.** Keep the paper-only banners on the public books, and do not add a live-trading path.

## Code pointers

| Area | Path |
| --- | --- |
| Day-trade rules / engine | `stocks/day-trade/engine/rules.md`, `stocks/day-trade/engine/scripts/` |
| Day-trade public book | `stocks/day-trade/book.json` |
| Swing params / screener | `scripts/swing-params.json`, `scripts/update-oversold-stocks.py` |
| Swing ledger / settlement | `stocks/paper/ledger.json`, `scripts/paper_settlement.py` |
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
4. Who places new swing working orders on `stocks/paper/ledger.json` today, and should that stay a bot step outside this repo’s workflows?
5. After the pending guardrails PR, should `NO_TRADE` also pause swing and crypto marks, or only new paper entries?
6. Should Strategy Tester studies stay on the in-repo scripts, or is a library such as vectorbt wanted for later sweeps?
7. Confirm Robinhood stays research-only and read-only, with no connector in the live refresh jobs.
