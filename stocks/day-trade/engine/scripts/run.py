#!/usr/bin/env python3
"""Run the paper day-trade step that the New York clock calls for, then refresh book.json.

PAPER ONLY. No broker and no orders. Market-data keys, when set, are only read for prices.
A scheduled run outside the session
window exits 0 without writing. Quote outages are logged on the daily log and also
exit 0. A blocked public word exits 1 so the workflow does not publish it.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dtlib as D
import export_public


def _run(kind, explicit):
    if kind == "premarket":
        import premarket_plan
        premarket_plan.main()
    elif kind == "intraday":
        import intraday_step
        intraday_step.step()
    elif kind == "eod":
        import eod_review
        if explicit and "--force" not in sys.argv:
            sys.argv.append("--force")
        eod_review.main()
    else:
        raise SystemExit(f"unknown step {kind}")


def _drift():
    try:
        sys.path.insert(0, D._SCRIPTS)
        import config_drift
        config_drift.report_drift()
    except Exception as err:
        print("CONFIG_DRIFT check failed (" + str(err).splitlines()[0][:120] + "). Gates were not changed.")


def main():
    # A manual past-session grade. It never goes through the clock or places a trade.
    backfill = (os.environ.get("DT_REVIEW_DATE") or "").strip()
    if backfill:
        import eod_review
        eod_review.review_recorded(backfill)
        rc = export_public.main()
        _drift()
        return rc
    step = (os.environ.get("DT_STEP") or "auto").strip().lower()
    now = D.now_et()
    if not D.is_session(now.date()):
        print(f"SKIP {now.date().isoformat()} is not an NYSE session")
        _drift()
        return 0
    if step == "auto":
        kinds = D.due_steps(now)
    else:
        kinds = [step]
    if not kinds:
        print(f"SKIP {now.isoformat(timespec='seconds')} outside the day-trade window")
        _drift()
        return 0
    for kind in kinds:
        print(f"RUN {kind} at {now.isoformat(timespec='seconds')}")
        try:
            _run(kind, explicit=(step != "auto"))
        except D.DataError as err:
            D.note_data_failure(str(err))
            print(f"DATA_UNAVAILABLE {err}")
            import data_freshness
            data_freshness.mark_stale(D.PUBLIC_BOOK, str(err), dumps=lambda document: json.dumps(document, indent=1) + "\n")
            data_freshness.mark_stale(D.LEDGER, str(err))
            _drift()
            return 1
        rc = export_public.main()
        if rc:
            _drift()
            return rc
    _drift()
    return 0


if __name__ == "__main__":
    sys.exit(main())
