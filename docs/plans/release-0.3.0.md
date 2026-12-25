# Lucky Predictions v0.3.0: a bad ledger line does not stop the site

_Created 2026-12-25 by the project manager from the maintainer's decision. Replaces nothing. Each code step goes through the devflow agent team via its skill._

## Goals

1. One bad line in the prediction ledger cannot stop the daily run from building the report and the page.

Out of scope: the other follow-ups of 0.2.0 (they are listed in `docs/STATUS.md`), a release step (the project has no releases), and any edit to the ledger's existing lines.

## Who does what

| Step | Who | How |
| --- | --- | --- |
| 1 A ledger line that is not an object stops the daily run | coding session | `/devflow:fix-bug` |

## Steps

### 1 — A ledger line that is not an object stops the daily run

_Added 2026-12-25 from the maintainer's decision (follow-up of 0.2.0 step 10)._

A line in `predictions/ledger.jsonl` that is valid JSON but not an object, such as `[1]` or `5`, stops `run.py daily` before the report and the page are built. Facts, read from the code on 2026-12-25 and not reproduced by running it:

- `ledger.load` in `src/ml/ledger.py` returns whatever each line parses to.
- `_logged_tickets` in `run.py` catches only `OSError` and `ValueError`, so the error leaves `_report_section` and ends the run.
- The cloud deploy runs `run.py daily --no-crawl` on the pushed data, so the same line would also stop the site from updating.
- `score_pending` in `src/ml/score.py` rewrites the whole ledger from the loaded entries. A fix that only skips a bad line would delete it from the file on the next scoring.
- `tests/test_report.py::test_the_daily_report_is_written_when_the_model_loop_or_the_ledger_fails` covers a line that is not JSON, not this case.

The other readers of `ledger.load` are `ledger.find` and `ledger.pending_keys`, `rebuild_scorecard` in `src/ml/score.py`, and `run.py` where it gathers the voters' tickets.

Behaviour map: PA-03 (CLI, A).

**Files:** `src/ml/ledger.py`, `tests/test_report.py`, `docs/BEHAVIOUR.md`, possibly `run.py`, `src/ml/score.py`, `tests/test_scoring.py`, `docs/architecture/models-and-scoring.md`.
**Needs** nothing.
**Escalate:** the ledger and the stored data formats.
**Done when** a regression test with such a line in the ledger fails on the old code and passes on the fix; `run.py daily` then builds the report and the page, for both games, with a warning that says the ledger has a bad line; a test pins that the line is still in the file after a run that scores; PA-03 names the tests, and `docs/BEHAVIOUR.md` § Escapes has the line.

## Order

1 only.

## Status

| Step | State |
| --- | --- |
| 1 A ledger line that is not an object stops the daily run | in progress (2026-12-25 08:30), waiting for the maintainer's yes |
