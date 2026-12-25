# How the models work — and how we know they don't

This project keeps five families of **position-based** models (eight predictors). They all sort each draw's six
numbers ascending (p1 < p2 < … < p6) and reason about *where* numbers land. None
of them beats random odds, and most of the project's effort goes into
**demonstrating that rigorously** rather than into the models themselves.

> **TL;DR** You can model the *structure* of a lottery draw (which slots tend to
> hold small vs large numbers) in ever richer detail, but never the *outcome*.
> The structure is real; it is also identical every draw, so it predicts nothing.
> The value here is the pipeline and the honest measurement.

## The shared idea: order statistics

Sort any draw ascending and each position has a stable, real distribution: p1
(the smallest) is almost always low, p6 (the largest) almost always high. These
are **order statistics**. For a uniform draw they are fully determined by
combinatorics:

```
P(position p = value v) = C(v-1, p-1) · C(N-v, k-p) / C(N, k)
```

`ml/joint.closed_form_grid` computes this exactly. Every model below is, in the
end, an attempt to estimate that same fixed grid from data — which is why they
all arrive at the same place.

---

## The five model families

### 1. Positional regression — `ml/positional.py`

Six regressors (`ridge` / `gb`), one per ordered position, predicting that
position's value from rolling means, the previous draw, and the weekday. Ridge
picks its own strength by cross-validation and the booster stops adding trees
when a held-out 20% stops improving. Squared error is minimised by predicting
the mean, and the features carry no signal, so each regressor falls back to that
position's historical average:

```
Position:               p1    p2    p3    p4    p5    p6
Model prediction (raw): 8.6  18.1  26.0  33.8  42.1  49.9
Historical mean:        8.2  16.3  24.5  32.4  40.3  47.9
Theoretical (uniform):  8.0  16.0  24.0  32.0  40.0  48.0   (= (N+1)·i/(k+1))
```

All three rows nearly coincide. The ticket is *not* those means rounded — see
[Mean vs mode](#the-decision-matters-mean-vs-mode) below.

### 2. Joint number×position grid — `ml/joint.py`

Maximum-likelihood estimate of the full N×6 grid: count how often each number
landed at each sorted position, normalise. Pure counting, no ML. It reproduces
the closed-form law to a max absolute difference of ~0.015 — the data is just
re-estimating a formula we already know. Renders as the dashboard heatmap.

For its ticket the counts are blended with the closed-form law, and the blend
is chosen by walk-forward log-loss (`proper.choose_strength`). On both games the
loss falls steadily as weight moves from history to the law, and CV picks the
law outright (6/55: raw counts 3.3873 nats → law 3.3630). So the joint model's
ticket is the law's optimum — `1-11-22-33-44-55` for 6/55 — every draw.

### 3. Conditional / autoregressive — `ml/chain.py`

Predicts p1, then each position conditioned on the previous one, respecting the
ascending order.

### 4. Per-position classifiers — `ml/perpos.py`

A classifier per position predicting *which number* lands there — the
trained-ML version of the joint grid. Three learners: logistic regression
(`perpos-clf`), histogram gradient boosting (`perpos-hgb`) and a small neural
network (`perpos-mlp`). Settings came from 5-fold CV log-loss on 6/55; the
reference is "ignore the features, use each position's frequencies" (3.3895):

| learner | CV log-loss |
|---|---:|
| logistic, old (unscaled, C = 1) | 3.8228 |
| logistic, scaled, C = 1e-4 | 3.4056 |
| MLP, 32 hidden, α = 30 | 3.4094 |
| HistGB, 10 rounds, depth 2 | 3.4194 |

Every learner improved the more it was told to ignore its features, and none
beat plain frequencies. A stronger learner is not a route to an edge; it is a
more expensive way to rediscover the same position law.

### 5. Empirical sampler — `ml/sampler.py`

Samples each position from its real historical distribution instead of taking
the mode. Produces varied but position-realistic tickets.

Plus five **for-fun heuristic lines** (`random / hot / cold / overdue /
balanced`) and a **consensus** ticket: every other predictor votes for number v
*at position p*, and the best ascending ticket is taken from those votes.

---

## The decision matters: mean vs mode

The k/6 score counts exact matches, and for an exact match the best guess is the
*most likely* value, not the average. The position law is skewed at the ends: in
6/55, position 1 averages 8 (P = 5.3%) but its most likely value is 1 (P = 10.9%).
The regression models used to round their predicted means, which put them at
~69% of the ceiling — no better than a random ticket.

`ml/decode.py` fixes the decision without touching what the models learn: a
model's prediction plus its own **out-of-fold residuals** form a distribution per
position, and the optimal ascending ticket is read off that. A Gaussian-kernel
smoothing of the residuals was tried and was *worse* (92.7% vs 95.2% in
simulation) because it drags position 1's mode from 1 to 2, so it is a plain
histogram.

To see whether a change helped, each ticket is graded by its **expected** k/6
under the exact law (`decode.law_pos_score`). Realized scores over 30 draws are
mostly luck; this number has none. Expected score as a share of the ceiling,
120-draw walk-forward:

| predictor | before | after (6/55) | after (6/45) |
|---|---:|---:|---:|
| positional-ridge | 69% | 98% | 98% |
| positional-gb | 69% | 97% | 98% |
| chain-ridge | 69% | 95% | 98% |
| gap-ridge (retired) | 70% | 98% | 98% |
| perpos-clf | 84% | 98% | 99% |
| perpos-hgb (new) | — | 97% | 96% |
| perpos-mlp (new) | — | 98% | 98% |
| joint-grid | 98% | 100% | 100% |
| consensus | 63% | position vote | position vote |

("before" is the average over each predictor's logged 6/55 tickets.)
`gap-ridge`, a ridge model of the distances between consecutive numbers, was retired
on 2026-12-25 because it gave the same 6/55 ticket as `positional-ridge` in 60 of 60
replayed draws; its record still counts. Every model
now sits just under the ceiling and none can pass it: the ceiling is the law's
own best ticket. Mean *hits* did not change and cannot — any ticket averages
`k²/N`.

## Turning a grid into a ticket — and the limit of that

Given a grid, which six numbers should you pick? Maximising the expected count
of correct positions is a *linear* objective, so it has an exact answer. Because
the ticket must be ascending, the assignment forms a chain and a simple DP solves
it in O(N·k) — `ml/optimal.py`:

```
dp[p][v] = grid[v][p] + max over v' < v of dp[p-1][v']
```

The greedy per-position pick turns out to be **already optimal** on the smooth
grids (theory, empirical, shrunk) (its columns are ordered by monotone likelihood
ratio, so argmaxes never collide). Verified, not assumed: the DP strictly beats
greedy on a hand-built adversarial grid and matches brute-force enumeration
exactly on a random one (`tests/test_optimal.py`). The models use the DP
anyway: residual and classifier grids are noisier, and there greedy is not
guaranteed.

---

## How we know none of it works

Five models all landing near baseline is suggestive, not proof. Five independent
tests make it rigorous. Figures are Power 6/55.

### The information floor — `run.py proper-score`

The k/6 hit score is very noisy (six positions, almost always missed). So models
are also graded by **log-loss** on the probability they assigned to the number
that actually landed at each position — a proper scoring rule, which uses the
whole distribution and needs far less data to separate models.

The floor is the **entropy of the true position law**: no model reading only past
draws can beat it.

```
floor (entropy of the true law)  3.3623 nats
theory  3.3548 · shrunk  3.3801 · empirical  3.3811
empirical-100  3.5625 · uniform  4.0073   (= ln 55 exactly)
```

Nothing beats the floor. Learning from history lands slightly *worse* than the
closed-form law — estimation noise added to a formula we already knew. A
100-draw window is clearly worse: more data helps you estimate a fixed law, not
predict a draw.

### The ceiling and its noise band — `run.py ceiling`

How good could a model be if it knew the law *exactly*? That has a closed form
too: the optimal ticket's expected score is **0.0651**, against **0.0423** for a
random ticket. Perfect knowledge is worth **+0.023** of a k/6 point.

Simulation adds the part that matters — the **noise band**. Over 130 draws even a
perfect model lands anywhere in [0.0487, 0.0821]; over 13 draws, [0.0128,
0.1282]. Each predictor is judged against a band for *its own* sample size. As of
2026-12-24, 13 of the 14 with a scored draw sit inside their band, 1 below it and
none above. Only tickets of a predictor's current method count here.

### p-values, and the trap — `run.py ceiling`

Each predictor also gets two p-values, one per question:

- **p random** = P(a skill-free random ticket scores at least this well). A model
  that merely knows the fixed position law is *expected* to beat a random ticket,
  so a small value here is not evidence that anything predicts draws.
- **p law** = P(a player of the law's best ticket scores at least this well).
  This is what knowing the law already buys. Only beating it would be a discovery.

Each comparison has its own Šidák correction over all predictors. Power 6/55 as of
2026-12-24, **14** predictors:

| comparison | best raw p | Šidák p |
|---|---:|---:|
| against a random ticket | 0.11 | 0.81 |
| against what the law allows | 0.52 | > 0.999 |

Nothing to explain there. Power 6/45 on the same date shows the trap:

| comparison | best raw p | Šidák p |
|---|---:|---:|
| against a random ticket | 0.003 | 0.041 |
| against what the law allows | 0.029 | 0.34 |

Beating a random ticket is what knowing the fixed law already buys. The 0.029 is
the one that reads as a discovery by the usual α = 0.05, until you count that it is
the best of 14 tries. Test enough candidates and one always looks gifted. These
figures move with every draw; `run.py ceiling` prints the current ones.

### Does the grid match theory? — `run.py residual`

Each cell compared with its exact theoretical rate as z = (observed −
expected)/sd, over 1379 draws: mean z +0.021, |z| > 2 in 5.0% of cells (expect
4.6%), largest |z| = 3.28 → p = 0.27 once you account for 300 cells. Numbers are
binned so every χ² bin expects ≥ 5, without which the test would look rigorous
and mean nothing.

### Does one draw predict the next? — `run.py independence`

Every test above checks a *marginal* distribution. All would pass on a machine
that produced perfect frequencies but always followed 7 with 23. Three direct
tests:

- per-position autocorrelation, lags 1–10: 60 tests, 2 beyond 2σ (expect 2.7),
  strongest r = −0.059 → **Šidák p = 0.82**
- overlap with the draw L back vs Hypergeometric(N,k,k): worst lag p = 0.015 raw
  → **Šidák p = 0.14**
- shape of the lag-1 overlap distribution: **χ² p = 0.35**

(The overlap between two draws follows the *same* hypergeometric law as "how many
of your ticket's numbers come up" — comparing a fixed k-subset with a fresh
random one is the same problem either way.)

### And why backtests lie — `run.py overfit`

A ticket optimised against N past draws, then scored on 200 it never saw:

| training draws | score on them | score on unseen | gap |
|---:|---:|---:|---:|
| 10 | **0.2167** | 0.0392 | +0.1775 |
| 30 | 0.1500 | 0.0642 | +0.0858 |
| 100 | 0.1117 | 0.0442 | +0.0675 |
| 800 | 0.0729 | 0.0567 | +0.0163 |

With 10 draws it scores **3.3× the theoretical ceiling** — flatly impossible for
genuine knowledge — then performs *worse than a random ticket* on new draws. The
gap closes monotonically as data grows. Overfitting is not a flaw of one
algorithm; it is the ratio of freedom to evidence.

---

## How predictions are scored

Every predictor logs one ticket **before** each draw (`ml/ledger.py`), and is
scored after (`ml/score.py`) two ways:

- **Hits** — number overlap, 0–6. Random baseline `k²/N` (0.655 for 6/55).
- **Pos-hits** — correct number at the correct sorted position. Reported as a
  k/6 score.
- **Expected** — the k/6 score each logged ticket *should* get under the exact
  law, as a share of the ceiling. Same ranking as pos-hits in the long run,
  without waiting thousands of draws for the luck to wash out.

Backtests add bootstrap 95% CIs. For a fair lottery, *any* fixed ticket has
expected hits of exactly `k²/N`, so modelling position structure in more detail
changes the tickets' *shape*, never their *hit rate*.

## And the money

`run.py ticket-ev`. One 10,000 VND line on 6/55 returns 2,380 VND in
expectation — a loss of **7,620 VND (−76%)**, with a 1.33% chance of any prize.
`match_probability` takes no ticket argument, because the odds depend only on
choosing k from N: all **28,989,675** possible tickets share that identical
expected value.

## Commands

```bash
uv run python run.py ml-predict-pos    power_655   # a model's next ticket
uv run python run.py ml-backtest-pos   power_655   # walk-forward, with CIs
uv run python run.py ml-backtest-clf   power_655 --kind all   # the three classifiers
uv run python run.py proper-score      power_655   # log-loss vs the entropy floor
uv run python run.py ceiling           power_655   # ceiling, bands, p-values
uv run python run.py residual          power_655   # grid vs theory
uv run python run.py independence      power_655   # does one draw predict the next?
uv run python run.py overfit           power_655   # in-sample vs out-of-sample
uv run python run.py optimal-ticket    power_655   # greedy vs provably optimal
uv run python run.py ticket-ev         power_655   # what a line is worth
```
