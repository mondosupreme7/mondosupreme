# Near-miss: 20-day loser reversal, liquid non-S&P 500, 10-day hold

Not passed. Local research note, Sat Dec 26, 2026.

- Rule screened: each week-end, among eligible stocks (not point-in-time S&P 500, prior close >= $5, prior 20-day ADV >= $5M, ETFs excluded, delisted names included), long the bottom decile of trailing 20-day return. Hold 10 trading days, close to close.
- Dev 2016–2020: n=42,881, 257 weeks. Mean excess vs same-date equal-weight eligible universe +0.522%. Median excess +0.062%. Winsorized at 1/99: +0.409%. Excluding 2020: +0.451%. Top 1% of trades account for more than 100% of summed excess.
- 2016+ event count: 106,892 stock-weeks (counts only).
- MDE IR: 2.80/sqrt(257) = 0.175.
- Spread: assumed 0.15% quoted, about 0.15% round trip. Mean excess after that spread is about +0.37%, below 0.40%.
- Why not passed: typical trade is near zero; mean depends on a small right tail; overlaps skipped short-term reversal after extreme drops.
