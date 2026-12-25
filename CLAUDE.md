# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Rule: check the roadmap

`docs/ROADMAP.md` tracks planned-but-not-yet-built enhancements. **Before
wrapping up a task or when asked "what's next", consult `docs/ROADMAP.md`** to
see if anything was forgotten or is ready to build, and keep it up to date:
tick off items as they ship and add new ideas as they come up.

## What this is

An educational project that crawls Vietnamese lottery results for **Power 6/55** and **Power 6/45**, computes descriptive statistics, and builds two position-based models "for fun". The models deliberately do not — and cannot — improve real odds; lottery draws are uniform random. Keep any code and docs honest about this: evaluation is designed to *demonstrate* the absence of an edge (mean hits vs the random baseline, with bootstrap CIs).

## Commands

Uses [uv](https://docs.astral.sh/uv/) for environment/dependency management. `uv run` auto-syncs before running. The positional model needs the ML extras (`uv sync --extra ml`); everything else runs on the core deps.

```bash
uv sync                                              # core deps
uv sync --extra ml                                   # + numpy/scikit-learn (positional model)
uv run python run.py crawl                           # crawl both games, latest page
uv run python run.py analyze power_655               # print statistics
uv run python run.py ml-predict-pos power_655        # positional (ordered) ticket
uv run python run.py ml-predict-joint power_655      # joint number x position ticket
uv run python run.py ml-backtest-pos power_655 --model both
uv run python run.py ml-backtest-joint power_655
uv run python run.py ml-backtest-clf power_655 --kind all   # logreg / hgb / mlp classifiers
uv run python run.py proper-score power_655           # log-loss/Brier of the position grid
uv run python run.py ceiling power_655                # best possible score + noise band + p-values
uv run python run.py residual power_655               # does number K at position I match theory?
uv run python run.py evalue power_655                 # bet on each predictor against chance, safe to re-read
uv run python run.py ticket-ev power_655              # expected value of one line, by prize tier
uv run python run.py portfolio power_655 --lines 7    # several lines: wheel vs random vs spread out
uv run python run.py overfit power_655                # GA ticket: in-sample vs out-of-sample
uv run python run.py independence power_655           # does one draw predict the next?
uv run python run.py optimal-ticket power_655         # greedy vs provably-optimal ticket
uv run python run.py ml-loop                         # score past predictions + predict next
uv run python run.py daily                           # crawl + analyze + loop + report + dashboard
```

Tests live in `tests/` (pytest). Run with `uv sync --extra ml --extra dev` then `uv run pytest`; `.github/workflows/tests.yml` runs them on push. They cover the fragile bits: HTML parsing, the draw schedule, scoring math, model ticket validity, and the stats/bankroll sanity. Also verify behaviour by running the CLI commands above.

Product keys are `power_655` and `power_645` everywhere (CLI args, `PRODUCTS` dict). Crawling requires direct network access to `vietlott.vn`; analysis and prediction work offline against the seeded `data/*.jsonl`.

## Architecture

`run.py` is the only entrypoint. It inserts `src/` onto `sys.path` and imports the core modules by bare name (`config`, `crawler`, `analyze`, `dashboard`). The ML code lives in the `ml` package (`src/ml/`), imported as `from ml import ...`; within `ml`, modules import the top-level ones bare (`from config import ...`) since `src/` is on the path.

Data flows one direction:

- **`src/config.py`** — the single source of truth. The frozen `Product` dataclass holds each game's ajaxpro `url`, magic `key`, `array_rows`, number range, `main_count`, and draw schedule (`draw_days`, `draw_hour`, `next_draw_date()` on Vietnam time). `PRODUCTS` maps name → Product. Adding/changing a game happens only here.
- **`src/crawler.py`** — POSTs to the `ashx` ajaxpro endpoint, which returns JSON wrapping an HTML table fragment (`value.HtmlContent`). `_parse_html` scrapes rows, `crawl()` merges deduping by draw `id`, sorts by `(date, id)`, rewrites the JSONL. The scraping is the fragile part most likely to break if the site changes.
- **`src/analyze.py`** — pure functions over loaded draws: `frequency`, `recent_frequency`, `hot_cold`, `days_since_last`, bundled by `summary()`.
- **`src/ml/positional.py`** — sorts each draw ascending and trains one regressor per ordered position (`ridge` = scaled RidgeCV, `gb` = early-stopped boosting); `predict_next` mode-decodes an ascending ticket via `ml.decode`; `backtest` reports mean hits + bootstrap CI + per-position MAE. Needs numpy/scikit-learn.
- **`src/ml/joint.py`** — pure-Python MLE of the grid `P(number k at position p)`; verifies it against the closed-form order-statistic law; `predict_next` blends it with that law at a CV-chosen strength (`proper.cv_grid`, which picks the law outright on real data) and takes the optimal ticket; `backtest` reports mean hits + CI. No heavy deps.
- **`src/ml/decode.py`** — how models turn output into a ticket: regression means + out-of-fold residuals → a per-position distribution → `optimal.optimal_ticket` (the *mode*, which the k/6 score rewards, not the rounded mean). Also `law_pos_score` (a ticket's expected k/6 under the exact law — the noise-free yardstick shown as "Expected" on the dashboard) and the position-aware `consensus_ticket`.
- **`src/ml/perpos.py`** — per-position classifiers (`logreg`/`hgb`/`mlp` → `perpos-clf`/`perpos-hgb`/`perpos-mlp`), settings chosen by CV log-loss.
- **`src/ml/ledger.py` + `score.py`** — the predict→score loop: predictions are logged to `predictions/ledger.jsonl` before a draw, then `score_pending` matches them to real results (hits), and `rebuild_scorecard` writes `predictions/scorecard.json` for the dashboard.
- **`src/ml/evalue.py`** — `summary` bets a starting unit on each predictor's current record against a random ticket and against the ceiling; the bar (20 times the bets opened) holds however often it is read.
- **`src/portfolio.py`** — exact chance of any prize for several lines (wheel, random, spread out); `compare` also gives the one expected loss all three share.
- **`src/dashboard.py`** — renders a self-contained HTML dashboard (number heatmap, number×position map, model scorecard).

### Data model

Stored draw record (one JSON object per line in `data/*.jsonl`):

```json
{"date": "2026-07-18", "id": "01373", "result": [22, 41, 45, 48, 54, 55, 16], "process_time": "..."}
```

`result` is the 6 main numbers **followed by the bonus number** (last element). **Analysis uses only the first `main_count` (6) numbers** — `analyze.load_draws` attaches `r["main"] = result[:main_count]`. 6/45 stores only 6 numbers (no bonus); `_bonus_str` in `run.py` only shows a bonus when `len(result) > main_count`.

`data/*.jsonl` and `predictions/` are committed. Generated `reports/*` and `logs/` are gitignored (see `.gitignore`).

## Automation: the PC crawls, the cloud only deploys

**vietlott.vn blocks GitHub Actions runner IPs with a `403`.** The request itself
is correct — the unrelated `vietvudanh/vietlott-data` project sends a byte-identical
POST and also crawls from its own machine (a cron'd `bin/github_data.sh` that
pushes data to GitHub), never from Actions. So this is a server-side IP block, not
a bug; don't "fix" the crawler in response to a 403.

The split that follows from that:

- **PC (the only thing that crawls).** `daily.bat` runs crawl → predict/score
  loop → report → dashboard, printing live progress via `Tee-Object` while appending to
  `logs/daily.log`, then `git add data predictions`, `git pull --rebase --autostash`,
  and pushes. `install_schedule.bat` registers the `LuckyDaily` task (default 20:00).
- **Cloud (`.github/workflows/daily.yml`) — deploy only.** No `schedule:` cron. It
  triggers on pushes to `data/**` / `predictions/**`, runs `run.py daily --no-crawl`,
  and publishes to GitHub Pages. It deliberately **does not commit anything back**
  (that would collide with the PC's next push). To retest whether the block ever
  lifts, run it manually with the `try_crawl` input set to true.

`run.py daily --no-crawl` skips the crawl and rebuilds from committed data.
Other helpers: `setup.bat` (`uv sync`), `train_all.bat` / `predict_all.bat`,
`push_to_github.bat`.

## How work is done here (devflow)

This project uses the devflow plugin. Its profile is `.claude/devflow.md` (architecture rules, verify commands, edit bounds, release); its guard config is `.claude/devflow.json`.

- New capability or improvement: `/devflow:add-feature`. Bug or red CI: `/devflow:fix-bug`. Status, issues, plans and decisions: `/devflow:manage-project`. Continue the plan: `/devflow:next-step`.
- What must keep working, on every surface, with the test guarding each: `docs/BEHAVIOUR.md`. Read an area's rows before changing it; a fix updates its entry and test, a new behaviour adds one.
- Project status: `docs/STATUS.md`, kept by the project manager. Plans: `docs/plans/`, one fresh coding session per step; claim the step first. After a session-start `Store:` line, these, the profile and the behaviour map are in that store, at the same paths.
- The version is not changed per change.
- Where another rule in this file meets one of devflow's, **Architecture rules** in `.claude/devflow.md` says which applies.
- **The escape rule.** Every bug found after a release gets one line in `docs/BEHAVIOUR.md` § Escapes, and its fix adds the check that would have caught it.

### When to read an area's doc first

`docs/architecture/` holds one doc per area; its `README.md` has the writing rules. Read an area's doc before a change to its paths or topics when the change spans layers, adds one more instance of a pattern, or reaches a mechanism one or two greps won't find. Read only the sections you need (Flow, Invariants, Recipe, Gotchas). Skip it for a lookup or a one-file fix. A change to a row's paths updates its doc in the same commit, or the commit message carries `Docs-unaffected: <doc>.md - <why>`.

| Paths | Topics | Doc |
|---|---|---|
| `src/ml/` | models, ticket decoding, ledger, scoring, evaluation | `docs/architecture/models-and-scoring.md` |
| `src/dashboard.py` | the HTML page, cards, charts | `docs/architecture/dashboard.md` |
| `src/crawler.py`, `daily.bat`, `.github/workflows/daily.yml` | crawling, the daily run, deploy | `docs/architecture/crawler-and-daily-run.md` |
