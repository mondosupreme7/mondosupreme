"""Test-only shadow rule. Not registered in stocks/paper/shadow/rules.json."""


def signals(asof, data):
    """Signal AAA when that session has a bar. Tests supply the bars."""
    day = asof.isoformat() if hasattr(asof, "isoformat") else str(asof)[:10]
    series = ((data or {}).get("bars") or {}).get("AAA") or {}
    if day not in series:
        return []
    return [{"symbol": "AAA"}]
