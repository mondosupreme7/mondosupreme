#!/usr/bin/env python3
"""Public paper-buy feed at stocks/buys.json.

Paper only. One entry is appended when a swing fill, a day-trade entry, or a
crypto spot buy is confirmed. Expired, canceled, and unfilled orders are not
entries. Exits are not entries. Re-recording a fill that is already in the
file does not rewrite it.
"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

EASTERN = ZoneInfo("America/New_York")
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PATH = ROOT / "stocks" / "buys.json"
MAX_RECENT = 20
PREFIX = {"swing": "sw", "day-trade": "dt", "crypto": "cr"}
SIDES = {"swing": {"long"}, "day-trade": {"long", "short"}, "crypto": {"buy"}}
ENTRY_KEYS = ("book", "symbol", "side", "qty", "entry", "stop", "target", "at", "atEt")
NOT_FILL = {
    "expired",
    "canceled",
    "cancelled",
    "rejected",
    "unfilled",
    "working",
    "pending",
    "open",
    "placed",
    "skipped",
    "exit",
    "closed",
    "flatten",
    "stopped",
    "stop",
    "target",
    "settled",
    "mark",
}
BLOCKED = (
    re.compile(r"E\*TRADE", re.I),
    re.compile(r"ETRADE", re.I),
    re.compile(r"Royal Caribbean", re.I),
    re.compile(r"\bRCL\b"),
    re.compile(r"\bCody\b"),
    re.compile(r"\bBrooks\b"),
)
SYMBOL = re.compile(r"^[A-Z][A-Z0-9]{0,14}$")


class FeedError(ValueError):
    """The feed file could not be updated. The previous file is left as it was."""


def record_buy(book, symbol, side, qty, entry, stop, target, at, status="filled", path=None, filled=True):
    """Append one confirmed entry fill. Return True when the file changes.

    The same fill recorded again leaves the file byte for byte alone.
    """
    if not _confirmed(status, filled):
        return False
    fresh = _build(book, symbol, side, qty, entry, stop, target, at)
    if _blocked(fresh):
        print("Buy feed left out a blocked public name.")
        return False
    dest = _resolve(path)
    existing = dest.read_text(encoding="utf-8") if dest.exists() else None
    recent = _load_recent(existing)
    finger = _fingerprint(fresh)
    if any(_fingerprint(item) == finger for item in recent):
        return False
    fresh["id"] = _next_id(fresh, recent)
    recent.append(fresh)
    recent.sort(key=lambda item: item["at"], reverse=True)
    del recent[MAX_RECENT:]
    text = _render(recent)
    if text == existing:
        return False
    _atomic(dest, text)
    return True


def _confirmed(status, filled):
    if filled is False:
        return False
    return str(status or "").strip().lower() not in NOT_FILL


def _build(book, symbol, side, qty, entry, stop, target, at):
    if book not in PREFIX:
        raise FeedError("unknown book")
    if side not in SIDES[book]:
        raise FeedError("unknown side")
    if not isinstance(symbol, str) or SYMBOL.fullmatch(symbol) is None:
        raise FeedError("symbol is missing")
    stamp, at_et, day = _clock(at)
    built = {
        "book": book,
        "symbol": symbol,
        "side": side,
        "qty": _number(qty, "qty"),
        "entry": _number(entry, "entry"),
        "stop": _number(stop, "stop"),
        "target": None if target is None else _number(target, "target"),
        "at": stamp,
        "atEt": at_et,
    }
    if built["qty"] <= 0 or built["entry"] <= 0 or built["stop"] <= 0:
        raise FeedError("fill is missing a price")
    if built["target"] is not None and built["target"] <= 0:
        raise FeedError("fill is missing a price")
    built["day"] = day
    return built


def _number(value, label):
    if isinstance(value, bool) or value is None:
        raise FeedError(label + " is missing")
    try:
        if isinstance(value, int):
            number = Decimal(value)
        elif isinstance(value, Decimal):
            number = value
        elif isinstance(value, float):
            number = Decimal(str(value))
        elif isinstance(value, str) and value.strip():
            number = Decimal(value.strip())
        else:
            raise FeedError(label + " is missing")
    except (ArithmeticError, ValueError) as error:
        raise FeedError(label + " is missing") from error
    if not number.is_finite():
        raise FeedError(label + " is missing")
    if number == number.to_integral_value():
        return int(number)
    return number


def _clock(value):
    if not isinstance(value, str) or not value.strip():
        raise FeedError("fill time is missing")
    try:
        moment = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as error:
        raise FeedError("fill time is missing") from error
    if moment.tzinfo is None:
        raise FeedError("fill time is missing")
    utc = moment.astimezone(timezone.utc).replace(microsecond=0)
    eastern = moment.astimezone(EASTERN)
    return (
        utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        eastern.strftime("%Y-%m-%d %H:%M ET"),
        eastern.date().isoformat(),
    )


def _blocked(entry):
    chunks = [entry["book"], entry["symbol"], entry["side"], entry["at"], entry["atEt"]]
    text = "\n".join(chunks)
    return any(pattern.search(text) for pattern in BLOCKED)


def _fingerprint(entry):
    target = entry.get("target")
    return (
        entry.get("book"),
        entry.get("symbol"),
        entry.get("side"),
        _number_text(entry.get("qty")),
        _number_text(entry.get("entry")),
        _number_text(entry.get("stop")),
        "" if target is None else _number_text(target),
        entry.get("at"),
        entry.get("atEt"),
    )


def _number_text(value):
    if isinstance(value, bool) or value is None:
        return ""
    if isinstance(value, int):
        return str(value)
    if isinstance(value, Decimal):
        number = value
    else:
        number = Decimal(str(value))
    if number == number.to_integral_value():
        return str(int(number))
    text = format(number, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def _next_id(entry, recent):
    stem = PREFIX[entry["book"]] + "-" + entry["day"] + "-" + entry["symbol"] + "-"
    highest = 0
    for item in recent:
        ident = item.get("id")
        if not isinstance(ident, str) or not ident.startswith(stem):
            continue
        tail = ident[len(stem):]
        if tail.isdigit():
            highest = max(highest, int(tail))
    return stem + str(highest + 1)


def _resolve(path):
    if path is not None and str(path) != "":
        return Path(path)
    override = os.environ.get("BUYS_FEED_PATH")
    if override:
        return Path(override)
    return DEFAULT_PATH


def _load_recent(text):
    if text is None:
        return []
    try:
        payload = json.loads(text, parse_float=Decimal)
    except json.JSONDecodeError as error:
        raise FeedError("buy feed is not JSON") from error
    if not isinstance(payload, dict):
        raise FeedError("buy feed is not a feed")
    recent = payload.get("recent")
    if not isinstance(recent, list):
        raise FeedError("buy feed is not a feed")
    loaded = []
    for item in recent:
        if not isinstance(item, dict):
            raise FeedError("buy feed is not a feed")
        for key in ENTRY_KEYS + ("id",):
            if key not in item:
                raise FeedError("buy feed is not a feed")
        kept = {key: item[key] for key in ENTRY_KEYS}
        kept["id"] = item["id"]
        kept["day"] = str(item["atEt"])[:10]
        loaded.append(kept)
    return loaded


def _literal(value):
    if value is None:
        return "null"
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    return _number_text(value)


def _entry_lines(entry, with_id, indent):
    keys = list(ENTRY_KEYS)
    if with_id:
        keys.append("id")
    pad = "  " * indent
    inner = "  " * (indent + 1)
    lines = [pad + "{"]
    for index, key in enumerate(keys):
        comma = "," if index + 1 < len(keys) else ""
        lines.append(inner + '"' + key + '": ' + _literal(entry[key]) + comma)
    lines.append(pad + "}")
    return lines


def _render(recent):
    if not recent:
        raise FeedError("buy feed is empty")
    latest = _entry_lines({key: recent[0][key] for key in ENTRY_KEYS}, False, 1)
    latest[0] = '  "latest": {'
    latest[-1] = "  },"
    lines = ["{", '  "latestId": ' + _literal(recent[0]["id"]) + ","]
    lines.extend(latest)
    lines.append('  "recent": [')
    for index, entry in enumerate(recent):
        block = _entry_lines(entry, True, 2)
        if index + 1 < len(recent):
            block[-1] = block[-1] + ","
        lines.extend(block)
    lines.append("  ]")
    lines.append("}")
    return "\n".join(lines) + "\n"


def _atomic(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(path)
