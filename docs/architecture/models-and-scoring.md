# Models and scoring

How a predictor's ticket is produced, logged before its draw, scored after it and summarised. Read this before adding a model or changing decoding or the scorecard. Crawling and page rendering have their own docs.

## Flow

[`_run_ml_loop`](../../run.py) drives one cycle. [`score_pending`](../../src/ml/score.py) matches unscored ledger entries to draws loaded by [`load_draws`](../../src/analyze.py), appends to the scored file and rewrites the ledger. It then asks every predictor for the next draw's ticket, adds the fun strategies from [`suggest_all`](../../src/predict.py) and a [`consensus_ticket`](../../src/ml/decode.py), and logs each with [`append`](../../src/ml/ledger.py), which stamps the number of the model's current algorithm. [`rebuild_scorecard`](../../src/ml/score.py) splits the scored lines with [`split_by_algorithm`](../../src/ml/score.py) and writes the summary the dashboard reads: `models` for the current algorithms, `older` for the earlier ones. [`summary`](../../src/ml/evalue.py) reads the scored lines themselves, not the scorecard, and bets on each current record draw by draw against a random ticket and against the ceiling.

A regression model turns its output into a ticket through [`decode`](../../src/ml/decode.py): prediction plus out-of-fold residuals give a distribution per position, and [`optimal_ticket`](../../src/ml/optimal.py) picks the best ascending line. The joint model starts from [`cv_grid`](../../src/ml/proper.py) instead.

## Invariants

- **The score rewards the most likely value per position, not the mean.** Rounding a regressor's mean drops it to the level of a random ticket.
- **Scoring is by draw date.** An entry whose `target_date` never gets a result stays pending.
- **One entry per game, model and target date.** [`pending_keys`](../../src/ml/ledger.py) is what stops a second run logging duplicates.
- **A ledger line that is not an object is ignored, never deleted.** [`load`](../../src/ml/ledger.py) skips it, [`score_pending`](../../src/ml/score.py) writes its text back unchanged, and the [daily run](../../run.py) warns with its line number. Rewrite the ledger from [`read_lines`](../../src/ml/ledger.py), not from `load`.
- **One record per algorithm.** A model's number is one plus its entries in [`METHOD_CHANGES`](../../src/ml/ledger.py). [`algorithm_of`](../../src/ml/ledger.py) reads the stamp, or, on a line logged before stamps existed, compares its `version` (when it was made) with those times. Never use `target_date` for this: a draw can hold tickets made on both sides of a change.
- **A ticket written after its draw counts nowhere.** Its `version` is one of [`AFTER_DRAW_VERSIONS`](../../src/ml/ledger.py); it stays in the scored file but is in neither record, nor in the trend or history.
- **Consensus is logged last.** It votes over the unscored entries already logged for that draw.
- **Compare exact scores.** Rounded scorecard fields are for display; `pos_hits_total` is for tests. A rounded score loses its ties with the simulated ones.
- **A bet is fixed before its draw.** The staking plan in [`wealth_path`](../../src/ml/evalue.py) estimates nothing from the draw it bets on, which is what makes checking after every draw safe.
- **[`SHARES`](../../src/ml/evalue.py) are never retuned on the recorded scores.** Retuning voids the bound.
- **The bar counts every bet opened.** It grows with each model and algorithm that has a scored line, older algorithms included.
- **A retired predictor's record still counts.** It gets no new ticket, but its logged tickets are still scored, its record stays in the scorecard and in the correction of [`with_observed`](../../src/ml/ceiling.py), and its bets stay in [`summary`](../../src/ml/evalue.py). Dropping a predictor's record after seeing it would hide a comparison that was made.
- **The joint model is pure Python.** The dashboard and daily report import it without the `ml` extra.

## Recipe

To add a predictor:

1. Write a module in `src/ml/` with `predict_next(name)` returning `target_date` and `ticket`, plus `backtest` and `format_backtest`, reusing [`pos_summary`](../../src/ml/decode.py).
2. Register it in [`_run_ml_loop`](../../run.py) and add its `ml-predict-*` and `ml-backtest-*` commands in [`main`](../../run.py).
3. Add it to `train_all.bat` and `predict_all.bat`.
4. Test that its ticket is valid, as `tests/test_models.py` does.

To change a predictor's method:

1. In the same commit, append the change's local ISO time to the model's entry in [`METHOD_CHANGES`](../../src/ml/ledger.py). Its tickets so far move to the older record and its current one starts empty.
2. Do this for any change that can give another ticket from the same draws, a changed decoder or seed included. `test_a_predictor_at_the_same_algorithm_repeats_its_logged_ticket` fails when a pure-Python predictor changes without it.
3. A change restarts that predictor's wealth in the betting record and raises the bar for every predictor in the game.
4. Bump `consensus` when its voting rule or its set of voters changes, not when one voter is bumped.
5. Refresh that test's literal, and its algorithm number, from a ticket the new method has logged. Until then the model's case is skipped.

To retire a predictor:

1. Unregister it in [`_run_ml_loop`](../../run.py).
2. Delete its module, its commands in [`main`](../../run.py) and its steps in `train_all.bat` and `predict_all.bat`.
3. Keep its entry in [`METHOD_CHANGES`](../../src/ml/ledger.py). Without it, its older tickets become its current record.
4. Leave its ledger and scored lines as they are.
5. Bump `consensus` in the same commit: its set of voters has changed.

## Gotchas

- **The leaderboard is mostly luck.** Judge a model change by [`law_pos_score`](../../src/ml/decode.py), not by realized score over a few dozen draws.
- **More predictors raise the odds of a false "winner".** [`with_observed`](../../src/ml/ceiling.py) corrects for the number compared and makes two comparisons: against a random ticket, and against a player of the law's best ticket. Only beating the second is a discovery; knowing the fixed law is enough to beat the first.
- **The random line detects a better-placed ticket, not skill.** A fixed or habitual ticket whose law score is above a random ticket's breaks that line's null and grows. It differs from [`simulate_null`](../../src/ml/ceiling.py), which holds one random ticket for a whole run, so a test of this line draws a fresh ticket every draw.
- **The set of bets can grow.** A new bet raises the bar and a mark can disappear. The chance of ever marking a skill-free predictor over all future days can then drift slightly above 5% (the union bound is about 6.5% at most after 8 more bets on 22). Dependent or identical predictors need no extra correction: the bound is a union bound.

## Flagged / unverified

- The chain, per-position classifier, sampler, genetic, residual and independence modules were not read; only their callers were.
