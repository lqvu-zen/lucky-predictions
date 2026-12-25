# Lucky Predictions v0.2.0: a daily run that publishes

_Created 2026-12-24 by the project manager from the maintainer's decisions. Replaces nothing. Each code step goes through the devflow agent team via its skill._

## Goals

1. The daily run publishes new draws even when the working folder has uncommitted edits.
2. The page never reports a predictor as a discovery because of rounding or because it learned the fixed position law, and each track record covers one algorithm.
3. Two new algorithms worth looking at, neither implying better odds: a bet against chance that can be read every night, and a comparison of ways to play several lines.
4. The page and the daily report show one ticket per strategy and draw, and the new layout works on a phone without the leftovers of the 2026-12-24 redesign.
5. Days since a number last came up are counted in Vietnam time wherever they are shown.

Out of scope for goals 2 and 3: editing or deleting past ledger entries, torch, new games, retuning models already near the ceiling, and any wording that implies better odds.

## Decisions

| # | Question | Default | Why | Confirm? |
|---|---|---|---|---|
| D1 | What happens to the 160 tickets with version `bf`? | Left out of every score on the page and in the CLI, the older record included; their lines stay in the files | Those inspected were created after their draw, and the maintainer thinks the backfill was a mistake | no; the maintainer answered 2026-12-24 12:41: "chắc là nhầm" (probably a mistake) |
| D2 | Does the leaderboard restart at the current algorithms? | Yes, with the older record beside it | Otherwise every improvement is diluted by old tickets under the same name | default chosen by the project manager; the maintainer may change it before step 3 |

## Who does what

| Step | Who | How |
|---|---|---|
| 1 Daily push with uncommitted edits | coding session | `/devflow:fix-bug` |
| 2 False "significant" on the ceiling card | coding session | `/devflow:fix-bug` |
| 3 One track record per algorithm | coding session | `/devflow:add-feature` |
| 4 Bet against chance | coding session | `/devflow:add-feature` |
| 5 Several lines at once | coding session | `/devflow:add-feature` |
| 6 Two different for-fun tickets for one draw | coding session | `/devflow:fix-bug` |
| 7 Leftovers of the dashboard redesign | coding session | `/devflow:add-feature` |
| 8 "Most overdue" counts days in Vietnam time | coding session | `/devflow:fix-bug` |
| 9 The same model pick before and after logging | coding session | `/devflow:add-feature` |
| 10 The daily report shows the logged tickets | coding session | `/devflow:add-feature` |

## Review Focus

- **R1** The page calls a predictor significant when it only knows the fixed position law, or because its score was rounded.
- **R2** A ticket written after its draw, or by an older algorithm, counts in the current track record.
- **R3** The several-lines card reads as a better bet, when the expected loss per line is unchanged.

## Steps

### 1 — Daily push with uncommitted edits

_Added 2026-12-24 from the maintainer's decision._

`daily.bat` commits `data/` and `predictions/`, then runs `git pull --rebase` without `--autostash`, then `git push`. Git refuses a rebase pull while tracked files have uncommitted changes, and devflow sessions can leave status and plan edits uncommitted. `CLAUDE.md` and `README.md` already say the pull uses `--autostash`; `docs/architecture/crawler-and-daily-run.md` lists the mismatch under "Flagged / unverified". The tests workflow may not be able to run a batch file, so check where the regression test can run. `daily.bat` is the maintainer's to run.

Behaviour map: a new PA entry on surface A.

**Files:** `daily.bat`, `tests/test_daily_bat.py` (new), `docs/BEHAVIOUR.md`, `docs/architecture/crawler-and-daily-run.md`.
**Needs** nothing.
**Done when** a regression test fails on the current `daily.bat` and passes on the fix; A: the daily run's pull succeeds with an uncommitted tracked edit in the folder; the new PA entry names the test; the area doc no longer flags the `--autostash` mismatch.

### 2 — False "significant" on the ceiling card

_Added 2026-12-24 from the maintainer's decision (brainstorm on improving the algorithms)._

On 2026-12-24 `run.py ceiling power_645` printed "Šidák p = 0.0296 — SIGNIFICANT, investigate" and put `perpos-hgb` above its band. Facts:

- `src/ml/score.py` stores `mean_pos_score` rounded to 4 decimals, and `null_p_value` in `src/ml/ceiling.py` compares it with unrounded simulated scores using `>=`, so a score that was rounded up loses its ties. A recomputation without rounding, not yet repeated, gave a corrected p of about 0.051.
- The null in `simulate_null` is a random ticket. A model that knows only the fixed position law really does score above it (6/45: 0.080 against 0.0523), so good models will be flagged in time without any edge. "Better than a random ticket" and "better than the law allows" are different claims, and only the second would be a discovery.
- The card's fixed text in `src/dashboard.py` says "Every dot sits inside its bar", whatever the data shows.
- `README.md` quotes 13 predictors and a Šidák p of 0.151; there are 15 predictors now.

Behaviour map: ST-05 (W CLI).

**Files:** `src/ml/ceiling.py`, `src/ml/score.py`, `src/dashboard.py`, `tests/test_ceiling.py`, `README.md`, `docs/BEHAVIOUR.md`, `docs/architecture/models-and-scoring.md`, possibly `docs/architecture/dashboard.md`, `docs/how-the-model-works.md`.
**Needs** 1.
**Escalate:** scoring and the stored scorecard format.
**Done when** a regression test shows a score equal to a simulated one keeps its tie after storage, failing on the old code; a test pins R1: a predictor that always plays the law's optimal ticket is not reported as beating what the law allows, while a planted predictor that does beat it is; W and CLI state the two comparisons separately, and the card's text follows the data; ST-05 names the tests.

**Tried:** 2026-12-24: the fix without the card shipped as c78be03 (the maintainer's choice, because `src/dashboard.py` held another redesign's uncommitted edits); left: the card shows `p_law` beside `p_value`, both corrected p-values, `verdict` and `band_note`, uses `any_beats_law` as the discovery flag, loses its two fixed claims, and ST-05 drops its note about W. Redefining `any_significant` as the law test failed review: the committed card prints it beside `sidak_p`.

### 3 — One track record per algorithm

_Added 2026-12-24 from the maintainer's decision (brainstorm on improving the algorithms)._

`rebuild_scorecard` in `src/ml/score.py` groups by model name only, and the `version` written by `_run_ml_loop` in `run.py` is a run timestamp. Models changed under the same names on 2026-09-29 (`cd98285`, mode decoding), so `chain-ridge` shows an expected score of 0.0518 while its next 6/55 ticket is worth 0.0645. Separately, 160 entries have version `bf`; those inspected target draws in July 2026 but were created on 2026-07-22, after those draws. They count like any other ticket, against the rule that a prediction is logged before its draw.

New tickets carry an algorithm version. The leaderboard, trend, simulated net result and p-values use the current algorithm's tickets, with the older record shown apart (D2). The `bf` tickets count in neither (D1). Past lines in `predictions/ledger.jsonl` and `predictions/scored.jsonl` are not edited; older tickets are told apart from what they already hold. Predictors whose method did not change on 2026-09-29 should not lose their record; check each one against that commit.

Behaviour map: TK-02 (A CLI), TK-03 (A CLI W), TK-04 (W).

**Files:** `run.py`, `src/ml/ledger.py`, `src/ml/score.py`, `src/ml/ceiling.py`, `src/dashboard.py`, `tests/test_scoring.py`, `docs/BEHAVIOUR.md`, `docs/architecture/models-and-scoring.md`, `docs/architecture/dashboard.md`, possibly `README.md`.
**Interfaces:** produces, for step 4, the scorecard's separation of the current algorithm's tickets from older ones, without the `bf` tickets; the design names it.
**Needs** 2.
**Escalate:** the ledger, scoring and the stored data formats.
**Done when** tests on temporary files show that a new ticket is logged with its algorithm version and once per model and draw, that scoring keeps the version, and that existing lines keep their content apart from the `scored` flag; a test pins R2: tickets of an older algorithm stay out of the current record, and `bf` tickets stay out of both records, the trend and the draw history; W shows the current record with the older one apart, and still renders when a predictor has no current scored draws; TK-02, TK-03 and TK-04 name their tests.

### 4 — Bet against chance

_Added 2026-12-24 from the maintainer's decision (brainstorm on improving the algorithms)._

The ceiling card corrects for the number of predictors but not for being read again after every draw. An e-process (test martingale) does: each predictor starts with 1 unit and bets on its own skill, and if it has none the chance of its wealth ever reaching 20 is at most 5% (Ville's inequality). Two lines are needed: against a random ticket, which a model that knows the position law may beat over time, and against the ceiling, where growth would be a real discovery. The bound is per predictor, so the page must also account for testing many of them. Bets for a draw may use only earlier draws.

Pure Python, so the dashboard still builds on the core dependencies. It adds no predictor.

Behaviour map: a new ST entry on W and CLI; PA-05 still holds.

**Files:** `src/ml/evalue.py` (new), `run.py`, `src/dashboard.py`, `tests/test_evalue.py` (new), `docs/BEHAVIOUR.md`, `docs/ROADMAP.md`, `docs/architecture/models-and-scoring.md`, `docs/architecture/dashboard.md`, `CLAUDE.md`, `README.md`.
**Interfaces:** consumes the scorecard's current-algorithm record from step 3.
**Needs** 3.
**Done when** tests show that skill-free predictors reach 20 in at most about 5% of simulated histories even when checked after every draw, that a planted cheating predictor is caught, and that a player of the law's optimal ticket is not caught by the ceiling line; a test pins R1 for this card; the CLI command and the W card show both lines and say what they mean; the new ST entry names the tests; the roadmap lists the item as shipped.

**Tried:** 2026-12-24: built the approved design (132 passed; left uncommitted in the working folder: `src/ml/evalue.py`, `tests/test_evalue.py` and edits to `run.py`, `src/dashboard.py`, four docs, `CLAUDE.md`, `README.md`); review found the design's `lone_note` wording untrue: on 6/45 it says 8 predictors reaching 20 but not 440 is expected now and then with 22 bets, though all 8 are on the random line, where knowing the position law explains it and several share tickets. Left: the maintainer's wording, the README test count (97 to 110), a test for the sort by date, re-review. The design is at `C:\Users\Admin\AppData\Local\Temp\claude\s\888344927986\scratchpad\step4-plan.md` (temporary).

### 5 — Several lines at once

_Added 2026-12-24 from the maintainer's decision (brainstorm on improving the algorithms)._

Every algorithm so far picks one line. With several lines the choice does change something: how the wins are spread. The brainstorm's figures for 7 lines of 6/55, to be recomputed here, were a chance of at least one line matching 3 or more numbers of 2.2% for a "bao 7" wheel (all 7 lines from 7 numbers), 9.0% for independent random lines and 9.3% for lines sharing no number. The expected value is the same for all of them, because each line's value does not depend on its numbers (ST-04), and it is a loss. Prizes are the project's nominal tiers in `src/config.py`; jackpot sharing is not modelled.

The comparison takes a game and a number of lines, and must handle a count for which a full wheel or fully disjoint lines do not exist (6/45 has room for 7 disjoint lines, 6/55 for 9).

Pure Python. It adds no predictor and logs nothing.

Behaviour map: a new ST entry on W and CLI; ST-04 still holds.

**Files:** `src/portfolio.py` (new), `run.py`, `src/dashboard.py`, `tests/test_portfolio.py` (new), `docs/BEHAVIOUR.md`, `docs/ROADMAP.md`, `docs/architecture/dashboard.md`, `CLAUDE.md`, `README.md`.
**Needs** 4.
**Done when** tests check the probabilities against exact enumeration on a small game and against `ticket_ev` for a single line; a test pins R3: the expected value is equal for every way of playing the same number of lines, and the report states it beside the probabilities; the CLI command and the W card show the comparison for both games; the new ST entry names the tests; the roadmap lists the item as shipped.

### 6 — Two different for-fun tickets for one draw

_Added 2026-12-24 from the maintainer's decision (follow-up of the dashboard redesign, 15b58f6)._

On 2026-12-24, for `power_655` and the draw of 2026-12-24, the "overdue" line in the "For-fun lines" card read 11 32 35 41 48 53, and the logged `fun-overdue` ticket in the "Tickets for the draw of" card read 11 32 35 39 48 52. Facts:

- `_product_payload` in `src/dashboard.py` calls `suggest_all` again at every build, seeded by the next draw date.
- `_run_ml_loop` in `run.py` calls `suggest_all` with the same kind of seed and logs the result once per model and draw.
- A logged ticket is never edited (Architecture rules), so the ledger line stays as it is.

Behaviour map: TK-05 (W) and a new TK entry.

**Files:** `src/dashboard.py`, `tests/test_dashboard.py`, `docs/BEHAVIOUR.md`, possibly `run.py`, `src/predict.py`, `docs/architecture/dashboard.md`.
**Needs** 2.
**Done when** a regression test fails on the current code and passes on the fix; W: for a draw that has a logged ticket, every place on the page shows that ticket for that strategy, on both games; a draw with nothing logged yet still shows the for-fun lines; no existing line in `predictions/` changes; the new TK entry names the test.

### 7 — Leftovers of the dashboard redesign

_Added 2026-12-24 from the maintainer's decision (follow-up of the dashboard redesign, 15b58f6)._

The reviews of 15b58f6 left these in `src/dashboard.py`:

- At 375px each past-predictions table is wider than its box, so the score and hits columns need a sideways scroll nested in a vertical one.
- The game tabs, the checker inputs and Quick pick render in the browser's default font; `docs/DESIGN.md` says Inter for everything that is not a heading or figure.
- `markScrollers` names every scrolling table after its card's first heading, so "Real P/L to date" is announced as the bankroll card, and history tables repeat one name.
- `markScrollers` runs on load and on a tab change only, so after a rotation or resize a newly overflowing table gets no tab stop or name.

Behaviour map: PA-07 (W).

**Files:** `src/dashboard.py`, `tests/test_dashboard.py`, `docs/BEHAVIOUR.md`, possibly `docs/architecture/dashboard.md`, `docs/DESIGN.md`.
**Needs** 6.
**Done when** W at 320 and 375px on both games: each past-predictions row shows its score without a sideways scroll, and the page still never scrolls sideways; tabs, inputs and Quick pick use Inter; each scrolling region has a name of its own that matches what it holds, also after a resize; a test pins what can be checked without a browser, and the rest is checked in one and reported.

### 8 — "Most overdue" counts days in Vietnam time

_Added 2026-12-24 from the maintainer's decision (follow-up of step 6, 28d635a)._

`days_since_last` in `src/analyze.py` falls back to `datetime.now().date()`, the machine's local date, against the rule that draw dates use `VN_TZ`. `summary` calls it without a date, so a build on a UTC runner between 00:00 and 07:00 Vietnam time counts one day short. "Most overdue" shows on the dashboard, in `run.py analyze` and in the daily report. Step 6 made the "overdue" line count from the last recorded draw, so it does not depend on this.

Behaviour map: ST-01 (W CLI).

**Files:** `src/analyze.py`, `tests/test_stats.py`, `docs/BEHAVIOUR.md`.
**Needs** 6.
**Done when** a regression test with a clock on which the machine's date and the Vietnam date differ fails on the current code and passes on the fix; W and CLI count from the Vietnam date; ST-01 names the test.

### 9 — The same model pick before and after logging

_Added 2026-12-24 from the maintainer's decision (follow-up of step 6, 28d635a)._

Since step 6, `_product_payload` in `src/dashboard.py` shows the logged `joint-grid` ticket as the "model pick" of the number × position map. With nothing logged for the next draw it takes the optimal ticket of the raw empirical grid, while the ticket logged later comes from `predict_next` in `src/ml/joint.py`, which first blends that grid with the law. So the pick for one draw can change when the daily run logs it. The daily report already uses `predict_next`. The page must still build without the `ml` extra, and the card's text must stay true of the pick it shows.

Behaviour map: TK-06 (W).

**Files:** `src/dashboard.py`, `tests/test_dashboard.py`, `docs/BEHAVIOUR.md`, `docs/architecture/dashboard.md`, possibly `src/ml/joint.py`.
**Needs** 6.
**Done when** a test shows that, for the same draws, the pick with nothing logged equals the ticket `joint-grid` would log, failing on the current code; W on both games: a logged pick is still shown as logged; TK-06 names the test.

### 10 — The daily report shows the logged tickets

_Added 2026-12-24 from the maintainer's decision (follow-up of step 6, 28d635a)._

`_report_section` in `run.py` calls `joint.predict_next` and `suggest_all` again and never reads what is logged, so after new data or a code change the report can differ from the page. `cmd_daily` builds the report before `_run_ml_loop` logs the next draw's tickets, so at that point they are often not logged yet. A logged ticket is never edited (Architecture rules). The report is a local file and a workflow artifact, not part of the published site. `run.py predict` also recomputes the for-fun lines; it is not part of this step.

Behaviour map: TK-06 gains the CLI surface.

**Files:** `run.py`, `tests/test_report.py` (new), `docs/BEHAVIOUR.md`, possibly `src/ml/ledger.py`, `docs/architecture/crawler-and-daily-run.md`, `README.md`.
**Needs** 6.
**Done when** tests on temporary files show that the report of a daily run shows the tickets logged for the next draw, for-fun lines and model pick, on both games, also for a draw logged by that same run, failing on the current code; a draw with nothing logged still gets its lines; the report still builds without the `ml` extra; no existing line in `predictions/` changes; TK-06 names the test.

## Order

1, then 2, 6, 8, 3, 4, 5, 9, 10, 7, one at a time: all but 1, 8 and 10 share `src/dashboard.py`, and every step edits `docs/BEHAVIOUR.md`. The bug fixes 2, 6 and 8 go before the features; 7 is polish and goes last.

## Status

| Step | State |
| --- | --- |
| 1 Daily push with uncommitted edits | done 2026-12-24 (0266c59): `daily.bat` pulls with `--autostash`; test and PA-06 added; CI green; needs a human: check `logs/daily.log` after a run with an uncommitted edit |
| 2 False "significant" on the ceiling card | done 2026-12-24 (c78be03 scoring, CLI and docs; c9bc530 the card): exact scores, random and law comparisons stated separately; 8 tests, ST-05 and an escape line; CI green; models as the board sets them, no mismatch |
| 3 One track record per algorithm | done 2026-12-24 (49f8cce, d4129b9): tickets carry an algorithm number, current and older records apart, `bf` and `backfill` in neither; `fun-overdue` restarts; 8 test functions, TK-02 to TK-04; CI red on 49f8cce (reworded comment), green on d4129b9; needs a human: look at the live page after the next daily run; follow-ups: "no record yet" label beside an older record, `test_scoring.py` needs the `ml` extra to collect; models as the board sets them, no mismatch |
| 4 Bet against chance | done 2026-12-24 (475612b): each predictor bets on itself against a random ticket and against the ceiling, `run.py evalue` and a dashboard card; the note on predictors short of the bar reworded after the first review; 16 test functions, ST-08, PA-05 guarded in part; CI green; needs a human: look at the live page after the next data push, on a phone too; models as the board sets them, no mismatch |
| 5 Several lines at once | done 2026-12-24 (0d5c149): wheel, random and spread-out lines compared by chance of any prize beside the shared expected loss, `run.py portfolio` and a dashboard card; one doc claim fixed after the first review; 12 test functions, ST-09 (card guarded in its template only); CI green; needs a human: look at the live card after the next data push, on a phone too; the three test gaps (card filled, wheel text, line order) closed the same day; models as the board sets them, no mismatch |
| 6 Two different for-fun tickets for one draw | done 2026-12-24 (28d635a): logged for-fun and model-pick tickets shown, "overdue" counts from the last draw; 5 test functions, TK-06 and an escape line; CI green; needs a human: look at the rendered for-fun card and map; follow-ups: "Most overdue" uses local time, the unlogged model pick and the daily report still recompute; models as the board sets them, no mismatch |
| 7 Leftovers of the dashboard redesign | done 2026-12-25, d49f04f: two-line past-prediction rows below 820px, Inter in tabs and controls, each scrolling table named and re-marked on resize; CI green; widths checked in headless Edge, not on a real phone |
| 8 "Most overdue" counts days in Vietnam time | done 2026-12-24 (c99aa55): counts from the Vietnam date; 2 test functions, ST-01 and an escape line; CI green; live page updates at the next data push; models as the board sets them, no mismatch |
| 9 The same model pick before and after logging | done 2026-12-25 (ec82606): an unlogged pick comes from `joint.predict_next`, as the daily run logs it, and the card note says the counts usually get no weight; 1 test function, TK-06; CI green; needs a human: look at the live card after the next data push; follow-up: the "model pick" label is unstyled, as before; models as the board sets them, no mismatch |
| 10 The daily report shows the logged tickets | done 2026-12-25 (4f20686): the daily run scores and predicts before writing the report, which shows the logged tickets and computes the rest; 5 test functions in `tests/test_report.py`, TK-06, PA-03, PA-05; CI green; needs a human: compare `reports/latest.md` with the page after the next daily run; follow-ups: the same-run test uses a fake model loop, a ledger line that is JSON but not an object still stops the run, `run.py predict` still recomputes; models as the board sets them, no mismatch |
