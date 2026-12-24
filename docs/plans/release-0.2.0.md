# Lucky Predictions v0.2.0: a daily run that publishes

_Created 2026-12-24 by the project manager from the maintainer's decisions. Replaces nothing. Each code step goes through the devflow agent team via its skill._

## Goals

1. The daily run publishes new draws even when the working folder has uncommitted edits.
2. The page never reports a predictor as a discovery because of rounding or because it learned the fixed position law, and each track record covers one algorithm.
3. Two new algorithms worth looking at, neither implying better odds: a bet against chance that can be read every night, and a comparison of ways to play several lines.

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

### 5 — Several lines at once

_Added 2026-12-24 from the maintainer's decision (brainstorm on improving the algorithms)._

Every algorithm so far picks one line. With several lines the choice does change something: how the wins are spread. The brainstorm's figures for 7 lines of 6/55, to be recomputed here, were a chance of at least one line matching 3 or more numbers of 2.2% for a "bao 7" wheel (all 7 lines from 7 numbers), 9.0% for independent random lines and 9.3% for lines sharing no number. The expected value is the same for all of them, because each line's value does not depend on its numbers (ST-04), and it is a loss. Prizes are the project's nominal tiers in `src/config.py`; jackpot sharing is not modelled.

The comparison takes a game and a number of lines, and must handle a count for which a full wheel or fully disjoint lines do not exist (6/45 has room for 7 disjoint lines, 6/55 for 9).

Pure Python. It adds no predictor and logs nothing.

Behaviour map: a new ST entry on W and CLI; ST-04 still holds.

**Files:** `src/portfolio.py` (new), `run.py`, `src/dashboard.py`, `tests/test_portfolio.py` (new), `docs/BEHAVIOUR.md`, `docs/ROADMAP.md`, `docs/architecture/dashboard.md`, `CLAUDE.md`, `README.md`.
**Needs** 4.
**Done when** tests check the probabilities against exact enumeration on a small game and against `ticket_ev` for a single line; a test pins R3: the expected value is equal for every way of playing the same number of lines, and the report states it beside the probabilities; the CLI command and the W card show the comparison for both games; the new ST entry names the tests; the roadmap lists the item as shipped.

## Order

1, then 2, 3, 4, 5, one at a time: 2 to 5 share `src/dashboard.py`, and every step edits `docs/BEHAVIOUR.md`. The bug fix 2 goes before the features.

## Status

| Step | State |
| --- | --- |
| 1 Daily push with uncommitted edits | done 2026-12-24 (0266c59): `daily.bat` pulls with `--autostash`; test and PA-06 added; CI green; needs a human: check `logs/daily.log` after a run with an uncommitted edit |
| 2 False "significant" on the ceiling card | stopped (2026-12-24 13:14): scoring, CLI and docs done (c78be03, CI green); the dashboard card is left, waiting for the uncommitted page redesign in `src/dashboard.py` to be committed; models as the board sets them, no mismatch; see Tried |
| 3 One track record per algorithm | — |
| 4 Bet against chance | — |
| 5 Several lines at once | — |
