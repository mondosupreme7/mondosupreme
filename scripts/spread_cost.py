#!/usr/bin/env python3
"""Corwin-Schultz half-spread and the frozen small-cap per-side cost.

Paper / simulated research only. Formulas are the ones fixed in
paper-trading/practice/backtests/smallcap-costmodel-1226/PREREG.md.
This module does not place orders, change a swing gate, or invent a
parameter that the spec does not name.

S&P 500 membership, when needed, is the same Wikipedia constituents table
the screener already reads. A failed read returns None so the caller can
keep the existing large-cap cost path.
"""

from __future__ import annotations

import math
import re
import urllib.error
import urllib.request
from datetime import date
# Frozen PREREG values. Do not retune here.
K_HALF_SPREAD = 1.5
FLOOR = 0.001  # 0.10% per side
IMPACT_COEF = 0.10
WINDOW = 20
MIN_VALID_S = 15
STRESS_A = 1.5
STRESS_B = 2.0
ADV_CAP_FRACTION = 0.01
CS_DENOM = 3.0 - 2.0 * math.sqrt(2.0)

SP_URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
WIKI_UA = "MondosupremeStocks/1.0 (universe refresh; +https://mondosupreme.com/stocks/)"
SP500_MIN = 400

_SP500_CACHE = None
_SP500_CACHE_FAILED = False


def _finite_positive(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number) or number <= 0:
        return None
    return number


def corwin_schultz_spread(high_t, low_t, high_next, low_next):
    """Two-day Corwin-Schultz S. Negative S is set to 0. None if inputs fail."""
    h0 = _finite_positive(high_t)
    l0 = _finite_positive(low_t)
    h1 = _finite_positive(high_next)
    l1 = _finite_positive(low_next)
    if None in (h0, l0, h1, l1) or h0 < l0 or h1 < l1:
        return None
    beta = math.log(h0 / l0) ** 2 + math.log(h1 / l1) ** 2
    gamma = math.log(max(h0, h1) / min(l0, l1)) ** 2
    alpha = (math.sqrt(2.0 * beta) - math.sqrt(beta)) / CS_DENOM - math.sqrt(gamma / CS_DENOM)
    spread = 2.0 * (math.exp(alpha) - 1.0) / (1.0 + math.exp(alpha))
    if not math.isfinite(spread):
        return None
    return 0.0 if spread < 0 else spread


def daily_spreads(highs, lows):
    """S for each session after the first. Index 0 is unused, matching a 2-day pair."""
    if highs is None or lows is None or len(highs) != len(lows):
        return []
    out = [None]
    for index in range(1, len(highs)):
        out.append(corwin_schultz_spread(highs[index - 1], lows[index - 1], highs[index], lows[index]))
    return out


def mean_spread_20(spreads):
    """S20: mean of up to 20 daily S values. Needs at least 15 valid values."""
    valid = [value for value in spreads if value is not None and math.isfinite(value)]
    window = valid[-WINDOW:]
    if len(window) < MIN_VALID_S:
        return None
    return sum(window) / len(window)


def half_spread_h(highs, lows):
    """h = S20 / 2 on the bars supplied, which must end at the prior close."""
    spreads = daily_spreads(highs, lows)
    # Drop the leading None so the mean is over daily S values only.
    s20 = mean_spread_20(spreads[1:] if spreads else [])
    if s20 is None:
        return None
    return s20 / 2.0


def sigma20(closes):
    """Sample stdev of 20 close-to-close log returns. Needs 21 closes."""
    values = [_finite_positive(close) for close in closes or []]
    if any(value is None for value in values) or len(values) < WINDOW + 1:
        return None
    window = values[-(WINDOW + 1):]
    returns = [math.log(window[i] / window[i - 1]) for i in range(1, len(window))]
    if len(returns) < WINDOW:
        return None
    mean = sum(returns) / len(returns)
    variance = sum((item - mean) ** 2 for item in returns) / (len(returns) - 1)
    return math.sqrt(variance)


def median_dollar_volume(closes, volumes, window=WINDOW):
    """Median of close x volume over `window` sessions. None if the window is short."""
    if closes is None or volumes is None or len(closes) != len(volumes):
        return None
    dollars = []
    for close, volume in zip(closes, volumes):
        price = _finite_positive(close)
        try:
            shares = float(volume)
        except (TypeError, ValueError):
            return None
        if price is None or not math.isfinite(shares) or shares < 0:
            return None
        dollars.append(price * shares)
    if len(dollars) < window:
        return None
    sample = sorted(dollars[-window:])
    mid = window // 2
    if window % 2:
        return sample[mid]
    return (sample[mid - 1] + sample[mid]) / 2.0


def impact_term(sigma, order_usd, adv_usd):
    """impact = 0.10 x sigma20 x sqrt(order_$ / ADV20_$)."""
    if sigma is None or order_usd is None or adv_usd is None:
        return None
    try:
        sigma = float(sigma)
        order_usd = float(order_usd)
        adv_usd = float(adv_usd)
    except (TypeError, ValueError):
        return None
    if not all(math.isfinite(value) for value in (sigma, order_usd, adv_usd)):
        return None
    if sigma < 0 or order_usd < 0 or adv_usd <= 0:
        return None
    return IMPACT_COEF * sigma * math.sqrt(order_usd / adv_usd)


def cost_side(h, sigma, order_usd, adv_usd):
    """cost_side = max(0.10%, 1.5 x h + impact). None if an input is missing."""
    if h is None:
        return None
    impact = impact_term(sigma, order_usd, adv_usd)
    if impact is None:
        return None
    try:
        half = float(h)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(half) or half < 0:
        return None
    return max(FLOOR, K_HALF_SPREAD * half + impact)


def stress_figures(rate):
    """Stress A = 1.5 x cost_side, Stress B = 2.0 x cost_side. Equity does not use these."""
    if rate is None:
        return None, None
    value = float(rate)
    return STRESS_A * value, STRESS_B * value


def adv_share_cap(adv_usd, price):
    """shares <= 1% of ADV20_$ / price. None when ADV or price is missing."""
    price = _finite_positive(price)
    try:
        adv = float(adv_usd)
    except (TypeError, ValueError):
        return None
    if price is None or not math.isfinite(adv) or adv <= 0:
        return None
    return int(math.floor(ADV_CAP_FRACTION * adv / price))


def prior_session_rows(series, day):
    """Bars with session date strictly before `day`, oldest first."""
    if not isinstance(series, dict):
        return []
    rows = []
    for key, bar in series.items():
        if not isinstance(bar, dict):
            continue
        try:
            session = date.fromisoformat(str(key)[:10])
        except ValueError:
            continue
        if session < day:
            rows.append((session, bar))
    rows.sort(key=lambda item: item[0])
    return rows


def estimate_from_prior_bars(series, day, order_usd):
    """h, sigma20, ADV20_$, and cost_side from bars ending at the prior close.

    Split-adjusted OHLC is used for Corwin-Schultz and sigma. ADV20_$ is the
    median of close x volume on the same 20 sessions. Missing inputs return
    None fields; the caller then uses the 0.10% floor.
    """
    rows = prior_session_rows(series, day)
    highs = [row[1].get("high") for row in rows]
    lows = [row[1].get("low") for row in rows]
    closes = [row[1].get("close") for row in rows]
    volumes = [row[1].get("volume") for row in rows]
    h = half_spread_h(highs, lows) if len(rows) >= MIN_VALID_S + 1 else None
    sigma = sigma20(closes)
    adv = None
    if volumes and all(volume is not None for volume in volumes[-WINDOW:]):
        adv = median_dollar_volume(closes, volumes)
    rate = cost_side(h, sigma, order_usd, adv) if h is not None else None
    if rate is None:
        rate = FLOOR
    stress_a, stress_b = stress_figures(rate)
    return {
        "h": h,
        "sigma20": sigma,
        "adv20": adv,
        "cost_side": rate,
        "stressA": stress_a,
        "stressB": stress_b,
    }


def _symbol_from_cell(cell):
    href = re.search(
        r"https://www\.(?:nyse\.com/quote/(?:XNYS|XNAS|ARCX):|nasdaq\.com/market-activity/stocks/)([A-Za-z0-9.\-]+)",
        cell or "",
    )
    raw = href.group(1) if href else re.sub(r"<[^>]+>", "", str(cell or ""))
    text = raw.replace(".", "-").strip().upper()
    if re.fullmatch(r"[A-Z]{1,5}(?:-[A-Z])?", text):
        return text
    return ""


def parse_sp500_symbols(html):
    """Tickers from the Wikipedia S&P 500 constituents table."""
    match = re.search(r'<table\b[^>]*id="constituents"[^>]*>(.*?)</table>', html or "", re.S | re.I)
    if not match:
        return []
    found = []
    seen = set()
    for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", match.group(1), re.S | re.I):
        cells = re.findall(r"<td\b[^>]*>(.*?)</td>", row, re.S | re.I)
        if not cells:
            continue
        symbol = _symbol_from_cell(cells[0])
        if not symbol or symbol in seen:
            continue
        seen.add(symbol)
        found.append(symbol)
    return found


def load_sp500_symbols(opener=None, html=None):
    """Current S&P 500 members from the screener's Wikipedia source.

    Returns a set, or None when the table cannot be read. A None result
    means membership is unknown.
    """
    global _SP500_CACHE, _SP500_CACHE_FAILED
    if html is not None:
        found = parse_sp500_symbols(html)
        return set(found) if len(found) >= SP500_MIN else None
    if _SP500_CACHE is not None:
        return set(_SP500_CACHE)
    if _SP500_CACHE_FAILED:
        return None
    try:
        request = urllib.request.Request(SP_URL, headers={"User-Agent": WIKI_UA, "Accept": "text/html"})
        opener = opener or urllib.request.build_opener()
        with opener.open(request, timeout=20) as response:
            payload = response.read().decode("utf-8", "replace")
        found = parse_sp500_symbols(payload)
        if len(found) < SP500_MIN:
            _SP500_CACHE_FAILED = True
            return None
        _SP500_CACHE = set(found)
        return set(_SP500_CACHE)
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        _SP500_CACHE_FAILED = True
        return None


def reset_sp500_cache():
    global _SP500_CACHE, _SP500_CACHE_FAILED
    _SP500_CACHE = None
    _SP500_CACHE_FAILED = False


def record_flag_is_sp500(record):
    """Explicit per-order / per-symbol flag. None when the record does not say."""
    if not isinstance(record, dict):
        return None
    for key in ("sp500", "inSp500", "largeCap"):
        if key not in record:
            continue
        value = record[key]
        if isinstance(value, bool):
            return value
        text = str(value).strip().lower()
        if text in {"1", "true", "yes", "sp500", "large-cap", "largecap"}:
            return True
        if text in {"0", "false", "no", "non-sp500", "small-cap", "smallcap"}:
            return False
    path = str(record.get("costPath") or "").strip().lower()
    if path in {"large-cap", "largecap", "sp500"}:
        return True
    if path in {"small-cap", "smallcap", "non-sp500"}:
        return False
    return None


def uses_large_cap_path(record, book=None, members=None):
    """True when this name stays on the existing 0.05%/side path.

    Order of decision: explicit flag, book.sp500Symbols, loaded membership,
    then the large-cap default when membership is unknown.
    """
    flag = record_flag_is_sp500(record)
    if flag is not None:
        return flag
    symbol = str((record or {}).get("symbol") or "").upper()
    listed = None
    if isinstance(book, dict) and isinstance(book.get("sp500Symbols"), (list, tuple, set)):
        listed = {str(item).upper() for item in book["sp500Symbols"]}
    elif members is not None:
        listed = {str(item).upper() for item in members}
    if listed is None:
        return True
    return symbol in listed
