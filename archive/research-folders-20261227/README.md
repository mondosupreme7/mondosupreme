# Archive of unsaved research artifacts (2026-12-27)

Small, unique files (code, notes, PREREG/REPORT files, logs, result tables and JSON summaries) copied from six old research folders on the shared work box before disk cleanup. Each file was compared by git blob hash against every blob in the repository history and on every remote branch; only files with no identical copy in the repository are here. Paths mirror the original folders: `archive/research-folders-20261227/<folder>/<original path>`.

Bulk data (price, bar and quote caches, parquet/pickle/CSV downloads, SEC bulk extracts, virtualenvs and clean repo clones) was treated as regenerable and is not archived.

Where a file contained the owner's personal name, the name was replaced with "the owner". No secrets, tokens, .env files or credentials were found in the archived files.

Not archived (binary or non-UTF-8, kept on the box instead): `strategy-scout-research/reports/scan-summary-2026-12-24.docx`, `strategy-scout-research/reports/scan-summary-2026-12-24.pdf`, `strategy-scout-research/reports/preview/*.png`, `event-ideas-1224/scratch/ctx2.txt` (UTF-16), `swing-gate-reopen/prof` (binary profiler dump).

## strategy-scout-research
Candidate notes (`candidates/`), run logs (`runs/`), screen write-ups and scripts (`screens/`), the report builder (`reports/build_report.py`) and the delisted-data note (`sources/`). These files also stay on the box, because Strategy Scout's scan routine reads this folder.

## prereg-struct-counts
Exploratory scripts, logs and coverage tables (insider cluster buys and net share issuance counts) that fed later studies. SEC bulk downloads (`companyfacts.zip`, FSDS and Form 4 extracts) are not archived.

## swing-gate-reopen
Helper scripts (`work/load.py`, `work/validate_prefilter.py`), run logs, and the universe, sector and earnings inputs used by the study. The study's PREREGISTRATION, REPORT, code and result tables are already in `paper-trading/practice/backtests/swing-gate-reopen/`.

## dt-backtest
The original Study 1 (IEX 1-minute bars) pre-registration and report (`results/PREREGISTRATION.md`, `results/REPORT.md`), its scripts, summaries, per-day and blocked-signal tables, trade lists, and the SIP rerun tables not already committed. The SIP rerun record is in `paper-trading/practice/backtests/study1-sip/`.

## pr389-guardrails
`STATUS.md`, `PREREG.sha256`, the engine diff, and scratch scripts, logs, checkpoints and dev trade lists. PREREG, RESULTS, study code and summaries are already in `paper-trading/practice/backtests/pr389-guardrails/`.

## event-ideas-1224
`STATUS.md`, the RULES sha256 files, and the scratch scripts, logs, intermediate tables and result JSON for the splits, lazy-prices and late-filing (NT) screens. The RULES and RESULTS files are already in `paper-trading/practice/backtests/event-ideas-1224/`.
