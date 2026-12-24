# Paper decision logs

Paper only. Each engine appends one JSON object per signal evaluation to
`decisions/YYYY-MM-DD.jsonl`. The listed keys stay exact:

`decision`, `ticker`, `shares`, `entry_type`, `stop_loss`, `take_profit`,
`risk_dollars`, `rationale`, `data_checks_passed`.

A `timestamp` field is added beside those keys. These files are not orders
and they are not financial advice.
