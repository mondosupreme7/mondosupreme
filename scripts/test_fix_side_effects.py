#!/usr/bin/env python3
"""Side-effect check for pr406-fix.diff: A (good quote) triggers an event on D while B's quote fails.
Usage: python3 test_fix_side_effects.py path/to/scripts
"""
import copy, json, sys, tempfile, unittest
from pathlib import Path
sys.argv_saved = sys.argv[:]
import importlib.util
spec = importlib.util.spec_from_file_location("replay_case", Path(__file__).with_name("test_replay_case.py"))
rc = importlib.util.module_from_spec(spec); spec.loader.exec_module(rc)
_scripts_arg = sys.argv_saved[1] if len(sys.argv_saved) > 1 else ""
rc.SCRIPTS = _scripts_arg if _scripts_arg and Path(_scripts_arg).is_dir() else ""


class SideEffects(unittest.TestCase):
    def go(self, a_d, label):
        settle = rc._settle()
        book = rc.two_positions(settle)
        b_stop = [p for p in book["openPositions"] if p["symbol"] == "XYZ"][0]["stop"]
        b_d = rc.bar(b_stop + 1, b_stop + 1.2, b_stop - 1.25, b_stop - 0.5)
        b_d1 = rc.bar(b_stop + 3, b_stop + 3.5, b_stop + 2.5, b_stop + 3.2)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ledger.json"
            path.write_text(settle.dumps(book), encoding="utf-8")
            rd = rc.run(settle, path, rc.D + "T16:30:00-05:00", {"ZD": {rc.FILL_DAY: rc.A_FILL, rc.D: a_d}})
            rd1 = rc.run(settle, path, rc.D1 + "T16:30:00-05:00", {"ZD": {rc.D: a_d, rc.D1: rc.A_D1}, "XYZ": {rc.D: b_d, rc.D1: b_d1}})
            final = json.loads(path.read_text(encoding="utf-8"))
        a_ev = rc.events_for(final, "ZD", {"exit"})
        b_ev = rc.events_for(final, "XYZ", {"exit"})
        a_closed = [t for t in final["closedTrades"] if t.get("symbol") == "ZD"]
        print("SIDE[" + label + "]", json.dumps({"D": rd, "D+1": rd1, "A_exits": a_ev, "A_closed_count": len(a_closed),
              "B_exits": b_ev, "marks": rc.marks(final), "cash": final["balances"]["cash"]}))
        return a_ev, b_ev, a_closed

    def test_A_stop_on_D(self):
        settle = rc._settle()
        stop = 42.75
        a_ev, b_ev, a_closed = self.go(rc.bar(stop + 1, stop + 1.2, stop - 1.25, stop - 0.5), "A_stop_on_D")
        self.assertEqual(len(a_ev), 1, "A's stop exit duplicated or lost")
        self.assertEqual(len(a_closed), 1)
        self.assertEqual([e["session"] for e in b_ev], [rc.D])

    def test_A_target_on_D(self):
        target = 55.81
        a_ev, b_ev, a_closed = self.go(rc.bar(target - 1, target + 0.5, target - 1.5, target + 0.2), "A_target_on_D")
        self.assertEqual(len(a_ev), 1)
        self.assertEqual([e["session"] for e in b_ev], [rc.D])


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
