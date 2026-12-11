"""Study 3 (sizing): load existing R-multiple trade streams. Read-only on inputs."""
import numpy as np, pandas as pd

DT = "/workspace/dt-backtest/results"
S2 = "/workspace/strategy-audit/paper-trading/practice/backtests/study2-gap"

def _dt(f, variant="V0_baseline_v1.1", cost=0.0005):
    d = pd.read_csv(f"{DT}/{f}")
    d = d[(d.variant == variant) & (np.isclose(d.cost, cost))].copy()
    d["stopfrac"] = (d.entry - d.stop).abs() / d.entry
    d = d.sort_values(["date", "entryEt"]).reset_index(drop=True)
    return d[["date", "symbol", "entry", "stop", "stopfrac", "r"]]

def _s2(f, variant, cost=0.0005):
    d = pd.read_csv(f"{S2}/{f}")
    d = d[(d.variant == variant) & (np.isclose(d.cost, cost))].copy()
    d["stopfrac"] = (d.entry - d.stop).abs() / d.entry
    d = d.sort_values(["date", "symbol"]).reset_index(drop=True)
    return d[["date", "symbol", "entry", "stop", "stopfrac", "r"]]

def load(name):
    if name == "v11_test":
        return _dt("trades_test_cov85.csv")
    if name == "v11_dev":
        return _dt("trades_dev_cov85.csv")
    if name == "g4_gapfade_riskoff_test":
        return _s2("trades_gap_test.csv", "G4_gap_up_fade_short_riskoff")
    raise KeyError(name)
