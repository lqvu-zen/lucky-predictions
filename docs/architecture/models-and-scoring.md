# Models and scoring

How a predictor's ticket is produced, logged before its draw, scored after it and summarised. Read this before adding a model or changing decoding or the scorecard. Crawling and page rendering have their own docs.

## Flow

[`_run_ml_loop`](../../run.py) drives one cycle. [`score_pending`](../../src/ml/score.py) matches unscored ledger entries to draws loaded by [`load_draws`](../../src/analyze.py), appends to the scored file and rewrites the ledger. It then asks every predictor for the next draw's ticket, adds the fun strategies from [`suggest_all`](../../src/predict.py) and a [`consensus_ticket`](../../src/ml/decode.py), and logs each with [`append`](../../src/ml/ledger.py). [`rebuild_scorecard`](../../src/ml/score.py) writes the summary the dashboard reads.

A regression model turns its output into a ticket through [`decode`](../../src/ml/decode.py): prediction plus out-of-fold residuals give a distribution per position, and [`optimal_ticket`](../../src/ml/optimal.py) picks the best ascending line. The joint model starts from [`cv_grid`](../../src/ml/proper.py) instead.

## Invariants

- **The score rewards the most likely value per position, not the mean.** Rounding a regressor's mean drops it to the level of a random ticket.
- **Scoring is by draw date.** An entry whose `target_date` never gets a result stays pending.
- **One entry per game, model and target date.** [`pending_keys`](../../src/ml/ledger.py) is what stops a second run logging duplicates.
- **Consensus is logged last.** It votes over the unscored entries already logged for that draw.
- **Compare exact scores.** Rounded scorecard fields are for display; `pos_hits_total` is for tests. A rounded score loses its ties with the simulated ones.
- **The joint model is pure Python.** The dashboard and daily report import it without the `ml` extra.

## Recipe

To add a predictor:

1. Write a module in `src/ml/` with `predict_next(name)` returning `target_date` and `ticket`, plus `backtest` and `format_backtest`, reusing [`pos_summary`](../../src/ml/decode.py).
2. Register it in [`_run_ml_loop`](../../run.py) and add its `ml-predict-*` and `ml-backtest-*` commands in [`main`](../../run.py).
3. Add it to `train_all.bat` and `predict_all.bat`.
4. Test that its ticket is valid, as `tests/test_models.py` does.

## Gotchas

- **The leaderboard is mostly luck.** Judge a model change by [`law_pos_score`](../../src/ml/decode.py), not by realized score over a few dozen draws.
- **More predictors raise the odds of a false "winner".** [`with_observed`](../../src/ml/ceiling.py) corrects for the number compared and makes two comparisons: against a random ticket, and against a player of the law's best ticket. Only beating the second is a discovery; knowing the fixed law is enough to beat the first.

## Flagged / unverified

- The chain, gap, per-position classifier, sampler, genetic, residual and independence modules were not read; only their callers were.
