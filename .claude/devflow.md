# Lucky Predictions: devflow profile

The devflow skills and agents read this file for everything specific to this project. Keep the headings exactly as they are: briefs paste these sections by name. Write each section as rules and facts, not history.

## Project

- **What it is:** an educational project that crawls Vietnamese Power 6/55 and 6/45 results, computes statistics, builds position-based models and then shows that none of them beats chance. It is used through a CLI and a self-contained HTML dashboard published to GitHub Pages. No releases; the site redeploys on each data push.
- **Repo:** lqvu-zen/lucky-predictions (main branch: `main`)
- **Maintainer:** Vu Le-Quang (lqvu-zen), time zone UTC+7. They decide and run the manual checks.
- **Languages and stack:** Python (>=3.10) managed with uv; requests, BeautifulSoup/lxml; numpy and scikit-learn (`ml` extra); pytest (`dev` extra); HTML, CSS and JavaScript with Chart.js inside `src/dashboard.py`; Windows batch files for automation.

## Where things live

| Concern | File |
|---|---|
| CLI entry point | `run.py` |
| Games, paths, draw schedule | `src/config.py` |
| Crawler | `src/crawler.py` |
| Statistics and fun strategies | `src/analyze.py`, `src/predict.py` |
| Models, ticket decoding, evaluation | `src/ml/` |
| Predict-then-score loop | `src/ml/ledger.py`, `src/ml/score.py` |
| Dashboard | `src/dashboard.py` |
| Draw data and prediction record | `data/*.jsonl`, `predictions/` |
| Daily automation and deploy | `daily.bat`, `.github/workflows/` |
| Tests | `tests/` |
| Version | `pyproject.toml` |
| Ideas backlog | `docs/ROADMAP.md` |
| Area docs (read first: the routing table in `CLAUDE.md`, "When to read an area's doc first") | `docs/architecture/` |

## Architecture rules

The invariants that make this project work. Most "looked fine, broke in practice" bugs come from breaking one of them, so each rule says *why*. This is the canonical list: briefs paste it whole. Where this project's own `CLAUDE.md` says otherwise than devflow, the rule settled at setup is here, quoting the line it settles.

- **Stay honest.** Nothing in code, dashboard text or docs claims or implies an edge; an evaluation compares against the random baseline or the ceiling. Draws are uniform random, and demonstrating that is the product.
- **`src/config.py` is the only place a game is defined.** Product keys are `power_655` and `power_645` everywhere, so a second copy of a range or schedule drifts.
- **Only the first `main_count` numbers of `result` are analysed.** The last element of a 6/55 record is the bonus; including it corrupts every statistic.
- **A prediction is logged before its draw and never edited afterwards.** The scorecard is only honest without hindsight.
- **A ticket is `main_count` distinct numbers in range, ascending.** The k/6 score compares position by position.
- **Draw dates use Vietnam time (`VN_TZ`).** GitHub runners are on UTC and would drift a day.
- **The PC crawls; the cloud only deploys and commits nothing back.** vietlott.vn answers GitHub runners with 403, and a bot commit would collide with the PC's next push. A 403 there is not a crawler bug.
- **Core commands run without the `ml` extra.** Import numpy and scikit-learn only inside `src/ml/` paths that need them, so `crawl`, `analyze` and the dashboard build on the core dependencies.
- **`main` moves under you.** The daily task commits and pushes `data/` and `predictions/` to `main` every evening; pull with rebase before pushing, and never stage those folders in a code commit.
- **The roadmap stays current.** Settles CLAUDE.md: "consult `docs/ROADMAP.md`". `docs/ROADMAP.md` is the ideas backlog (tick off what ships, add new ideas); `docs/STATUS.md` and `docs/plans/` hold what is planned and in progress.
- **Don't touch the version.** It is not changed per change, and never with a `-dev` suffix.
- **No code comments** in new or changed code. Names, structure and tests carry the intent.

## Verify

Run from the repo root. All must pass before a change is reviewed. devflow's `tools/verify.py` runs the commands in the first code block below, one per line.

```bash
uv run --extra ml --extra dev pytest
uv run python run.py analyze power_655
uv run --no-project python tools/check_new_comments.py
```

Only when `src/dashboard.py`, or anything the dashboard shows, changes:

```bash
uv run --extra ml python run.py dashboard
```

## Edit bounds

- **The implementer may edit:** `src/`, `run.py`, the tests the plan names, `docs/BEHAVIOUR.md`, `docs/architecture/`, `docs/how-the-model-works.md`, `README.md`.
- **Only when the plan names them:** `pyproject.toml`, `uv.lock`, `requirements.txt`, `*.bat`, `.github/workflows/`, `CLAUDE.md`.
- **Never staged:** `reports/`, `logs/`, `.venv/`, `_site/`, `__pycache__/`; `data/` and `predictions/` (the daily run's).

## Escalate

The implementer runs on the board's `implementer.escalate` model, Opus at medium effort by default, for: the crawler and its parsing; the ledger, scoring and the stored data formats; `daily.bat`, scheduling and the GitHub workflows. A plan step's `**Model:**` line overrides this for that step.

## See it working

How to see a change working, safely:

- CLI: any `run.py` command except `crawl`, `daily` and `ml-loop` only reads `data/` and `predictions/`.
- Dashboard: `uv run --extra ml python run.py dashboard` writes `reports/dashboard.html` (ignored by git); it opens from disk, and loads Chart.js and fonts from the network.
- Screenshot it headless: `"/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" --headless --screenshot=<scratchpad>/dash.png --window-size=1280,2400 file:///<repo>/reports/dashboard.html`.
- `crawl`, `daily`, `ml-loop` and the `.bat` files are the maintainer's: the guard refuses them. Check their logic with pytest, writing to `tmp_path`.
- Never write to `data/` or `predictions/`.

## Project skills

The skills each devflow phase runs besides its own. A skill never overrides the brief, the agent's own instructions or **Edit bounds**.

- **Locate:** none
- **Design:** none
- **Implement:** none
- **Review:** `devflow-ui:review-ui`: only for a change to what the dashboard looks like.
- **Test:** none
- **Release:** none

## Design system

- **File:** `docs/DESIGN.md`, in Google's DESIGN.md format (tokens in the front matter, then the sections, then Platforms, States, Inputs and Motion).
- **Platforms the project ships to:** web (one static HTML page, plain HTML/CSS/JS with Chart.js).
- **UI surfaces:** W in the behaviour map: `src/dashboard.py`.

## Standing rules

Rules from the decision log that every session keeps (the project manager adds to these):

- Few plans: the current one and the next at most.
- The version number is the maintainer's.
- Every escaped bug adds its check.
