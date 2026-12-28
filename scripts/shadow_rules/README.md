# Shadow rule plugins

Each live rule in `stocks/paper/shadow/rules.json` names an `id`. The tracker loads `scripts/shadow_rules/<id>.py`, which must expose:

```python
def signals(asof, data):
    """Return a list of {"symbol": "TICKER"} for names that signal on asof's close."""
```

`data` holds `bars` (session-keyed OHLC), `universe`, `exclude`, and the rule's liquidity filter. A new near-miss idea is a small PR: one plugin module plus one registry row. Retired rules stay in the registry with `"retired": true` and take no new signals.

These plugins never trade money and never count as a Strategy Tester pass.
