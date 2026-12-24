"""Shared swing fill and exit prices.

Ledger settlement and the picks journal both call these helpers, so the two
books cannot drift. Prices are the raw OHLC prices. Slippage is not folded
into the fill or the exit; settlement debits it as a separate cash cost.

Buy limit: fills when the session low is at or below the limit. The fill
price is min(open, limit), including a gap through the limit at the open.

Stop: exits at min(open, stop). A gap down through the stop exits at the open.
Target: exits at max(open, target). A gap through the target exits at the open.
On a fill bar that opened above the limit, the target needs the close and the
exit price is the target, not the open. Stop wins when both are touched.
"""

from __future__ import annotations


def limit_fill_price(bar, limit):
    """Fill price for a working buy limit, or None when the session does not touch it."""
    if bar["low"] > limit:
        return None
    return min(bar["open"], limit)


def exit_fill(bar, stop, target, from_above):
    """Stop or target exit. Returns (reason, price), or (None, None) when neither hits.

    reason is "stop" or "target". from_above is the fill-bar rule: the open was
    above the limit, so the high is not a target and the exit is the target.
    """
    hit_stop = bar["low"] <= stop
    hit_target = bar["close"] >= target if from_above else bar["high"] >= target
    if hit_stop:
        return "stop", min(bar["open"], stop)
    if hit_target:
        if from_above:
            return "target", target
        return "target", max(bar["open"], target)
    return None, None
