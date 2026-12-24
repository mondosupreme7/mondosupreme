#!/usr/bin/env python3
"""Unit tests for the net share issuance real pipeline, on hand-made fixtures and synthetic data only.
No real prices are read. Run: python3 -m pytest -q tests/   (or python3 tests/test_real_fixtures.py)
"""
import os, sys, unittest
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import study
from study import Panel


def make_panel(reb, tickers, member, priced, ni, mcap):
    months = [(pd.Timestamp(d) + pd.offsets.MonthBegin(1)).strftime('%Y-%m') for d in reb]
    P = Panel(months=months, reb=list(reb), tickers=list(tickers), member=np.array(member, bool),
              priced=np.array(priced, bool), ret=None, exitret=None, mcap=np.array(mcap, float),
              ni=np.array(ni, float), ni24=np.array(ni, float), spy=None, rf=None, label='FIXTURE')
    return P


class TestCapWeights(unittest.TestCase):
    def test_split_after_d_does_not_change_weight(self):
        # Name SPLITCO: raw close 100 at d, 10 shares as reported. It splits 2:1 AFTER d, so the
        # split-adjusted-to-today close at d is 50. Name OTHER: close 50, 10 shares, no splits.
        d = pd.Timestamp('2018-01-31')
        splits = {'SPLITCO': [(pd.Timestamp('2020-08-31'), 2.0)], 'OTHER': []}
        m_split = study.cap_weight_mcap(50.0, 10.0, splits['SPLITCO'], d)
        m_other = study.cap_weight_mcap(50.0, 10.0, splits['OTHER'], d)
        self.assertAlmostEqual(m_split, 1000.0)          # raw close 100 x 10 shares
        self.assertAlmostEqual(m_other, 500.0)
        w = m_split / (m_split + m_other)
        self.assertAlmostEqual(w, 1000.0 / 1500.0)       # not 500/1000 = 0.5
        # the naive mix (today-basis price x shares adjusted to d) would be wrong:
        self.assertNotAlmostEqual(50.0 * 10.0, m_split)

    def test_split_before_d_is_consistent(self):
        # split 2:1 between the share observation and d: shares adjusted to d = 20; price basis at d already
        # reflects it (raw close 50 = adjusted close 50 if no later split).
        d = pd.Timestamp('2018-01-31')
        spl = [(pd.Timestamp('2017-06-01'), 2.0)]
        self.assertAlmostEqual(study.cap_weight_mcap(50.0, 20.0, spl, d), 1000.0)

    def test_split_on_d_counts_as_done(self):
        d = pd.Timestamp('2018-01-31')
        self.assertAlmostEqual(study.splits_after([(d, 3.0)], d), 1.0)


class TestWindows(unittest.TestCase):
    def setUp(self):
        # month-end rebalances 2015-12-31 .. 2026-11-30 (business-month-end labels are enough here)
        reb = [d.strftime('%Y-%m-%d') for d in pd.date_range('2015-12-31', '2026-11-30', freq='BME')]
        n = len(reb)
        self.P = make_panel(reb, ['A'], np.ones((n, 1)), np.ones((n, 1)), np.zeros((n, 1)), np.ones((n, 1)))

    def test_addendum_e_month_counts(self):
        P = self.P
        self.assertEqual(study.WINDOW_LABEL, 'rebalance_month')
        self.assertEqual(int(study.win(P, *study.DEV).sum()), 60)
        self.assertEqual(int(study.win(P, *study.TEST).sum()), 70)
        self.assertEqual(int(study.win(P, *study.HALF1).sum()), 36)
        self.assertEqual(int(study.win(P, *study.HALF2).sum()), 34)
        self.assertEqual(int(study.win(P, *study.RECENT).sum()), 17)
        self.assertEqual(int(study.scored_rows(P).sum()), 130)
        rm = np.array(study.reb_months(P))
        self.assertNotIn('2015-12', rm[study.scored_rows(P)])
        self.assertNotIn('2026-11', rm[study.scored_rows(P)])
        # holding months are one later: dev holdings Feb 2016..Jan 2021
        hm = np.array(P.months)
        self.assertEqual(hm[study.win(P, *study.DEV)][0], '2016-02')
        self.assertEqual(hm[study.win(P, *study.DEV)][-1], '2021-01')
        self.assertEqual(hm[study.win(P, *study.TEST)][0], '2021-02')
        self.assertEqual(hm[study.win(P, *study.TEST)][-1], '2026-11')
        self.assertEqual(hm[study.win(P, *study.RECENT)][0], '2025-07')


def daily_fixture(stop_day=None):
    """3 names, sessions over 3 months of business days. Prices are hand-made."""
    cal = pd.bdate_range('2021-01-01', '2021-05-14')
    reb = ['2021-01-29', '2021-02-26', '2021-03-31']
    tick = ['AAA', 'BBB', 'CCC']
    n = len(cal)
    px = {'AAA': np.linspace(100, 110, n), 'BBB': np.linspace(50, 45, n), 'CCC': np.linspace(20, 26, n)}
    bars = {'SPY': pd.DataFrame({'open': np.linspace(300, 310, n), 'close': np.linspace(300, 310, n)}, index=cal)}
    for t in tick:
        o = px[t].copy(); c = px[t].copy()
        bars[t] = pd.DataFrame({'open': o, 'close': c}, index=cal)
    if stop_day is not None:
        # BBB stops trading: no bars from stop_day on
        b = bars['BBB']
        b.loc[b.index >= pd.Timestamp(stop_day), :] = np.nan
    T = len(reb)
    P = make_panel(reb, tick, np.ones((T, 3)), np.ones((T, 3)),
                   [[0.0, 0.1, -0.1]] * T, [[1000.0, 500.0, 200.0]] * T)
    rf = np.zeros(n)
    study.attach_holding_returns(P, bars=bars, rf_daily=rf)
    return P, cal, bars


class TestHoldingReturns(unittest.TestCase):
    def test_open_to_open_next_session_entry(self):
        P, cal, bars = daily_fixture()
        # row 0: rebalance 2021-01-29 (Friday) -> entry open Monday 2021-02-01; exit open first session after 2021-02-26
        e = cal.get_loc(pd.Timestamp('2021-02-01'))
        x = cal.get_loc(pd.Timestamp('2021-03-01'))
        self.assertEqual(P.entry_i[0], e)
        self.assertEqual(P.exit_i[0], x)
        exp = bars['AAA']['open'].iloc[x] / bars['AAA']['open'].iloc[e] - 1
        self.assertAlmostEqual(P.ret[0, 0], exp)
        self.assertAlmostEqual(P.spy[0], bars['SPY']['open'].iloc[x] / bars['SPY']['open'].iloc[e] - 1)

    def test_stopped_name_exit_at_last_close(self):
        P, cal, bars = daily_fixture(stop_day='2021-02-10')
        e = P.entry_i[0]
        self.assertTrue(np.isnan(P.ret[0, 1]))
        last_close = bars['BBB']['close'].loc[:pd.Timestamp('2021-02-09')].iloc[-1]
        self.assertAlmostEqual(P.exitret[0, 1], last_close / bars['BBB']['open'].iloc[e] - 1)

    def test_stopped_proceeds_pro_rata_drifted(self):
        # Portfolio holds AAA, BBB, CCC. BBB stops on 2021-02-10. Compare daily engine with a manual
        # computation: hold from entry open; at the close of 2021-02-09 sell BBB at that close and spread
        # proceeds over AAA and CCC in proportion to their values at that close; ride to exit open.
        P, cal, bars = daily_fixture(stop_day='2021-02-10')
        cost = 0.0
        tg = [np.array([[1.0, 1.0, 1.0]])] * P.T
        r, _ = study.simulate(P, tg, cost)
        e, x = P.entry_i[0], P.exit_i[0]
        O = {t: bars[t]['open'] for t in bars}; C = {t: bars[t]['close'] for t in bars}
        names = ['AAA', 'BBB', 'CCC']
        sh = {t: (1 / 3) / O[t].iloc[e] for t in names}
        stop_close_day = pd.Timestamp('2021-02-09')
        vals = {t: sh[t] * C[t].loc[stop_close_day] for t in names}
        proceeds = vals['BBB']
        base = vals['AAA'] + vals['CCC']          # drifted weights at that close, fixed before spreading
        for t in ('AAA', 'CCC'):
            vals[t] += proceeds * vals[t] / base
        sh2 = {t: vals[t] / C[t].loc[stop_close_day] for t in ('AAA', 'CCC')}
        end = sum(sh2[t] * O[t].iloc[x] for t in ('AAA', 'CCC'))
        self.assertAlmostEqual(r[0, 0], end - 1, places=10)

    def test_no_stop_matches_weighted_open_to_open(self):
        P, cal, bars = daily_fixture()
        tg = [np.array([[1.0, 1.0, 1.0]])] * P.T
        r, _ = study.simulate(P, tg, 0.0)
        e, x = P.entry_i[0], P.exit_i[0]
        exp = np.mean([bars[t]['open'].iloc[x] / bars[t]['open'].iloc[e] - 1 for t in P.tickers])
        self.assertAlmostEqual(r[0, 0], exp, places=10)
        # second month starts from drifted weights, ends at its exit open
        e2, x2 = P.entry_i[1], P.exit_i[1]
        self.assertEqual(e2, x)

    def test_cost_initial_buy(self):
        P, cal, bars = daily_fixture()
        tg = [np.array([[1.0, 1.0, 1.0]])] * P.T
        r0, _ = study.simulate(P, tg, 0.0)
        rc, _ = study.simulate(P, tg, 0.001)
        # constant weights: only the initial buy is traded at the first rebalance... plus rebalancing trades
        self.assertLess(rc[0, 0], r0[0, 0])


class TestBoundedHook(unittest.TestCase):
    def test_bound_only_months_under_90(self):
        P, cal, bars = daily_fixture()
        # Month 1 (under 90%): DDD is a member with no NI, so it is ineligible and the bound adds a phantom.
        P.member = np.hstack([P.member, np.ones((P.T, 1), bool)])
        P.priced = np.hstack([P.priced, np.ones((P.T, 1), bool)])
        P.ni = np.hstack([P.ni, np.array([[0.05], [np.nan], [0.05]])])
        P.ni24 = P.ni.copy()
        P.mcap = np.hstack([P.mcap, np.full((P.T, 1), 300.0)])
        P.ret = np.hstack([P.ret, np.zeros((P.T, 1))])
        P.tickers = list(P.tickers) + ['DDD']
        P.N = 4
        cov = pd.DataFrame({'coverage': [1.0, 0.75, 1.0]})
        rets = np.array([[0.01], [0.02], [0.03]])
        out = study.bound_adjust(P, rets, 0.001, cov)
        self.assertAlmostEqual(out[0, 0], 0.01)
        self.assertAlmostEqual(out[2, 0], 0.03)
        self.assertNotAlmostEqual(out[1, 0], 0.02)   # touched
        # manual: n held names, added = 0.2 * ineligible, sleeve = worst eligible return - 0.20%
        held, idx = study.select(P, 1, 'P0')
        n = held.sum(); inelig = P.member[1].sum() - len(idx); added = 0.2 * inelig
        worst = np.nanmin(P.ret[1, idx])
        exp = (n * 0.02 + added * (worst - 0.002)) / (n + added)
        self.assertAlmostEqual(out[1, 0], exp)


if __name__ == '__main__':
    unittest.main(verbosity=2)
