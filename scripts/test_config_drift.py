#!/usr/bin/env python3
"""Config-drift self-check. No network."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config_drift as drift

ROOT = Path(__file__).resolve().parents[1]


def write(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def seed(folder):
    root = Path(folder)
    write(root / "scripts" / "swing-params.json", json.loads((ROOT / "scripts" / "swing-params.json").read_text()))
    write(root / "stocks" / "paper" / "ledger.json", {
        "rules": {
            "riskPerTradePct": 0.5,
            "minRewardRisk": 2,
        }
    })
    write(root / "stocks" / "oversold.json", {
        "market": {"symbol": "SPY", "vsSma200": -1.16},
        "regime": {"newEntriesBlocked": True, "vsSma200": -1.16},
    })
    write(root / "stocks" / "day-trade" / "engine" / "ledger.json", {
        "sizing": {"riskPct": 0.005, "buyingPowerMultiple": 1},
        "entriesPaused": {"entries_paused": True, "since": "2026-12-11"},
        "riskState": {"drawdownBlockPct": 0.1},
    })
    write(root / "stocks" / "day-trade" / "book.json", {
        "entryGate": {"entriesPaused": True, "drawdownBlockPct": 0.1},
    })
    write(root / "stocks" / "crypto.json", {
        "sleeve": {"start": "2026-11-21", "equity": 1000, "cash": 1000, "positions": []},
        "rules": [
            "Bitcoin must close above its 200-day before any buy.",
            "Each coin must also be above its own rising 200-day.",
            "Risk 1% of the sleeve per trade (max 2%).",
            "At most 25% of the sleeve per position.",
            "At least $20M in 24h volume.",
            "At most 3 positions.",
            "Long-only spot, no leverage.",
        ],
    })
    return root


class ConfigDriftTest(unittest.TestCase):
    def test_matching_books_are_ok(self):
        with tempfile.TemporaryDirectory() as folder:
            root = seed(folder)
            report = drift.build_report(root)
            self.assertEqual(report["status"], "OK")
            self.assertEqual(report["lines"], ["swing OK", "day-trade OK", "crypto OK"])

    def test_loosened_swing_risk_is_drift_and_is_not_rewritten(self):
        with tempfile.TemporaryDirectory() as folder:
            root = seed(folder)
            ledger_path = root / "stocks" / "paper" / "ledger.json"
            ledger = json.loads(ledger_path.read_text())
            ledger["rules"]["riskPerTradePct"] = 2.0
            write(ledger_path, ledger)
            before = ledger_path.read_text()
            line, findings = drift.check_swing(root)
            self.assertTrue(line.startswith("swing DRIFT:"))
            self.assertIn("riskPerTradePct doc=0.5 live=2.0", line)
            self.assertEqual(ledger_path.read_text(), before)
            self.assertTrue(findings)

    def test_unpaused_day_trade_is_drift(self):
        with tempfile.TemporaryDirectory() as folder:
            root = seed(folder)
            path = root / "stocks" / "day-trade" / "engine" / "ledger.json"
            ledger = json.loads(path.read_text())
            ledger["entriesPaused"]["entries_paused"] = False
            write(path, ledger)
            line, _findings = drift.check_day_trade(root)
            self.assertIn("entriesPaused doc=True live=False", line)

    def test_missing_crypto_volume_rule_is_drift(self):
        with tempfile.TemporaryDirectory() as folder:
            root = seed(folder)
            path = root / "stocks" / "crypto.json"
            book = json.loads(path.read_text())
            book["rules"] = [rule for rule in book["rules"] if "$20M" not in rule]
            write(path, book)
            line, _findings = drift.check_crypto(root)
            self.assertIn("volume doc=$20M live=missing", line)

    def test_write_report_makes_one_line_per_book(self):
        with tempfile.TemporaryDirectory() as folder:
            root = seed(folder)
            report = drift.write_report(
                drift.build_report(root),
                Path(folder) / "config-drift.json",
                Path(folder) / "config-drift.md",
            )
            saved = json.loads((Path(folder) / "config-drift.json").read_text())
            text = (Path(folder) / "config-drift.md").read_text()
            self.assertEqual(saved["lines"], report["lines"])
            self.assertIn("- swing OK", text)
            self.assertIn("- day-trade OK", text)
            self.assertIn("- crypto OK", text)

    def _ok_report(self, checked_at):
        return {
            "checkedAt": checked_at,
            "status": "OK",
            "books": {
                "swing": {"status": "OK", "line": "swing OK", "findings": []},
                "day-trade": {"status": "OK", "line": "day-trade OK", "findings": []},
                "crypto": {"status": "OK", "line": "crypto OK", "findings": []},
            },
            "lines": ["swing OK", "day-trade OK", "crypto OK"],
            "note": "Informational only. Drift is reported and is not auto-fixed. Gates are not loosened.",
        }

    def test_unchanged_report_is_not_rewritten(self):
        with tempfile.TemporaryDirectory() as folder:
            json_path = Path(folder) / "config-drift.json"
            md_path = Path(folder) / "config-drift.md"
            first = self._ok_report("2026-12-21T19:00:00Z")
            drift.write_report(first, json_path, md_path)
            before_json = json_path.read_text(encoding="utf-8")
            before_md = md_path.read_text(encoding="utf-8")
            later = self._ok_report("2026-12-21T20:00:00Z")
            kept = drift.write_report(later, json_path, md_path)
            self.assertEqual(json_path.read_text(encoding="utf-8"), before_json)
            self.assertEqual(md_path.read_text(encoding="utf-8"), before_md)
            self.assertEqual(json.loads(json_path.read_text(encoding="utf-8"))["checkedAt"], "2026-12-21T19:00:00Z")
            self.assertIn("Checked 2026-12-21T19:00:00Z.", md_path.read_text(encoding="utf-8"))
            self.assertEqual(kept["checkedAt"], "2026-12-21T19:00:00Z")

    def test_changed_report_is_rewritten_with_fresh_checked_at(self):
        with tempfile.TemporaryDirectory() as folder:
            json_path = Path(folder) / "config-drift.json"
            md_path = Path(folder) / "config-drift.md"
            drift.write_report(self._ok_report("2026-12-21T19:00:00Z"), json_path, md_path)
            changed = self._ok_report("2026-12-21T20:00:00Z")
            changed["status"] = "DRIFT"
            changed["books"]["swing"] = {
                "status": "DRIFT",
                "line": "swing DRIFT: riskPerTradePct doc=0.5 live=2.0",
                "findings": ["DRIFT: riskPerTradePct doc=0.5 live=2.0"],
            }
            changed["lines"] = [
                "swing DRIFT: riskPerTradePct doc=0.5 live=2.0",
                "day-trade OK",
                "crypto OK",
            ]
            written = drift.write_report(changed, json_path, md_path)
            saved = json.loads(json_path.read_text(encoding="utf-8"))
            text = md_path.read_text(encoding="utf-8")
            self.assertEqual(saved["checkedAt"], "2026-12-21T20:00:00Z")
            self.assertEqual(saved["status"], "DRIFT")
            self.assertEqual(saved["lines"], changed["lines"])
            self.assertIn("Checked 2026-12-21T20:00:00Z.", text)
            self.assertIn("- swing DRIFT: riskPerTradePct doc=0.5 live=2.0", text)
            self.assertEqual(written["checkedAt"], "2026-12-21T20:00:00Z")

    def test_missing_files_are_rewritten_with_fresh_checked_at(self):
        with tempfile.TemporaryDirectory() as folder:
            json_path = Path(folder) / "config-drift.json"
            md_path = Path(folder) / "config-drift.md"
            drift.write_report(self._ok_report("2026-12-21T19:00:00Z"), json_path, md_path)
            json_path.unlink()
            written_json_missing = drift.write_report(
                self._ok_report("2026-12-21T20:00:00Z"), json_path, md_path
            )
            self.assertTrue(json_path.is_file())
            self.assertTrue(md_path.is_file())
            self.assertEqual(
                json.loads(json_path.read_text(encoding="utf-8"))["checkedAt"],
                "2026-12-21T20:00:00Z",
            )
            self.assertIn("Checked 2026-12-21T20:00:00Z.", md_path.read_text(encoding="utf-8"))
            self.assertEqual(written_json_missing["checkedAt"], "2026-12-21T20:00:00Z")

            md_path.unlink()
            written_md_missing = drift.write_report(
                self._ok_report("2026-12-21T21:00:00Z"), json_path, md_path
            )
            self.assertTrue(json_path.is_file())
            self.assertTrue(md_path.is_file())
            self.assertEqual(
                json.loads(json_path.read_text(encoding="utf-8"))["checkedAt"],
                "2026-12-21T21:00:00Z",
            )
            self.assertIn("Checked 2026-12-21T21:00:00Z.", md_path.read_text(encoding="utf-8"))
            self.assertEqual(written_md_missing["checkedAt"], "2026-12-21T21:00:00Z")

    def test_report_drift_prints_status_when_files_are_unchanged(self):
        with tempfile.TemporaryDirectory() as folder:
            root = seed(folder)
            json_path = Path(folder) / "config-drift.json"
            md_path = Path(folder) / "config-drift.md"
            first = drift.build_report(root)
            first["checkedAt"] = "2026-12-21T19:00:00Z"
            drift.write_report(first, json_path, md_path)
            before_json = json_path.read_text(encoding="utf-8")
            later = dict(first)
            later["checkedAt"] = "2026-12-21T20:00:00Z"
            stdout = io.StringIO()
            with mock.patch.object(drift, "OUT_JSON", json_path), mock.patch.object(
                drift, "OUT_MD", md_path
            ), mock.patch.object(drift, "build_report", return_value=later), mock.patch(
                "sys.stdout", stdout
            ):
                drift.report_drift(root)
            printed = stdout.getvalue()
            self.assertIn("swing OK", printed)
            self.assertIn("day-trade OK", printed)
            self.assertIn("crypto OK", printed)
            self.assertEqual(json_path.read_text(encoding="utf-8"), before_json)
            self.assertEqual(
                json.loads(json_path.read_text(encoding="utf-8"))["checkedAt"],
                "2026-12-21T19:00:00Z",
            )


if __name__ == "__main__":
    unittest.main()
