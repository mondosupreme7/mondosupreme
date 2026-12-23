"""Shared helpers for the PAPER-ONLY day-trade book. No live orders, no broker, no money.
Informational only, not financial advice. Prices: Alpaca IEX bars, then Yahoo.
RVOL, ADV, and VWAP weights stay on Yahoo volume. The screener list stays on Yahoo."""
import json, math, os, re, subprocess, sys, time

_SCRIPTS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "scripts"))
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)
from datetime import datetime, date, timedelta, time as dtime
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
BOOK = os.environ.get("DT_BOOK") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEDGER = os.path.join(BOOK, "ledger.json")
WATCHLIST = os.path.join(BOOK, "watchlist.json")
PUBLIC_BOOK = os.path.join(os.path.dirname(BOOK), "book.json")

# ---- Rules (mirror rules.md; change both together) ----
R = dict(
    min_price=5.0, min_adv_usd=50e6, min_gap_pct=3.0, min_rvol=2.0, short_min_price=10.0,
    # Fixture fallback when a ledger has no sizing block. Live books read
    # sizing.riskPct and sizing.buyingPowerMultiple. Do not size from these
    # two constants when the ledger has those fields.
    risk_pct=0.02, max_trades=3, max_open=2, day_loss_stop_pct=-0.04, bp_multiple=4.0,
    max_stop_pct=0.025, or_min_width=0.003, or_max_width=0.025, vwap_wrong_side_bars=3,
    slippage=0.0005, target_r=2.0, be_at_r=1.0, max_watch=8,
    or_minutes=5, orb_last_entry=dtime(11, 0), vwap_first_entry=dtime(10, 30),
    first_entry=dtime(9, 35), last_entry=dtime(15, 30), flatten=dtime(15, 55),
    early_last_entry=dtime(12, 30), early_flatten=dtime(12, 55),
    blackouts=[(dtime(8, 28), dtime(8, 32)), (dtime(9, 58), dtime(10, 2))],
)
# Extra one-off blackout windows (date -> list of (start,end)), e.g. FOMC 2:00 PM.
EXTRA_BLACKOUTS = {"2026-12-09": [(dtime(13, 58), dtime(14, 2))], "2027-01-27": [(dtime(13, 58), dtime(14, 2))]}

# Book-level gates. Paper only: these do not place an order.
# LIVE_MEAN_R_CI_LOW is the v1.1 baseline backtest's day-clustered 95% CI
# lower bound. That run was 640 trades on Alpaca IEX 1-minute bars, 2024-2026,
# with 0.05% slippage per side. The mean was +0.039R and the interval was
# -0.062 to +0.142. The result was negative at 0.10% per-side costs, and every
# pre-registered variant failed. The live flag compares mean R with this bound.
# It never blocks a new entry.
LIVE_MEAN_R_CI_LOW = -0.062
LIVE_MEAN_R_CI_SOURCE = (
    "v1.1 baseline backtest, 640 trades, Alpaca IEX 1-minute bars, 2024-2026, "
    "0.05% per side. Day-clustered 95% CI lower bound (-0.062 to +0.142)"
)
# Below this many closed live trades the flag still shows, with a note that
# the sample is small. The note is not a second pass or fail line.
LIVE_MEAN_R_MIN_SAMPLE = 30
# New entries stop when equity is this far under the high-water mark, or more.
DRAWDOWN_BLOCK_PCT = 0.10

# ---- NYSE calendar 2026-2027 (full closures and 1:00 PM early closes) ----
HOLIDAYS = {
    "2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25", "2026-06-19",
    "2026-07-03", "2026-09-07", "2026-11-26", "2026-12-25",
    "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31", "2027-06-18",
    "2027-07-05", "2027-09-06", "2027-11-25", "2027-12-24",
}
EARLY_CLOSES = {"2026-11-27", "2026-12-24", "2027-11-26"}

LEVERAGED_WORDS = ("2x", "3x", "-1x", "-2x", "-3x", "ultra", "bull ", "bear ", "inverse", "leveraged", "daily target", "proshares short")
LEVERAGED_TICKERS = {"TQQQ", "SQQQ", "SOXL", "SOXS", "UPRO", "SPXU", "SPXL", "SPXS", "TNA", "TZA", "LABU", "LABD",
                     "FAS", "FAZ", "TECL", "TECS", "NVDL", "NVDU", "TSLL", "TSLQ", "TSLZ", "UVXY", "SVXY", "SQQQ",
                     "SH", "PSQ", "SDS", "QID", "UDOW", "SDOW", "YINN", "YANG", "BOIL", "KOLD", "NUGT", "DUST",
                     "JNUG", "JDST", "MSTU", "MSTX", "CONL", "BITX", "SBIT", "ETHU", "FNGU", "FNGD", "BULZ", "DPST"}

BLOCKED_PUBLIC = (
    r"E\*TRADE",
    r"ETRADE",
    r"Royal Caribbean",
    r"\bRCL\b",
    r"\bCody\b",
    r"\bBrooks\b",
)


class DataError(RuntimeError):
    """A quote source failed after retries. Callers log it and exit 0."""


def public_blocked(text):
    for bad in BLOCKED_PUBLIC:
        if re.search(bad, text or "", re.I):
            return bad
    return None


def now_et():
    s = os.environ.get("DT_NOW")  # test override, ISO with offset
    return datetime.fromisoformat(s).astimezone(ET) if s else datetime.now(ET)


def is_session(d):
    return d.weekday() < 5 and d.isoformat() not in HOLIDAYS


def session_times(d):
    early = d.isoformat() in EARLY_CLOSES
    return dict(
        open=datetime.combine(d, dtime(9, 30), ET),
        close=datetime.combine(d, dtime(13, 0) if early else dtime(16, 0), ET),
        last_entry=datetime.combine(d, R["early_last_entry"] if early else R["last_entry"], ET),
        flatten=datetime.combine(d, R["early_flatten"] if early else R["flatten"], ET),
        early=early,
    )


def prev_session(d):
    d -= timedelta(days=1)
    while not is_session(d):
        d -= timedelta(days=1)
    return d


def _clock(now):
    return now.timetz().replace(tzinfo=None)


def in_window(now, kind):
    """ET clock gates for the Actions cron. The cron itself is a wider UTC window."""
    t = _clock(now)
    if kind == "premarket":
        return (dtime(8, 50) <= t < dtime(9, 25)) or (dtime(9, 36) <= t < dtime(9, 55))
    if kind == "intraday":
        return dtime(9, 30) <= t <= dtime(16, 5)
    if kind == "eod":
        return dtime(16, 5) <= t <= dtime(16, 45)
    return False


def due_steps(now):
    """Which steps a scheduled run should execute. Empty means exit cleanly.

    Early closes review around 1:15 p.m. ET. A full session reviews around 4:15.
    """
    if not is_session(now.date()):
        return []
    t = _clock(now)
    early = now.date().isoformat() in EARLY_CLOSES
    review_at = dtime(13, 5) if early else dtime(16, 5)
    review_end = dtime(13, 45) if early else dtime(16, 45)
    if review_at <= t <= review_end:
        return ["eod"]
    if t > review_end:
        return []
    steps = []
    if in_window(now, "premarket"):
        steps.append("premarket")
    if dtime(9, 30) <= t <= review_at:
        steps.append("intraday")
    return steps


def in_blackout(dt):
    t = dt.timetz().replace(tzinfo=None)
    wins = list(R["blackouts"]) + EXTRA_BLACKOUTS.get(dt.date().isoformat(), [])
    return any(a <= t <= b for a, b in wins)


def _as_date(when):
    if when is None:
        return None
    if isinstance(when, datetime):
        return when.date()
    if isinstance(when, date):
        return when
    return date.fromisoformat(str(when)[:10])


def sizing_policy(ledger, when=None):
    """Risk fraction and buying-power multiple for one session.

    Reads sizing.riskPct and sizing.buyingPowerMultiple. A session before
    sizing.effectiveFrom reads the prior fields on that same object, so a
    replay does not resize trades that were already recorded. when=None is
    the forward rule. A ledger with no sizing block uses the module fallback.
    """
    policy = {}
    if isinstance(ledger, dict) and isinstance(ledger.get("sizing"), dict):
        policy = ledger["sizing"]
    use_prior = False
    day = _as_date(when)
    if day is not None and policy.get("effectiveFrom"):
        try:
            use_prior = day < date.fromisoformat(str(policy["effectiveFrom"])[:10])
        except ValueError:
            use_prior = False
    if policy and (policy.get("riskPct") is not None or policy.get("priorRiskPct") is not None):
        if use_prior:
            risk = policy.get("priorRiskPct", policy.get("riskPct"))
            multiple = policy.get("priorBuyingPowerMultiple", policy.get("buyingPowerMultiple", 1))
        else:
            risk = policy.get("riskPct")
            multiple = policy.get("buyingPowerMultiple", 1)
        return {"risk_pct": float(risk), "bp_multiple": float(multiple)}
    return {"risk_pct": float(R["risk_pct"]), "bp_multiple": float(R["bp_multiple"])}


def pct_label(fraction):
    """0.005 -> 0.5%. The fraction comes from the ledger; this only prints it."""
    percent = float(fraction) * 100
    text = f"{percent:.2f}".rstrip("0").rstrip(".")
    return text + "%"


def size_position(equity, entry, stop_distance, cash_available, open_notional, policy):
    """Share count for one new paper day-trade.

    Shares = floor(riskPct * equity / per-share stop distance). When the
    buying-power multiple is 1 or less, notional is then capped at available
    cash. A multiple above 1 is only the prior schedule. Returns (shares,
    reason). reason is None when the count is at least 1.
    """
    risk_pct = float(policy["risk_pct"])
    multiple = float(policy["bp_multiple"])
    if entry <= 0 or stop_distance <= 0 or equity <= 0 or risk_pct <= 0:
        return 0, "skipped: size rounds to 0 shares"
    risk_qty = math.floor(float(equity) * risk_pct / float(stop_distance))
    if multiple <= 1:
        if cash_available is None:
            cash_available = float(equity) - float(open_notional or 0)
        available = max(0.0, float(cash_available))
        cash_qty = math.floor(available / float(entry)) if available > 0 else 0
        qty = min(risk_qty, cash_qty)
        if qty < 1:
            if risk_qty < 1:
                return 0, "skipped: size rounds to 0 shares"
            return 0, "skipped: size rounds to 0 shares (notional would exceed available cash)"
        return int(qty), None
    bp_avail = float(equity) * multiple - float(open_notional or 0)
    bp_qty = math.floor(bp_avail / float(entry)) if bp_avail > 0 else 0
    qty = min(risk_qty, bp_qty)
    if qty < 1:
        return 0, "skipped: size rounds to 0 shares"
    return int(qty), None


def stamp_buying_power(balances, ledger):
    """Write the forward buying-power fields. Does not change cash or equity.

    The published multiple is the forward rule (cash only once it is 1).
    Session sizing still uses sizing_policy for that session's date, so a
    replay before the effective date does not resize recorded trades.
    """
    forward = sizing_policy(ledger, None)
    multiple = forward["bp_multiple"]
    balances["buyingPowerMultiple"] = multiple
    cash = float(balances.get("cash") or 0)
    equity = balances.get("equity")
    equity = cash if equity is None else float(equity)
    open_notional = float(balances.get("openNotional") or 0)
    if multiple <= 1:
        balances["buyingPower"] = round(max(0.0, cash - open_notional), 2)
    else:
        balances["buyingPower"] = round(equity * multiple - open_notional, 2)


def _num(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _pause_record(ledger):
    flag = ledger.get("entriesPaused") if isinstance(ledger, dict) else None
    return flag if isinstance(flag, dict) else {}


def entries_paused(ledger, when=None):
    """True when new paper entries are paused for this session.

    The flag is entriesPaused.entries_paused. A session before `since` is not
    paused, so a replay of an earlier day is unchanged. This does not close an
    open position and it does not look at the drawdown gate.
    """
    flag = _pause_record(ledger)
    if flag.get("entries_paused") is not True:
        return False, None
    since = flag.get("since")
    day = _as_date(when) if when is not None else None
    if since and day is not None:
        try:
            if day < date.fromisoformat(str(since)[:10]):
                return False, None
        except ValueError:
            pass
    reason = str(flag.get("reason") or "new entries are paused").strip()
    if since:
        return True, "entries paused since %s: %s" % (since, reason)
    return True, "entries paused: %s" % reason


def _peak_observations(ledger, equity=None, as_of=None):
    found = []
    state = ledger.get("riskState") if isinstance(ledger.get("riskState"), dict) else {}
    stored = _num(state.get("peakEquity"))
    if stored is not None:
        found.append((stored, state.get("peakEquityAsOf")))
    account = ledger.get("account") if isinstance(ledger.get("account"), dict) else {}
    start = _num(account.get("startingEquity"))
    if start is not None:
        found.append((start, account.get("openedOn")))
    for row in ledger.get("dailyLog") or []:
        if not isinstance(row, dict):
            continue
        for key in ("equityEnd", "equityStart"):
            value = _num(row.get(key))
            if value is not None:
                found.append((value, row.get("date")))
    balances = ledger.get("balances") if isinstance(ledger.get("balances"), dict) else {}
    current = _num(balances.get("equity"))
    if current is not None:
        found.append((current, balances.get("asOf") or balances.get("asOfEt")))
    extra = _num(equity)
    if extra is not None:
        found.append((extra, as_of))
    return found


def drawdown_reason(peak, equity):
    """Why new entries are blocked, or None when equity is inside the band.

    Blocked when equity is 10% or more below the peak: equity <= 90% of peak.
    """
    peak = _num(peak)
    equity = _num(equity)
    if peak is None or peak <= 0 or equity is None:
        return None
    floor = peak * (1.0 - DRAWDOWN_BLOCK_PCT)
    if equity > floor + 1e-6:
        return None
    drop = (peak - equity) / peak * 100
    return "drawdown block: equity %.2f is %.2f%% below peak %.2f (limit %.0f%%)" % (
        equity, drop, peak, DRAWDOWN_BLOCK_PCT * 100,
    )


def live_mean_r(ledger):
    """Mean R of closed live trades against the v1.1 baseline CI lower bound.

    belowBound is informational. blocksEntries is always false.
    """
    values = []
    trades = ledger.get("closedTrades") if isinstance(ledger, dict) else None
    for trade in trades or []:
        if not isinstance(trade, dict):
            continue
        result = _num(trade.get("r"))
        if result is not None:
            values.append(result)
    count = len(values)
    mean = round(sum(values) / count, 4) if count else None
    below = mean is not None and mean < LIVE_MEAN_R_CI_LOW
    small = count < LIVE_MEAN_R_MIN_SAMPLE
    if below and small:
        note = (
            "%d closed trades is under the %d-trade note. This flag does not block entries."
            % (count, LIVE_MEAN_R_MIN_SAMPLE)
        )
    elif below:
        note = "This flag does not block entries."
    elif small:
        note = "%d closed trades is under the %d-trade note." % (count, LIVE_MEAN_R_MIN_SAMPLE)
    else:
        note = None
    return {
        "meanR": mean,
        "trades": count,
        "ciLow": LIVE_MEAN_R_CI_LOW,
        "ciLowSource": LIVE_MEAN_R_CI_SOURCE,
        "belowBound": below,
        "blocksEntries": False,
        "minSample": LIVE_MEAN_R_MIN_SAMPLE,
        "belowMinSample": small,
        "note": note,
    }


def note_equity(ledger, equity, as_of=None):
    """Raise the high-water mark and refresh the drawdown and mean-R flags.

    The peak never falls. equity is one observation (cash plus unrealized, or
    the flat close). This does not open or close a position.
    """
    if not isinstance(ledger, dict):
        return {}
    state = ledger.setdefault("riskState", {})
    best = None
    best_at = None
    for value, when in _peak_observations(ledger, equity, as_of):
        if best is None or value > best:
            best = value
            best_at = when
    if best is not None:
        previous = _num(state.get("peakEquity"))
        state["peakEquity"] = round(best, 2)
        if (previous is None or best > previous + 0.001) and best_at:
            state["peakEquityAsOf"] = best_at
    state["drawdownBlockPct"] = DRAWDOWN_BLOCK_PCT
    observed = _num(equity)
    if observed is None:
        balances = ledger.get("balances") if isinstance(ledger.get("balances"), dict) else {}
        observed = _num(balances.get("equity"))
    reason = drawdown_reason(state.get("peakEquity"), observed)
    state["drawdownBlocked"] = reason is not None
    state["drawdownReason"] = reason
    state["liveMeanR"] = live_mean_r(ledger)
    return state


def entry_block_reason(ledger, when, equity):
    """Why this session cannot open a new paper position, or None.

    The pause flag and the drawdown gate are independent. Either one blocks.
    The live mean-R flag never blocks.
    """
    state = note_equity(ledger, equity, None)
    reasons = []
    paused, why = entries_paused(ledger, when)
    if paused and why:
        reasons.append(why)
    if state.get("drawdownReason"):
        reasons.append(state["drawdownReason"])
    return "; ".join(reasons) if reasons else None


def public_entry_gate(ledger):
    """Snapshot for book.json. Does not place a trade.

    entriesPaused mirrors the config flag, including on a snapshot whose as-of
    is still the session before `since`. The engine applies `since` itself.
    """
    if not isinstance(ledger, dict):
        ledger = {}
    balances = ledger.get("balances") if isinstance(ledger.get("balances"), dict) else {}
    equity = _num(balances.get("equity"))
    state = note_equity(ledger, equity, balances.get("asOf"))
    flag = _pause_record(ledger)
    paused_flag = flag.get("entries_paused") is True
    peak = _num(state.get("peakEquity"))
    drop = None
    if peak and equity is not None and peak > 0:
        drop = round((peak - equity) / peak * 100, 2)
    return {
        "entriesPaused": paused_flag,
        "pauseSince": flag.get("since") if paused_flag else None,
        "pauseReason": flag.get("reason") if paused_flag else None,
        "peakEquity": state.get("peakEquity"),
        "peakEquityAsOf": state.get("peakEquityAsOf"),
        "equity": None if equity is None else round(equity, 2),
        "drawdownPct": drop,
        "drawdownBlockPct": DRAWDOWN_BLOCK_PCT,
        "drawdownBlocked": bool(state.get("drawdownBlocked")),
        "drawdownReason": state.get("drawdownReason"),
        "liveMeanR": state.get("liveMeanR") or live_mean_r(ledger),
    }


def _gate_lines(ledger):
    """Private ledger lines. Empty when the book has no gate state yet."""
    lines = []
    flag = _pause_record(ledger)
    if flag.get("entries_paused") is True:
        since = flag.get("since") or ""
        reason = flag.get("reason") or "New entries are paused."
        when = " since %s" % since if since else ""
        lines.append("- New entries are paused%s. %s" % (when, reason))
    state = ledger.get("riskState") if isinstance(ledger.get("riskState"), dict) else {}
    peak = _num(state.get("peakEquity"))
    if peak is not None:
        lines.append("- Peak equity (high-water mark) %s." % money(peak))
    if state.get("drawdownBlocked") and state.get("drawdownReason"):
        lines.append("- %s." % state["drawdownReason"])
    live = state.get("liveMeanR") if isinstance(state.get("liveMeanR"), dict) else {}
    if live.get("belowBound"):
        note = live.get("note") or "This flag does not block entries."
        lines.append(
            "- Live mean R flag: %sR over %s trades is below %sR (%s). %s"
            % (live.get("meanR"), live.get("trades"), live.get("ciLow"), live.get("ciLowSource"), note)
        )
    return lines


def is_leveraged(sym, name):
    n = (name or "").lower()
    return sym.upper() in LEVERAGED_TICKERS or any(w in n for w in LEVERAGED_WORDS)


# ---- Data ----
def curl_json(url, tries=4):
    last = None
    for i in range(tries):
        try:
            proc = subprocess.run(
                ["curl", "-fsS", "--retry", "0", "--max-time", "25", "-A", "Mozilla/5.0", url],
                capture_output=True, text=True, timeout=35)
            if proc.returncode != 0 or not proc.stdout.strip():
                raise RuntimeError((proc.stderr or "empty response").strip()[:200])
            return json.loads(proc.stdout)
        except Exception as e:  # noqa
            last = e
            time.sleep(min(12, 1.5 * (2 ** i)))
    raise DataError(f"fetch failed: {last}")


def _yahoo_chart(sym, interval="1m", rng="1d", prepost=False):
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval={interval}&range={rng}"
           f"&includePrePost={'true' if prepost else 'false'}")
    j = curl_json(url)
    res = (j.get("chart") or {}).get("result")
    if not res:
        raise DataError(f"no chart for {sym}")
    r = res[0]
    q = r["indicators"]["quote"][0]
    bars = []
    for i, ts in enumerate(r.get("timestamp") or []):
        o, h, l, c, v = (q[k][i] for k in ("open", "high", "low", "close", "volume"))
        if None in (o, h, l, c):
            continue
        bars.append(dict(t=ts, dt=datetime.fromtimestamp(ts, ET), o=o, h=h, l=l, c=c, v=v or 0))
    return r["meta"], bars


def chart(sym, interval="1m", rng="1d", prepost=False, *, yahoo_fetch=None, opener=None, pause=None, random_rng=None):
    """Alpaca OHLC over Yahoo volume. Yahoo's full bar is the fallback.

    IEX volume is not written onto the bar. If Yahoo has no volume to keep,
    this raises and does not return an IEX-volume series. Daily bars ask for
    the indicator window (a 20-day average on the 3-month chart, at least
    ~300 calendar days). Intraday bars stay on this range: a 5-day minute
    chart is not a year of minutes. run.py reaches prices only through here.
    """
    import alpaca_data

    alpaca_bars = None
    if alpaca_data.enabled():
        try:
            alpaca_bars = alpaca_data.trade_bars(
                sym, interval, rng, opener=opener, pause=pause, rng=random_rng,
            )
        except alpaca_data.AlpacaError as error:
            print(f"{sym} Alpaca failed ({error}). Using Yahoo.", flush=True)
            alpaca_bars = None
    fetch = yahoo_fetch or _yahoo_chart
    try:
        meta, bars = fetch(sym, interval, rng, prepost)
    except DataError:
        if alpaca_bars:
            print(f"{sym} Yahoo volume unavailable; not using IEX volume.", flush=True)
        raise
    if alpaca_bars:
        bars = alpaca_data.overlay_trade_bars(bars, alpaca_bars, daily=(interval == "1d"))
    if interval == "1d" and bars:
        import daily_bar_fill

        bars = daily_bar_fill.fill_trade_daily_bars(
            sym, bars, now_et(), alpaca_opener=opener, yahoo_opener=opener
        )
    if not bars:
        raise DataError(f"empty chart for {sym}")
    if interval == "1m":
        _archive_bars(sym, interval, rng, prepost, bars, "alpaca-ohlc+yahoo-volume" if alpaca_bars else "yahoo")
    return meta, bars


# ---- Archive of the 1-minute bars each run read (reproduction only; never read back by the engine) ----
ARCHIVE = os.environ.get("DT_BAR_ARCHIVE") or os.path.join(BOOK, "data", "archive")
ARCHIVE_KEEP_DAYS = 45
ARCHIVE_MAX_BYTES = 60 * 1024 * 1024
_archive_run = None


def _archive_bars(sym, interval, rng, prepost, bars, source):
    """Append one symbol's 1-minute bars, as returned to the engine, to this run's compact gzip file.

    One file per run per session day: data/archive/YYYY-MM-DD/HHMMSS.json.gz, a JSON object
    keyed by "SYM|interval|range|prepost". Only the latest session's bars are kept: the
    engine uses 1-minute bars only through session_bars(..., today). Each bar is
    [minute offset from the first bar, open, high, low, close, volume], prices rounded to
    4 decimals, with the first timestamp stored as "t0". Any failure is swallowed so
    archiving can never change a run.
    """
    global _archive_run
    if os.environ.get("DT_BAR_ARCHIVE_OFF") == "1":
        return
    try:
        import gzip
        now = now_et()
        if _archive_run is None:
            _archive_run = (now.date().isoformat(), now.strftime("%H%M%S"))
            _prune_archive(now.date())
        day, stamp = _archive_run
        folder = os.path.join(ARCHIVE, day)
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, stamp + ".json.gz")
        doc = {}
        if os.path.exists(path):
            with gzip.open(path, "rt", encoding="utf-8") as fh:
                doc = json.load(fh)
        kept = list(bars)
        if kept:
            last_day = kept[-1]["dt"].date() if "dt" in kept[-1] else datetime.fromtimestamp(kept[-1]["t"], ET).date()
            kept = [b for b in kept if (b["dt"].date() if "dt" in b else datetime.fromtimestamp(b["t"], ET).date()) == last_day]
        t0 = int(kept[0]["t"]) if kept else None
        doc[f"{sym}|{interval}|{rng}|{int(bool(prepost))}"] = {
            "source": source,
            "t0": t0,
            "bars": [[int((int(b["t"]) - t0) // 60), round(b["o"], 4), round(b["h"], 4), round(b["l"], 4), round(b["c"], 4),
                      int(b["v"] or 0)] for b in kept],
        }
        tmp = path + ".tmp"
        with gzip.open(tmp, "wt", encoding="utf-8", compresslevel=9) as fh:
            json.dump(doc, fh, separators=(",", ":"))
        os.replace(tmp, path)
    except Exception:
        pass


def _prune_archive(today):
    """Drop session folders older than ARCHIVE_KEEP_DAYS, then the oldest folders while over ARCHIVE_MAX_BYTES."""
    import shutil
    if not os.path.isdir(ARCHIVE):
        return
    days = sorted(d for d in os.listdir(ARCHIVE) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d))
    for d in days:
        try:
            if (today - date.fromisoformat(d)).days > ARCHIVE_KEEP_DAYS:
                shutil.rmtree(os.path.join(ARCHIVE, d), ignore_errors=True)
        except ValueError:
            continue
    days = sorted(d for d in os.listdir(ARCHIVE) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d))
    def size():
        return sum(os.path.getsize(os.path.join(r, f)) for r, _ds, fs in os.walk(ARCHIVE) for f in fs)
    while len(days) > 1 and size() > ARCHIVE_MAX_BYTES:
        shutil.rmtree(os.path.join(ARCHIVE, days.pop(0)), ignore_errors=True)


def screener(scr, count=100):
    try:
        j = curl_json(f"https://query1.finance.yahoo.com/v1/finance/screener/predefined/saved?scrIds={scr}&count={count}")
        return j["finance"]["result"][0]["quotes"]
    except Exception:
        return []


def session_bars(bars, d, end=None):
    st = session_times(d)
    return [b for b in bars if st["open"] <= b["dt"] < st["close"] and (end is None or b["dt"] < end)]


def vwap_series(bars):
    pv = vv = 0.0
    out = []
    for b in bars:
        tp = (b["h"] + b["l"] + b["c"]) / 3
        pv += tp * b["v"]; vv += b["v"]
        out.append(pv / vv if vv else tp)
    return out


def five_min(bars):
    """Aggregate 1m regular-session bars into 5m bars keyed by bucket start."""
    out = {}
    for b in bars:
        k = b["dt"].replace(minute=b["dt"].minute - b["dt"].minute % 5, second=0)
        x = out.get(k)
        if not x:
            out[k] = dict(dt=k, o=b["o"], h=b["h"], l=b["l"], c=b["c"], v=b["v"], n=1)
        else:
            x["h"] = max(x["h"], b["h"]); x["l"] = min(x["l"], b["l"]); x["c"] = b["c"]; x["v"] += b["v"]; x["n"] += 1
    return [out[k] for k in sorted(out)]


# ---- Ledger ----
def load_json(p, default=None):
    try:
        with open(p) as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def save_json(p, obj):
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=2)
        f.write("\n")
    os.replace(tmp, p)


def money(x):
    return f"-${abs(x):,.2f}" if x < 0 else f"${x:,.2f}"


def safe_note_text(message):
    """Short text safe to print or store. Never a key, header, or blocked name."""
    raw = str(message or "")
    try:
        import alpaca_data
        raw = alpaca_data.redact(raw)
    except Exception:
        pass
    if public_blocked(raw):
        return "quote source unavailable"
    lowered = raw.lower()
    if any(mark in lowered for mark in ("authorization", "apca-api", "api-key", "api_key", "bearer ", "cookie:")):
        return "quote source unavailable"
    return " ".join(raw.split())[:240] or "quote source unavailable"


def _log_entry(ledger, day):
    """Today's daily-log row, creating a stub so a note has a place to land."""
    today = day.isoformat() if hasattr(day, "isoformat") else str(day)[:10]
    log = ledger.setdefault("dailyLog", [])
    entry = next((e for e in log if isinstance(e, dict) and e.get("date") == today), None)
    if entry is None:
        equity = (ledger.get("balances") or {}).get("equity", (ledger.get("account") or {}).get("startingEquity", 0))
        entry = dict(date=today, trades=0, wins=0, losses=0, pnl=0, pnlPct=0.0, totalR=0, avgR=None,
                     equityStart=equity, equityEnd=equity, processScore=None, violations=[], dataNotes=[],
                     blockedSignals=0, halted=False, partialSession=False)
        log.append(entry)
    return entry


def _cap_notes(notes):
    """Keep the latest outage lines and the latest structured symbol notes."""
    text = [n for n in notes if isinstance(n, str)]
    structured = [n for n in notes if not isinstance(n, str)]
    return text[-5:] + structured[-50:]


def note_data_failure(message):
    """Record a quote outage on today's daily log and leave the prior as-of stamp alone."""
    text = safe_note_text(message)
    L = load_json(LEDGER)
    if not L:
        print(f"DATA_UNAVAILABLE {text}")
        return
    now = now_et()
    note = f"{now.isoformat(timespec='seconds')} data unavailable: {text}"
    entry = _log_entry(L, now.date())
    notes = list(entry.get("dataNotes") or [])
    if note not in notes:
        notes.append(note)
    entry["dataNotes"] = _cap_notes(notes)
    L.setdefault("events", []).append(dict(at=now.isoformat(timespec="seconds"), type="data_error", note=text))
    save_json(LEDGER, L)
    write_ledger_md(L)


def public_symbol(symbol):
    """Ticker safe to store. A blocked name is not written into the book."""
    text = str(symbol or "").strip()
    if not text or public_blocked(text):
        return "redacted"
    return text


def record_symbol_fetch_failure(ledger, day, symbol, start_ts, end_ts, open_position, at):
    """One symbol's bar fetch failed. Structured so a scorecard can flag it.

    The note is the symbol, the unprocessed window, and whether a position was
    open. It does not include the error text, so a key or header cannot land here.
    The same symbol and window start updates in place while the cursor is held.
    """
    start = datetime.fromtimestamp(int(start_ts), ET).isoformat(timespec="seconds")
    end = datetime.fromtimestamp(int(end_ts), ET).isoformat(timespec="seconds")
    note = {
        "kind": "symbol_bar_fetch_failed",
        "symbol": public_symbol(symbol),
        "windowStart": start,
        "windowEnd": end,
        "openPosition": bool(open_position),
        "at": at.isoformat(timespec="seconds"),
    }
    entry = _log_entry(ledger, day)
    day_state = ledger.get("day") or {}
    if day_state.get("date") == entry.get("date") and entry.get("processScore") is None:
        entry["trades"] = day_state.get("trades", 0)
        entry["wins"] = day_state.get("wins", 0)
        entry["losses"] = day_state.get("losses", 0)
        entry["pnl"] = day_state.get("realizedPnl", 0.0)
        entry["halted"] = bool(day_state.get("halted"))
    notes = list(entry.get("dataNotes") or [])
    for index, existing in enumerate(notes):
        if (isinstance(existing, dict)
                and existing.get("kind") == note["kind"]
                and existing.get("symbol") == note["symbol"]
                and existing.get("windowStart") == note["windowStart"]
                and existing.get("openPosition") == note["openPosition"]):
            notes[index] = note
            break
    else:
        notes.append(note)
    entry["dataNotes"] = _cap_notes(notes)
    return note


def format_data_note(note):
    """One ledger.md cell. Structured notes stay free of request text."""
    if isinstance(note, str):
        return note.replace("|", "/")
    if isinstance(note, dict) and note.get("kind") == "symbol_bar_fetch_failed":
        state = "open position" if note.get("openPosition") else "no open position"
        return (f"{note.get('symbol')} 1-minute bars failed "
                f"{note.get('windowStart')} to {note.get('windowEnd')} ({state})")
    return "data note"


def _buying_power_line(ledger):
    """One ledger.md line. Cash only when the forward multiple is 1."""
    balances = ledger.get("balances") or {}
    forward = sizing_policy(ledger, None)
    if forward["bp_multiple"] <= 1:
        amount = balances.get("buyingPower")
        if amount is None:
            amount = balances.get("cash", balances.get("equity", 0))
        return (
            f"- Paper buying power is cash only ({money(amount)}). "
            "Notional cannot exceed cash. No leverage."
        )
    multiple = forward["bp_multiple"]
    equity = balances.get("equity") or 0
    return (
        f"- Paper intraday buying power: {multiple:.0f}x equity = {money(equity * multiple)}. "
        "This is the prior schedule, before the cash-only rule."
    )


def write_ledger_md(L):
    b = L["balances"]; d = L.get("day") or {}
    lines = ["# Paper day-trade book (private)", "",
             "Paper only: no broker, no live orders, no money. Informational only, not financial advice. "
             "Separate from the swing-stock book and the crypto sleeve. Rules: `rules.md`.", "",
             "## Book", "",
             f"- Created **{L['account']['createdAt']}** (no trades simulated from bars before this time).",
             f"- Starting equity **{money(L['account']['startingEquity'])}**. Equity **{money(b['equity'])}** "
             f"({b['versusStartPct']:+.2f}% vs start). Cash {money(b['cash'])}.",
             _buying_power_line(L),
             f"- As of {b['asOfEt']}.",
             ]
    lines.extend(_gate_lines(L))
    lines += ["",
             "## Today", "",
             f"- Session {d.get('date', '-')}: trades {d.get('trades', 0)}/{R['max_trades']}, realized {money(d.get('realizedPnl', 0))}, "
             f"halted: {'yes' if d.get('halted') else 'no'}. Last bar processed: {d.get('lastProcessedBarEt') or '-'}.", ""]
    lines += ["## Open positions", ""]
    if L["openPositions"]:
        lines += ["| Symbol | Side | Setup | Qty | Entry | Stop | Target | Opened |", "|---|---|---|---:|---:|---:|---:|---|"]
        for p in L["openPositions"]:
            lines.append(f"| {p['symbol']} | {p['side']} | {p['setup']} | {p['qty']} | {p['entry']:.2f} | {p['stop']:.2f} | {p['target']:.2f} | {p['openedEt']} |")
    else:
        lines.append("None. The book is flat.")
    lines += ["", "## Closed trades (latest 20)", ""]
    if L["closedTrades"]:
        lines += ["| Date | Symbol | Side | Setup | Qty | Entry | Exit | Reason | P&L | R |", "|---|---|---|---|---:|---:|---:|---|---:|---:|"]
        for t in L["closedTrades"][-20:]:
            lines.append(f"| {t['date']} | {t['symbol']} | {t['side']} | {t['setup']} | {t['qty']} | {t['entry']:.2f} | {t['exit']:.2f} | {t['exitReason']} | {money(t['pnl'])} | {t['r']:+.2f} |")
    else:
        lines.append("None yet.")
    lines += ["", "## Daily log and process score", "",
              "Process score is 0-10 rule adherence, graded separately from P&L.", ""]
    if L["dailyLog"]:
        lines += ["| Date | Trades | W/L | Day P&L | Equity | Process | Rolling process (5d) |", "|---|---:|---:|---:|---:|---:|---:|"]
        for i, e in enumerate(L["dailyLog"]):
            scored = [x["processScore"] for x in L["dailyLog"][max(0, i - 4):i + 1] if isinstance(x.get("processScore"), (int, float))]
            score = e.get("processScore")
            score_s = f"{score}/10" if isinstance(score, (int, float)) else "—"
            roll = f"{sum(scored)/len(scored):.1f}" if scored else "—"
            lines.append(f"| {e['date']} | {e['trades']} | {e['wins']}/{e['losses']} | {money(e['pnl'])} | {money(e['equityEnd'])} | {score_s} | {roll} |")
            for note in (e.get("dataNotes") or [])[-1:]:
                lines.append(f"| {e['date']} data | | | | | | {format_data_note(note)} |")
    else:
        lines.append("No completed sessions yet.")
    with open(os.path.join(BOOK, "ledger.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
