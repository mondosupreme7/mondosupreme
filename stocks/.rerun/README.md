# Rerun a workflow

A commit on `main` that edits one of these files starts the matching workflow. `workflow_dispatch` is still available; use the file when dispatch returns 403.

To rerun, edit the matching file (for example, put a timestamp in `stocks/.rerun/screener`) in a one-line pull request or a commit to `main`.

- `stocks/.rerun/screener` starts Update oversold stock screener.
- `stocks/.rerun/day-trade` starts Paper day-trade book.

The push runs the scheduled path. New York time, the NYSE calendar, and the once-per-session check still decide whether a scan or a paper step is due. An edit while nothing is due exits without writing a second result.

The workflows commit their data files only. They do not write under `stocks/.rerun/`, so the commit that publishes a result does not start another run.
