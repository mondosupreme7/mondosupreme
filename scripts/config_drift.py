#!/usr/bin/env python3
"""Compare live paper-book settings with the documented rules.

This check never writes a trading parameter and never loosens a gate. It
prints one status line per book and writes stocks/config-drift.json plus
stocks/config-drift.md so a page or a log can show OK or DRIFT.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_JSON = Path(os.environ.get("CONFIG_DRIFT_JSON") or (ROOT / "stocks" / "config-drift.json"))
OUT_MD = Path(os.environ.get("CONFIG_DRIFT_MD") or (ROOT / "stocks" / "config-drift.md"))

# Documented values. Live settings are compared with these. A looser live
# gate is drift; this script does not rewrite the live file.
SWING_DOC = {
    "riskPerTradePct": 0.5,
    "minRewardRisk": 2,
    "minRawScore": 36,
    "minAbove200Pct": 5,
    "earningsWindowDays": 7,
    "paramVersion": "2026-11-11.1",
}
DAY_DOC = {
    "riskPct": 0.005,
    "buyingPowerMultiple": 1,
    "entriesPaused": True,
    "pauseSince": "2026-12-11",
    "drawdownBlockPct": 0.1,
}
CRYPTO_DOC = {
    "days": 200,
    "volume": 20_000_000,
    "risk": "Risk 1% of the sleeve per trade (max 2%).",
    "sleeveCap": "At most 25% of the sleeve per position.",
    "maxPositions": "At most 3 positions.",
    "longOnly": "Long-only spot, no leverage.",
    "btcGate": "Bitcoin must close above its 200-day before any buy.",
}


def load_json(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _drift(field, documented, live):
    return "DRIFT: " + field + " doc=" + str(documented) + " live=" + str(live)


def _line(book, findings):
    if findings:
        return book + " DRIFT: " + "; ".join(findings)
    return book + " OK"


def check_swing(root=None):
    root = Path(root or ROOT)
    params = load_json(root / "scripts" / "swing-params.json")
    ledger = load_json(root / "stocks" / "paper" / "ledger.json")
    snap = load_json(root / "stocks" / "oversold.json")
    rules = ledger.get("rules") if isinstance(ledger.get("rules"), dict) else {}
    gates = params.get("gates") if isinstance(params.get("gates"), dict) else {}
    findings = []
    live_risk = rules.get("riskPerTradePct")
    if live_risk != SWING_DOC["riskPerTradePct"]:
        findings.append(_drift("riskPerTradePct", SWING_DOC["riskPerTradePct"], live_risk))
    live_rr = rules.get("minRewardRisk")
    if live_rr != SWING_DOC["minRewardRisk"]:
        findings.append(_drift("minRewardRisk", SWING_DOC["minRewardRisk"], live_rr))
    if gates.get("minRewardRisk") != float(SWING_DOC["minRewardRisk"]):
        findings.append(_drift("gates.minRewardRisk", SWING_DOC["minRewardRisk"], gates.get("minRewardRisk")))
    if gates.get("minRawScore") != SWING_DOC["minRawScore"]:
        findings.append(_drift("gates.minRawScore", SWING_DOC["minRawScore"], gates.get("minRawScore")))
    if gates.get("minAbove200Pct") != SWING_DOC["minAbove200Pct"]:
        findings.append(_drift("gates.minAbove200Pct", SWING_DOC["minAbove200Pct"], gates.get("minAbove200Pct")))
    if params.get("version") != SWING_DOC["paramVersion"]:
        findings.append(_drift("paramVersion", SWING_DOC["paramVersion"], params.get("version")))
    regime = snap.get("regime") if isinstance(snap.get("regime"), dict) else {}
    market = snap.get("market") if isinstance(snap.get("market"), dict) else {}
    vs200 = market.get("vsSma200")
    blocked = regime.get("newEntriesBlocked")
    if isinstance(vs200, (int, float)) and not isinstance(vs200, bool):
        expect_block = vs200 < 0
        if blocked is not expect_block:
            findings.append(_drift("newEntriesBlocked", expect_block, blocked))
        # SPY under its 200-day is the swing entry pause. A live unblock while
        # SPY is under the average is drift, and this check does not clear it.
        if vs200 < 0 and blocked is not True:
            findings.append(_drift("swingEntriesPaused", True, blocked))
    elif blocked is not True and snap:
        findings.append(_drift("swingSpy200Gate", "present", blocked))
    return _line("swing", findings), findings


def check_day_trade(root=None):
    root = Path(root or ROOT)
    ledger = load_json(root / "stocks" / "day-trade" / "engine" / "ledger.json")
    book = load_json(root / "stocks" / "day-trade" / "book.json")
    sizing = ledger.get("sizing") if isinstance(ledger.get("sizing"), dict) else {}
    paused = ledger.get("entriesPaused") if isinstance(ledger.get("entriesPaused"), dict) else {}
    risk = ledger.get("riskState") if isinstance(ledger.get("riskState"), dict) else {}
    gate = book.get("entryGate") if isinstance(book.get("entryGate"), dict) else {}
    findings = []
    if sizing.get("riskPct") != DAY_DOC["riskPct"]:
        findings.append(_drift("riskPct", DAY_DOC["riskPct"], sizing.get("riskPct")))
    if sizing.get("buyingPowerMultiple") != DAY_DOC["buyingPowerMultiple"]:
        findings.append(_drift("buyingPowerMultiple", DAY_DOC["buyingPowerMultiple"], sizing.get("buyingPowerMultiple")))
    if paused.get("entries_paused") is not DAY_DOC["entriesPaused"]:
        findings.append(_drift("entriesPaused", DAY_DOC["entriesPaused"], paused.get("entries_paused")))
    if paused.get("since") != DAY_DOC["pauseSince"]:
        findings.append(_drift("pauseSince", DAY_DOC["pauseSince"], paused.get("since")))
    if risk.get("drawdownBlockPct") != DAY_DOC["drawdownBlockPct"]:
        findings.append(_drift("drawdownBlockPct", DAY_DOC["drawdownBlockPct"], risk.get("drawdownBlockPct")))
    if gate:
        if gate.get("entriesPaused") is not DAY_DOC["entriesPaused"]:
            findings.append(_drift("entryGate.entriesPaused", DAY_DOC["entriesPaused"], gate.get("entriesPaused")))
        if gate.get("drawdownBlockPct") != DAY_DOC["drawdownBlockPct"]:
            findings.append(_drift("entryGate.drawdownBlockPct", DAY_DOC["drawdownBlockPct"], gate.get("drawdownBlockPct")))
    return _line("day-trade", findings), findings


def check_crypto(root=None):
    root = Path(root or ROOT)
    book = load_json(root / "stocks" / "crypto.json")
    rules = book.get("rules") if isinstance(book.get("rules"), list) else []
    sleeve = book.get("sleeve") if isinstance(book.get("sleeve"), dict) else {}
    findings = []
    text = "\n".join(rule for rule in rules if isinstance(rule, str))
    for key, sentence in (
        ("btcGate", CRYPTO_DOC["btcGate"]),
        ("risk", CRYPTO_DOC["risk"]),
        ("sleeveCap", CRYPTO_DOC["sleeveCap"]),
        ("maxPositions", CRYPTO_DOC["maxPositions"]),
        ("longOnly", CRYPTO_DOC["longOnly"]),
    ):
        if sentence not in text:
            findings.append(_drift(key, sentence, "missing"))
    if "rising 200-day" not in text:
        findings.append(_drift("rising200", "rising 200-day", "missing"))
    if "$20M" not in text:
        findings.append(_drift("volume", "$20M", "missing"))
    if sleeve.get("start") in (None, ""):
        findings.append(_drift("sleeve.start", "set", sleeve.get("start")))
    return _line("crypto", findings), findings


def build_report(root=None):
    books = {}
    lines = []
    drifted = False
    for name, checker in (("swing", check_swing), ("day-trade", check_day_trade), ("crypto", check_crypto)):
        line, findings = checker(root)
        books[name] = {"status": "DRIFT" if findings else "OK", "line": line, "findings": findings}
        lines.append(line)
        drifted = drifted or bool(findings)
    return {
        "checkedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "status": "DRIFT" if drifted else "OK",
        "books": books,
        "lines": lines,
        "note": "Informational only. Drift is reported and is not auto-fixed. Gates are not loosened.",
    }


def _report_body(report):
    """Status fields that decide whether the published files need a rewrite."""
    return {
        "status": report.get("status"),
        "books": report.get("books"),
        "lines": report.get("lines"),
        "note": report.get("note"),
    }


def _md_body(text):
    return [line for line in text.splitlines() if not line.startswith("Checked ")]


def render_md(report):
    md = ["# Paper-book config drift", "", "Checked " + report["checkedAt"] + ".", ""]
    for line in report["lines"]:
        md.append("- " + line)
    md.append("")
    md.append(report["note"])
    md.append("")
    return "\n".join(md)


def existing_unchanged_report(report, json_path, md_path):
    """Return the on-disk report when both files exist and content besides checkedAt matches."""
    json_path = Path(json_path)
    md_path = Path(md_path)
    if not json_path.is_file() or not md_path.is_file():
        return None
    existing = load_json(json_path)
    if not existing or _report_body(existing) != _report_body(report):
        return None
    try:
        existing_md = md_path.read_text(encoding="utf-8")
    except OSError:
        return None
    if _md_body(existing_md) != _md_body(render_md(report)):
        return None
    return existing


def write_report(report, json_path=None, md_path=None):
    json_path = Path(json_path or OUT_JSON)
    md_path = Path(md_path or OUT_MD)
    unchanged = existing_unchanged_report(report, json_path, md_path)
    if unchanged is not None:
        return unchanged
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    md_path.write_text(render_md(report), encoding="utf-8")
    return report


def report_drift(root=None):
    """Print one line per book and write the status files. Never edits gates."""
    report = write_report(build_report(root))
    for line in report["lines"]:
        print(line, flush=True)
    if report["status"] == "DRIFT":
        print("CONFIG_DRIFT flagged. Live settings were not changed.", flush=True)
    return report


def main():
    report_drift()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
