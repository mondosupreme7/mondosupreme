#!/usr/bin/env python3
"""Cancel one swing working order on the paper ledger.

Appends a status:canceled copy of the latest working record. Does not create
orders. Dry-run prints the record that would be appended and writes nothing.

    python3 scripts/cancel_working_order.py <order_id> --reason "..." [--dry-run]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import paper_settlement as settle


def main(argv=None):
    parser = argparse.ArgumentParser(description="Cancel one paper swing working order.")
    parser.add_argument("order_id")
    parser.add_argument("--reason", required=True)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--ledger", default=str(settle.DEFAULT_LEDGER))
    parser.add_argument("--now", default="", help="ISO datetime with a timezone. Defaults to America/New_York now.")
    args = parser.parse_args(argv)
    path = Path(args.ledger)
    try:
        book = json.loads(path.read_text(encoding="utf-8"))
        now = settle.parse_now(args.now) if args.now else None
        if args.dry_run:
            preview = json.loads(json.dumps(book))
            record = settle.cancel_working_order(preview, args.order_id, args.reason, now=now)
            print(json.dumps(record, indent=2, ensure_ascii=False))
            print("Dry run. Ledger not written.")
            return 0
        record = settle.cancel_working_order(book, args.order_id, args.reason, now=now)
        settle.atomic_write(path, settle.dumps(book))
    except (OSError, json.JSONDecodeError, settle.SettlementError) as error:
        print("Cancel refused (" + str(error).splitlines()[0][:200] + "). Ledger not written.")
        return 1
    print(
        "Canceled "
        + args.order_id
        + " on "
        + record["cancelSession"]
        + ". Reserved cash "
        + str((book.get("balances") or {}).get("cashReserved"))
        + "."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
