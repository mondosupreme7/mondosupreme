
## Shared daily table

`load_panel` reads the shared table at `/workspace/smallcap-universe/table/` (partitioned by year). See `TABLE.md` for the schema, the loader `smallcap_table.py`, the rebuild command, the test-window lock and the rule that `fwd_` columns are outcome labels and never features.
