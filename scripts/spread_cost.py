#!/usr/bin/env python3
"""Corwin-Schultz half-spread and the frozen small-cap per-side cost.

Paper / simulated research only. Formulas are the ones fixed in
paper-trading/practice/backtests/smallcap-costmodel-1226/PREREG.md.
This module does not place orders, change a swing gate, or invent a
parameter that the spec does not name.

S&P 500 membership, when needed, is the same Wikipedia constituents table
the screener already reads. A successful validated read is cached with a
UTC fetchedAt and source. The committed cache file is rewritten only when
the membership symbol set changes. A matching live list is treated as
fresh for that run; lastVerifiedAt is stored beside the cache so the
max-age check can use a verification that does not dirty the committed
file. A live list that differs from the previous valid cache by more than
MAX_MEMBERSHIP_DIFF symbols is rejected. A failed or rejected read may
use that cache when it is fresh and valid. A book list is never
membership. Unknown membership does not take the large-cap cost path.
"""

from __future__ import annotations

import math
import re
import urllib.error
import urllib.request
import json
import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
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
SP500_MIN_COUNT = 480
SP500_MAX_COUNT = 520
SP500_REQUIRED_MEMBERS = frozenset({"AAPL", "MSFT", "BRK-B"})
SP500_CACHE_MAX_AGE_DAYS = 14
SP500_CACHE_SOURCE = "wikipedia"
# Adds plus removes versus the previous valid cache. A larger live diff is
# treated as an unvalidated list.
MAX_MEMBERSHIP_DIFF = 20

_SP500_CACHE = None
_SP500_CACHE_FAILED = False
SP500_DISK_CACHE = Path(__file__).resolve().parents[1] / "stocks" / "paper" / "sp500-members.json"
EXIT_FALLBACK_COST = 0.01  # 1.00% per side when no cost_side can be estimated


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
    """S20: mean of valid S values in the last 20 sessions only.

    Sessions older than those 20 are ignored, even when a later session is
    invalid. Fewer than 15 valid values in that window is missing.
    """
    window = list(spreads or [])[-WINDOW:]
    valid = [value for value in window if value is not None and math.isfinite(value)]
    if len(valid) < MIN_VALID_S:
        return None
    return sum(valid) / len(valid)


def half_spread_h(highs, lows):
    """h = S20 / 2 on the bars supplied, which must end at the prior close."""
    if not highs or not lows or len(highs) != len(lows):
        return None
    # One extra prior bar lets the first session in the 20-day window form an S.
    start = max(0, len(highs) - (WINDOW + 1))
    spreads = daily_spreads(highs[start:], lows[start:])
    s20 = mean_spread_20(spreads[1:] if spreads else [])
    if s20 is None:
        return None
    return s20 / 2.0


def sigma20(closes):
    """Sample stdev of close-to-close log returns in the last 20 sessions.

    Uses the returns that exist in that window. Fewer than 15 returns is missing.
    """
    values = [_finite_positive(close) for close in closes or []]
    if any(value is None for value in values) or len(values) < MIN_VALID_S + 1:
        return None
    window = values[-(WINDOW + 1):]
    returns = [math.log(window[i] / window[i - 1]) for i in range(1, len(window))]
    if len(returns) < MIN_VALID_S:
        return None
    mean = sum(returns) / len(returns)
    variance = sum((item - mean) ** 2 for item in returns) / (len(returns) - 1)
    return math.sqrt(variance)


def median_dollar_volume(closes, volumes, window=WINDOW):
    """Median of close x volume over the last `window` sessions.

    At least 15 valid sessions are required. A short window uses the sessions
    that exist. Missing or non-finite volume makes the median missing.
    """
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
    sample = dollars[-window:]
    needed = MIN_VALID_S if window >= WINDOW else window
    if len(sample) < needed:
        return None
    sample = sorted(sample)
    mid = len(sample) // 2
    if len(sample) % 2:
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


def adv_is_usable(adv_usd):
    """True only when ADV is a positive finite number."""
    try:
        adv = float(adv_usd)
    except (TypeError, ValueError):
        return False
    return math.isfinite(adv) and adv > 0


def adv_share_cap(adv_usd, price):
    """shares <= 1% of ADV20_$ / price. None when ADV or price is missing."""
    price = _finite_positive(price)
    if price is None or not adv_is_usable(adv_usd):
        return None
    return int(math.floor(ADV_CAP_FRACTION * float(adv_usd) / price))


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
    median of close x volume on the same sessions. The PREREG minimum is at
    least 15 valid values in the last 20 sessions. Missing inputs leave
    cost_side as None. The caller must hold or skip the fill. The 0.10% floor
    is applied only after a complete estimate exists.
    """
    rows = prior_session_rows(series, day)
    highs = [row[1].get("high") for row in rows]
    lows = [row[1].get("low") for row in rows]
    closes = [row[1].get("close") for row in rows]
    volumes = [row[1].get("volume") for row in rows]
    h = half_spread_h(highs, lows)
    sigma = sigma20(closes)
    adv = None
    if volumes and all(volume is not None for volume in volumes[-WINDOW:]):
        adv = median_dollar_volume(closes, volumes)
    rate = cost_side(h, sigma, order_usd, adv)
    stress_a, stress_b = stress_figures(rate)
    return {
        "h": h,
        "sigma20": sigma,
        "adv20": adv,
        "cost_side": rate,
        "stressA": stress_a,
        "stressB": stress_b,
        "eligible": rate is not None,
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


def cache_path():
    override = os.environ.get("SP500_CACHE_PATH")
    return Path(override) if override else SP500_DISK_CACHE


def verified_stamp_path():
    """Sidecar for lastVerifiedAt. Not part of the committed cache file."""
    path = cache_path()
    return path.with_name(path.name + ".verified")


def validate_sp500_members(symbols):
    """Normalized members when the list looks like a full S&P 500 set."""
    listed = _normalized_members(symbols) if isinstance(symbols, (list, tuple, set)) else None
    if not listed:
        return None
    if not (SP500_MIN_COUNT <= len(listed) <= SP500_MAX_COUNT):
        return None
    if not SP500_REQUIRED_MEMBERS <= listed:
        return None
    return listed


def _parse_fetched_at(raw):
    text = str(raw or "").strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        return None
    if moment.tzinfo is None:
        return None
    return moment.astimezone(timezone.utc)


def _utc_stamp(moment=None):
    stamp = moment or datetime.now(timezone.utc)
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _read_cache_payload():
    path = cache_path()
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, TypeError, UnicodeDecodeError):
        return None
    return payload if isinstance(payload, dict) else None


def read_sp500_cached_members():
    """Validated cached symbols, ignoring freshness. None when the cache is invalid."""
    payload = _read_cache_payload()
    if payload is None:
        return None
    listed = validate_sp500_members(payload.get("symbols"))
    if not listed:
        return None
    source = payload.get("source")
    if not isinstance(source, str) or not source.strip():
        return None
    if _parse_fetched_at(payload.get("fetchedAt")) is None:
        return None
    return listed


def _verified_at():
    path = verified_stamp_path()
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, TypeError, UnicodeDecodeError):
        return None
    if not isinstance(payload, dict):
        return None
    return _parse_fetched_at(payload.get("lastVerifiedAt"))


def write_last_verified_at(moment=None):
    """Record a successful live match without rewriting the committed cache."""
    path = verified_stamp_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"lastVerifiedAt": _utc_stamp(moment)}
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)
    return True


def _freshness_stamp(payload):
    fetched = _parse_fetched_at((payload or {}).get("fetchedAt"))
    verified = _verified_at()
    if fetched is None:
        return verified
    if verified is None:
        return fetched
    return max(fetched, verified)


def read_sp500_disk_cache(now=None):
    """Fresh validated S&P list, or None when the cache is missing, stale, or invalid.

    Freshness is the later of the committed fetchedAt and the sidecar
    lastVerifiedAt. A live list that matches the cache is treated as fresh
    by the loader and does not rewrite the committed file.
    """
    payload = _read_cache_payload()
    if payload is None:
        return None
    listed = validate_sp500_members(payload.get("symbols"))
    if not listed:
        return None
    source = payload.get("source")
    if not isinstance(source, str) or not source.strip():
        return None
    fetched = _freshness_stamp(payload)
    if fetched is None:
        return None
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    else:
        current = current.astimezone(timezone.utc)
    if fetched > current + timedelta(minutes=5):
        return None
    if current - fetched > timedelta(days=SP500_CACHE_MAX_AGE_DAYS):
        return None
    return listed


def membership_diff(previous, current):
    """Adds plus removes between two membership sets."""
    left = set(previous or [])
    right = set(current or [])
    return len(left.symmetric_difference(right))


def accept_live_sp500_members(found):
    """Accept a validated live list, or reject it when the cache diff is too large.

    With no previous valid cache the diff guard does not apply. A rejected
    list does not overwrite the cache. The caller then falls back like an
    unvalidated read: fresh cache if valid, otherwise None.
    """
    listed = validate_sp500_members(found)
    if not listed:
        return None
    previous = read_sp500_cached_members()
    if previous is not None:
        diff = membership_diff(previous, listed)
        if diff > MAX_MEMBERSHIP_DIFF:
            print(
                "S&P membership diff "
                + str(diff)
                + " exceeds MAX_MEMBERSHIP_DIFF "
                + str(MAX_MEMBERSHIP_DIFF)
                + "; rejecting live list and keeping the previous cache.",
                flush=True,
            )
            return None
        if set(previous) == set(listed):
            write_last_verified_at()
            return listed
    write_sp500_disk_cache(listed)
    write_last_verified_at()
    return listed


def write_sp500_disk_cache(symbols, source=SP500_CACHE_SOURCE, fetched_at=None):
    listed = validate_sp500_members(symbols)
    if not listed:
        return False
    path = cache_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "fetchedAt": fetched_at or _utc_stamp(),
        "source": str(source or SP500_CACHE_SOURCE),
        "symbols": sorted(listed),
    }
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)
    return True


def load_sp500_symbols(opener=None, html=None):
    """Current S&P 500 members from Wikipedia, else a fresh validated cache.

    A successful validated read is written to the cache only when the symbol
    set changed. A matching live list leaves the committed file byte-identical
    and records lastVerifiedAt beside it. A live list that fails validation
    or the membership diff guard is treated as unvalidated: use the fresh
    cache if it is valid, otherwise None. A book list is never membership.
    """
    global _SP500_CACHE, _SP500_CACHE_FAILED
    if html is not None:
        found = validate_sp500_members(parse_sp500_symbols(html))
        if not found:
            return None
        accepted = accept_live_sp500_members(found)
        if accepted:
            return set(accepted)
        cached = read_sp500_disk_cache()
        return set(cached) if cached else None
    if _SP500_CACHE is not None:
        return set(_SP500_CACHE)
    if not _SP500_CACHE_FAILED:
        try:
            request = urllib.request.Request(SP_URL, headers={"User-Agent": WIKI_UA, "Accept": "text/html"})
            opener = opener or urllib.request.build_opener()
            with opener.open(request, timeout=20) as response:
                payload = response.read().decode("utf-8", "replace")
            found = validate_sp500_members(parse_sp500_symbols(payload))
            accepted = accept_live_sp500_members(found) if found else None
            if accepted:
                _SP500_CACHE = set(accepted)
                return set(_SP500_CACHE)
        except (urllib.error.URLError, TimeoutError, OSError, ValueError):
            pass
        _SP500_CACHE_FAILED = True
    cached = read_sp500_disk_cache()
    if cached:
        _SP500_CACHE = set(cached)
        return set(_SP500_CACHE)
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


def normalize_member_symbol(symbol):
    """S&P tickers use '-' for share classes: BRK.B and BRK-B are the same name."""
    return str(symbol or "").strip().upper().replace(".", "-")


def _normalized_members(members):
    if members is None:
        return None
    found = set()
    for item in members:
        symbol = normalize_member_symbol(item)
        if symbol:
            found.add(symbol)
    return found


def membership_lists(book=None, members=None):
    """Validated live membership only. A book.sp500Symbols list is ignored."""
    complete = validate_sp500_members(members) if members is not None else None
    return complete, None


def membership_status(record, book=None, members=None):
    """'member', 'nonmember', or 'unknown'.

    Only a validated live list or a fresh, valid cache counts. A
    book.sp500Symbols list, even with 400 or more entries, is ignored.
    """
    complete, _partial = membership_lists(book, members)
    if complete is None:
        cached = read_sp500_disk_cache()
        complete = cached
    if complete is None:
        return "unknown"
    symbol = normalize_member_symbol((record or {}).get("symbol"))
    return "member" if symbol in complete else "nonmember"


def uses_large_cap_path(record, book=None, members=None):
    """True only when a validated live list or a fresh cache confirms membership.

    Flags, a book list, and a partial list cannot grant or remove membership.
    Unknown membership is not treated as large-cap and is not treated as small-cap.
    """
    return membership_status(record, book, members) == "member"
