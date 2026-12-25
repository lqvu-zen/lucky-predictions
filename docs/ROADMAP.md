# Roadmap

Planned enhancements, to build one at a time. Everything stays honest: the
lottery is uniform-random, so these deepen the *analysis and the lesson*, not
the odds.

## Status (tick off as shipped)

- [x] 1. Uniformity test — `src/randomness.py`, `run.py uniformity`, dashboard card
- [x] 2. Bankroll / EV simulator — `src/bankroll.py`, prize tiers in config, `run.py bankroll`, dashboard chart
- [x] 3. Accuracy trend over time — running k/6 per predictor in scorecard + dashboard line chart
- [x] 4. Test suite — `tests/` (pytest), `dev` extra, `.github/workflows/tests.yml`
- ~~5. More games (Keno / Power 5/35)~~ — dropped (not needed)
- ~~6. Notifications (Telegram)~~ — dropped (not needed)

Round two:

- [x] 7. Jackpot expectation — `src/jackpot.py`, `run.py jackpot`, dashboard card
- [x] 8. Interactive ticket EV calculator — `src/ticket_ev.py`, `run.py ticket-ev`,
      dashboard card with 6 inputs + quick-pick, `tests/test_ticket_ev.py`
- [ ] 9. Meta-learner (stacking) predictor — learn per-predictor weights (see also #32)
- [ ] 10. Calibration curve for the joint grid
- [ ] 11. "Does more data help?" — score vs training-window size

---

## 1. Uniformity test (is the draw really random?)  ·  small, pure-Python

**Goal:** statistically confirm the draws are uniform — the foundation of the
whole "no edge" story.

**Build:**
- `src/analyze.py` (or `src/ml/tests_stats.py`): chi-square goodness-of-fit of
  each number's frequency vs the uniform expectation; also an odd/even and
  low/high split test, and lag-1 autocorrelation.
- Report the χ² statistic, degrees of freedom, and p-value.
- Dashboard card "Is it random?" showing the p-value and a plain-language
  verdict (p high → cannot reject uniform → consistent with a fair draw).

**Honest note:** expected result is "cannot reject randomness."

---

## 2. Bankroll / expected-value simulator (the honest capstone)  ·  medium

**Goal:** show, in money, that playing along loses — the most convincing proof.

**Build:**
- `src/ml/bankroll.py`: replay history; for each predictor, "buy" its ticket
  every draw (cost 10,000 VND), award prize by match count using each game's
  prize tiers (config), track cumulative profit/loss.
- Prize tiers in `config.py` per product (match-count → payout; jackpot as a
  nominal fixed amount since it varies).
- Dashboard "Bankroll" line chart (Chart.js): cumulative VND per predictor
  over draws — every line trends steadily down. Show total spent vs won and
  the realized return (~ −50% or worse, i.e. the house edge).

**Honest note:** the punchline of the project.

---

## 3. Accuracy trend over time  ·  small–medium

**Goal:** make the leaderboard's noise visible — the "leader" keeps changing.

**Build:**
- From `predictions/scored.jsonl`, compute each predictor's rolling mean
  pos-score over draws.
- Dashboard line chart of the rolling scores; overlay the random baseline.
- One-line significance check: bootstrap CI on the current leader vs baseline
  (almost certainly overlaps → not real).

---

## 4. Test suite  ·  small, insurance

**Goal:** guard the fragile parts (crawler parsing especially).

**Build:**
- `tests/` with pytest: `_parse_html` on a saved HTML fixture, `pos_hits` /
  scoring math, model `predict_next` returns a valid 6-number ascending ticket,
  `next_draw_date` schedule logic.
- Add `pytest` to the `ml` extra or a `dev` extra; a CI job to run it.

---

## ~~5. More games (Keno / Power 5/35)~~ — dropped

## ~~6. Notifications (Telegram)~~ — dropped

Both dropped as not needed. Kept here only as a record; delete if you like.

---

## 7. Jackpot expectation (reality check)  ·  small

Exact expectation (no sim needed): odds = 1 / C(N, k); expected draws to win =
C(N, k); expected years = that / draws-per-year; expected spend = that ×
ticket cost; plus a relatable comparison (e.g. lightning). Dashboard card +
`run.py jackpot`.

## 8. Interactive ticket EV calculator  ·  small  — DONE

`src/ticket_ev.py` holds the exact hypergeometric maths
(`P(j) = C(k,j)·C(N-k,k-j)/C(N,k)`); the dashboard card lets you type a line or
hit quick-pick, validates it (in range, distinct), and reports the EV.

6/55: 1.33% chance of any prize (1 in 75), expected return 2,380 VND on a
10,000 VND line → **−7,620 VND (−76.2%)**. 6/45: −7,157 VND (−71.6%).

The design *is* the lesson: `match_probability` takes no ticket argument, so the
number you type cannot change the answer — the card says so, and
`test_ev_does_not_depend_on_the_numbers_chosen` asserts the signature stays that
way so no future change can quietly introduce number-dependent odds.

## 9. Meta-learner (stacking)  ·  medium

Learn weights per predictor from past pos-scores; add as a 13th predictor.
Expected to overfit noise and fall back out-of-sample — a live overfitting demo.

## 10. Calibration curve (joint grid)  ·  small

Predicted P(number at position) vs observed frequency; should sit on the
diagonal (well-calibrated to a non-predictive distribution).

## 11. "Does more data help?"  ·  small

Model score vs training-window size — a flat line: more history ≠ signal.

---

# Round three: everything aimed at "number K at position I"

The whole family below targets one metric: **P(number k lands at sorted
position i)**, and the k/6 position score built on it.

**The ceiling, stated up front.** For a uniform draw the grid is known exactly
(order statistics of sampling without replacement):

    P(X_(i) = k) = C(k-1, i-1) · C(N-k, m-i) / C(N, m)

`ml/joint.closed_form_grid` already computes it. Any model trained only on past
draws can, at best, *re-estimate this same fixed grid* — so every idea below is
bounded by the same ceiling (item 14 measures it). They are worth building as
sharper measurement and better decision rules, not as a route to an edge.

## A. Analytics (measure the position structure)

- [x] 12. **Residual map** ⭐ — `src/ml/residual.py`, `run.py residual`, dashboard
      card, `tests/test_residual.py`. z = (observed − T·q)/√(T·q(1−q)) per cell.
      6/55 over 1379 draws: mean z +0.021, |z|>2 in 5.0% of cells (expect 4.6%),
      largest |z| = 3.28 — which sounds big until you price in 300 cells: p =
      0.27. Two details that make it a real test rather than a number that looks
      like one: numbers are **binned until each χ² bin expects ≥ 5** (most cells
      have q < 0.01, where χ² is invalid), and the per-position p-values get a
      **multiple-comparison correction** — 1 of 6 positions landed under p<0.05
      in *both* games, but P(≥1 of 6) = 0.265 and Šidák turns p=0.0206 into
      0.117. No deviation.
- [ ] 13. **Per-position distributions** — box/violin of p1…p6 (observed vs
      theoretical mean and quartiles). Shows p1 is small, p6 is large, and each
      is far too wide to pin down.
- [x] 14. **Theoretical ceiling** ⭐ — `src/ml/ceiling.py`, `run.py ceiling`,
      dashboard card, `tests/test_ceiling.py`. The *mean* ceiling turned out to
      need no simulation at all: it is `expected_pos_hits(closed_form_grid,
      optimal_ticket(...))`, and a random ticket's expectation is the collision
      sum `sum_p sum_v grid[v][p]^2`.

      6/55: ceiling **0.0651**, random ticket **0.0423** — knowing the exact law
      is worth **+0.0229** of a k/6 point. Optimal ticket `[1, 11, 22, 33, 44, 55]`.

      What simulation adds is the **noise band**, which is the real payload: over
      130 draws even a perfect model lands anywhere in [0.0487, 0.0821]; over 13
      draws, [0.0128, 0.1282]. Each predictor is compared against a band for
      *its own* sample size — comparing a 13-draw model to a 130-draw band
      wrongly flags ordinary luck as a discovery (it briefly did, and that bug is
      what `test_band_widens_as_sample_shrinks` now guards). With bands done
      correctly, **every predictor sits inside its band**, and the bands are far
      wider than the gaps between predictors — the quantitative reason the
      leaderboard keeps reshuffling.
- [x] 15. **Null distribution of k/6** ⭐ — `ceiling.simulate_null` +
      `null_p_value`, shown in `run.py ceiling` and the dashboard.
      Each predictor gets p = P(a random ticket scores this well over the same
      number of draws).

      **The project's best teaching moment lives here.** `fun-hot` scored
      p = 0.0125 — by the usual α=0.05 that reads as a discovery. But it is the
      best of **13** predictors, and correcting for that gives Šidák p = 0.151:
      nothing. Test enough candidates and one always looks gifted. The dashboard
      says exactly that next to the number.
- [x] 16. **Independence between draws** ⭐ — `src/ml/independence.py`,
      `run.py independence`, dashboard card, `tests/test_independence.py`.

      **This closed the one real hole in the evidence.** Every other test checks a
      *marginal* distribution; all of them would pass on a machine that produced
      perfect-looking frequencies but always followed 7 with 23. Three direct
      tests instead (6/55, 1379 draws):

      - per-position autocorrelation, lags 1–10: 60 tests, 2 beyond 2σ (expect
        2.7), strongest r = −0.0593 (p = 0.028 raw → **Šidák 0.818**)
      - overlap with the draw L back vs Hypergeometric(N,k,k): lag 3 gave
        p = 0.015 raw → **Šidák 0.140**
      - shape of the lag-1 overlap distribution: χ² = 3.28, dof 3, **p = 0.351**
        (observed [676, 516, 165, 20, 1] vs expected [665, 544, 151, 17.5, 0.8])

      Note the overlap between two draws follows the *same* hypergeometric law as
      "how many of your ticket's numbers come up" — comparing a fixed k-subset to
      a fresh random one is the same problem either way.

      `test_detects_a_planted_dependency` guards against a vacuous pass: it feeds
      in draws whose smallest number follows a random walk and requires the module
      to catch it (it does, |r| > 0.3). The first version of that test was itself
      buggy — the planted "dependency" made position 1 constant, so its variance
      was zero and no correlation could exist.
- [ ] 17. **Adjacent-gap distribution** — d_i = x_(i+1) − x_(i) observed vs
      theoretical. A different lens on the same structure.
- [x] 18. **Log-loss / Brier scoring of the grid** ⭐ — `src/ml/proper.py`,
      `run.py proper-score`, dashboard card, `tests/test_proper.py`.
      Result (6/55, 200 draws): floor 3.3623 nats; theory 3.3548, shrunk 3.3801,
      empirical 3.3811, empirical-100 3.5625, uniform 4.0073 (= ln 55 exactly,
      a nice implementation check). Nothing beats the floor; learning from
      history lands a hair *above* the closed-form law (estimation noise), and a
      100-draw window is clearly worse — more data helps you estimate a fixed
      law, not predict a draw. Same story for 6/45 (floor 3.1496, uniform
      3.8067 = ln 45).
- [ ] 19. **Position error profile** — for each position, distribution of
      (predicted − actual), and a confusion-style band chart. Shows models are
      right about the *shape* and helpless about the *value*.

## B. Models / decision rules (produce the ticket)

- [x] 20. **Optimal assignment** ⭐ — `src/ml/optimal.py`, `run.py optimal-ticket`,
      `tests/test_optimal.py`. Not Hungarian in the end: the ascending constraint
      turns the assignment into a chain, so an exact O(N·k) DP
      (`dp[p][v] = grid[v][p] + max_{v'<v} dp[p-1][v']`) solves it — simpler, and
      it respects the ordering that unconstrained Hungarian would ignore.

      **Result: no gain — greedy was already optimal.** On theory, empirical and
      shrunk grids for both games the two tickets are byte-identical
      (6/55 → `[1, 11, 29, 34, 47, 55]`, gain +0.00000). The reason is a property
      of the order-statistic law: its columns are ordered by monotone likelihood
      ratio, so each position's argmax is already increasing and greedy never
      steals a number a later position needed.

      The DP is verified, not vacuous: `test_optimal.py` shows it strictly beats
      greedy on an adversarial grid (where greedy grabs a number position 1
      needed) and matches brute-force enumeration exactly on a random grid.
      Deliberately **not** registered as a predictor — it would duplicate
      `joint-grid` and add a fake name to the leaderboard.
- [x] 21. **Bayesian shrinkage grid** — `proper.strength_losses` /
      `choose_strength` / `cv_grid`; `joint-grid` now uses it + the optimal DP,
      `tests/test_decode.py`. Walk-forward log-loss over 200 draws falls
      monotonically as weight moves to the law (6/55: strength 0 → 3.3873,
      300 → 3.3774, 10000 → 3.3635, inf → 3.3630), so CV picks the law outright
      and `joint-grid` plays `1-11-22-33-44-55` every draw — 98% → 100% of the
      ceiling. `test_cv_strength_trusts_history_when_history_deviates` guards
      against a vacuous "always inf": on draws that break the law, CV hands
      history most of the weight.
- [ ] 22. **Positional Markov chain** — discrete P(x_i | x_(i−1)) transition
      matrices + Viterbi/beam search over ascending paths. Differs from the
      existing `chain-ridge` (regression) by being fully probabilistic.
      **Caveat found while planning #30:** Viterbi returns the single most likely
      *whole* ticket, and under the true law every sorted ticket has probability
      exactly 1/C(N,k). The true chain has no most-likely path, so Viterbi on a
      learned chain just picks noise (~random-ticket score). Worth building only
      as that lesson, with marginal (forward-backward) decoding for the ticket.
- [ ] 23. **Quantile / median regression per position** — predict the median or
      mode rather than the mean; better matched to an exact-match metric than
      ridge's squared-error target.
- ~~24. **Global beam search**~~ — **obsolete, superseded by #20.** Beam search
      was only ever an approximation of "best ascending combination by total grid
      probability"; the DP in `ml/optimal.py` returns that exactly in O(N·k).
      There is nothing left for a heuristic search to find.
- [ ] 25. **Copula / order-statistic resampling** — sample tickets preserving
      the dependence between positions, not just the marginals.
- [x] 26. **Gradient-boosted per-position classifier** — `perpos-hgb`, sklearn's
      `HistGradientBoostingClassifier` (LightGBM-style, no new dependency). Its
      early stopping crashes here (stratified split; some numbers land at a
      position once), so it uses fixed small settings picked by 5-fold CV
      log-loss: 3.4194 vs 3.3895 for plain position frequencies. 97% / 96% of
      the ceiling (6/55 / 6/45).
- [~] 27. **Neural model** — *light version done*: `perpos-mlp`, a one-hidden-layer
      sklearn MLP per position (no torch). CV log-loss 3.4094 — like every
      learner, better the more it ignores its features, never better than plain
      frequencies. Gotcha worth keeping: with early stopping the MLP scored
      3.77, because it halts before the output biases learn the frequencies.
      98% / 98% of the ceiling. Remaining: a real sequence model (LSTM /
      Transformer over the draw sequence), which needs torch.
- [x] 28. **Genetic-algorithm ticket** ⭐ — `src/ml/genetic.py`, `run.py overfit`,
      dashboard card + chart, `tests/test_genetic.py`.

      **The naive version was an anticlimax, and that is the finding.** Trained on
      all 1179 draws, the GA scored 0.0717 in-sample vs 0.0683 out-of-sample —
      barely 1.1× the ceiling, no real overfitting. A ticket is a *six-choice*
      model; a thousand draws leave it no noise to memorise.

      So the module sweeps training-set size instead, and there the collapse is
      unmistakable (6/55, always tested on the same 200 unseen draws):

      | train | in-sample | out-of-sample | gap |
      |---:|---:|---:|---:|
      | 10 | **0.2167** | 0.0392 | +0.1775 |
      | 30 | 0.1500 | 0.0642 | +0.0858 |
      | 100 | 0.1117 | 0.0442 | +0.0675 |
      | 800 | 0.0729 | 0.0567 | +0.0163 |

      With 10 draws the ticket scores **3.3× the theoretical ceiling** — flatly
      impossible for genuine knowledge — and then performs *below a random ticket*
      on new draws. The gap closes monotonically with data. Overfitting is not a
      property of the algorithm; it is the ratio of freedom to evidence.

      Bonus: fitness is `sum_p counts[p][ticket_p]`, i.e. *linear*, so the exact
      in-sample optimum is what #20's DP returns — the GA is rediscovering a table
      lookup. `test_ga_cannot_beat_the_exact_optimum` pins that bound down.
- [ ] 29. **Hidden Markov model** — latent-state model over positions; another
      "sophisticated method, same ceiling" data point.
- [x] 30. **Mode decoding** ⭐ — `src/ml/decode.py`, used by positional / chain /
      gap. The k/6 score rewards the *most likely* value per position; the
      regressors rounded the *mean* (6/55 p1: mean 8 at P = 5.3%, mode 1 at
      10.9%), which left them at ~69% of the ceiling, level with a random
      ticket. Now: prediction + out-of-fold residuals → per-position histogram
      → optimal DP. With CV-chosen regularization (scaled RidgeCV, early-stopped
      GB) they reach 95–98%. A Gaussian-kernel smoothing was tried and was
      worse (92.7% vs 95.2% in simulation — it drags p1's mode from 1 to 2);
      `test_decoding_finds_the_skewed_mode` pins that down. Also made
      `perpos-clf` scaled + strongly regularized (84% → 98%) and `consensus` a
      per-position vote (63% → the other models' shared ticket).
- [x] 31. **Noise-free "Expected" score** — `decode.law_pos_score`: a ticket's
      expected k/6 under the exact law. Added to every backtest, to the
      scorecard (`law_pos_score`, `next_prediction.law_scores`) and the
      dashboard (leaderboard column + "exp %" badge). Realized k/6 over ~30
      draws is mostly luck; this number is what showed the regressors sitting
      at a random ticket's level.
- [ ] 32. **Meta-learner on the Expected score** — #9 weights predictors by
      realized score (noise). Weighting by `law_pos_score` instead converges
      immediately — and just picks the law's ticket, which is the point to make.
- [x] 33. **Dashboard readability and phone layout** — `src/dashboard.py`: no
      sideways scrolling from 320px, 12px text floor and readable captions, a
      section bar, next-draw tickets in their own card, trend lines from the 10th
      scored draw, reduced motion, `tests/test_dashboard.py`.
- [x] 34. **Bet against chance** — `src/ml/evalue.py`, `run.py evalue` and a
      dashboard card: each predictor bets on itself before every draw against a
      random ticket and against the ceiling, so its record can be read after
      every draw. The bar rises with every bet opened.
- [x] 35. **Several lines at once** — `src/portfolio.py`, `run.py portfolio`,
      dashboard card.
- [x] 37. **Retire gap-ridge** — on 6/55 it gave the same ticket as
      positional-ridge in 60 of 60 replayed draws (20 of 60 on 6/45). It gets no
      new ticket in either game; its logged tickets are still scored and its
      record, bets and place in the correction stay.

## C. Data quality

- [ ] 36. **Reject a crawled row with the wrong ball count** — a 6/55 row must
      hold 7 numbers and a 6/45 row 6. Stored ids are never overwritten, so a
      half-filled row would stay wrong for good.

**Suggested order:** 18 → 14 → 20 → 21 (better metric, then a reference line,
then a provably better decision rule, then better estimation), with 15 and 12
as quick analytics wins alongside.

---

_This file is the place for future ideas — add them above._
