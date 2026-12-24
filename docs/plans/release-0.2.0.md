# Lucky Predictions v0.2.0: a daily run that publishes

_Created 2026-12-24 by the project manager from the maintainer's decisions. Replaces nothing. Each code step goes through the devflow agent team via its skill._

## Goals

1. The daily run publishes new draws even when the working folder has uncommitted edits.

## Decisions

| # | Question | Default | Why | Confirm? |
|---|---|---|---|---|

## Who does what

| Step | Who | How |
|---|---|---|
| 1 Daily push with uncommitted edits | coding session | `/devflow:fix-bug` |

## Steps

### 1 — Daily push with uncommitted edits

_Added 2026-12-24 from the maintainer's decision._

`daily.bat` commits `data/` and `predictions/`, then runs `git pull --rebase` without `--autostash`, then `git push`. Git refuses a rebase pull while tracked files have uncommitted changes, and devflow sessions can leave status and plan edits uncommitted. `CLAUDE.md` and `README.md` already say the pull uses `--autostash`; `docs/architecture/crawler-and-daily-run.md` lists the mismatch under "Flagged / unverified". The tests workflow may not be able to run a batch file, so check where the regression test can run. `daily.bat` is the maintainer's to run.

Behaviour map: a new PA entry on surface A.

**Files:** `daily.bat`, `tests/test_daily_bat.py` (new), `docs/BEHAVIOUR.md`, `docs/architecture/crawler-and-daily-run.md`.
**Needs** nothing.
**Done when** a regression test fails on the current `daily.bat` and passes on the fix; A: the daily run's pull succeeds with an uncommitted tracked edit in the folder; the new PA entry names the test; the area doc no longer flags the `--autostash` mismatch.

## Order

1.

## Status

| Step | State |
| --- | --- |
| 1 Daily push with uncommitted edits | in progress (2026-12-24 12:01) |
