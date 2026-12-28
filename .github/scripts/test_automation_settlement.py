#!/usr/bin/env python3
"""ops/automation.yaml must match the paper-settlement workflow schedule and secrets."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AUTOMATION = (ROOT / "ops" / "automation.yaml").read_text(encoding="utf-8")
WORKFLOW = (ROOT / ".github" / "workflows" / "paper-settlement.yml").read_text(encoding="utf-8")


def settlement_entry():
    match = re.search(r"\{file: paper-settlement\.yml,.*?\}", AUTOMATION)
    if not match:
        raise AssertionError("ops/automation.yaml has no paper-settlement.yml entry")
    return match.group(0)


def workflow_crons():
    return re.findall(r"cron:\s*'([^']+)'", WORKFLOW)


def workflow_alpaca_secrets():
    names = re.findall(r"secrets\.([A-Z0-9_]+)", WORKFLOW)
    return [name for name in names if name.startswith("ALPACA_")]


class SettlementAutomationDriftTest(unittest.TestCase):
    def test_schedule_matches_workflow_cron(self):
        entry = settlement_entry()
        crons = workflow_crons()
        self.assertEqual(crons, ["45 21 * * 1-5"])
        for cron in crons:
            self.assertIn(cron, entry)
        self.assertIn("4:30 PM ET", entry)
        self.assertNotIn("30 20 and 30 21", entry)

    def test_secret_names_match_workflow(self):
        entry = settlement_entry()
        self.assertEqual(set(workflow_alpaca_secrets()), {"ALPACA_API_KEY_ID", "ALPACA_API_SECRET_KEY"})
        self.assertIn("ALPACA_API_KEY_ID", entry)
        self.assertIn("ALPACA_API_SECRET_KEY", entry)
        self.assertNotIn("APCA_API_BASE_URL", entry)
        self.assertNotIn("APCA_API_BASE_URL", WORKFLOW)

    def test_source_is_yahoo_first_with_alpaca_sip_fallback(self):
        entry = settlement_entry()
        self.assertIn("Yahoo-first", entry)
        self.assertIn("Alpaca SIP", entry)
        self.assertIn("data.alpaca.markets", WORKFLOW)
        self.assertNotIn("paper-api.alpaca.markets", WORKFLOW)


if __name__ == "__main__":
    unittest.main()
