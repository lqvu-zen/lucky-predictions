# Dashboard

The single self-contained HTML page: a Python payload per game, injected into a template that renders it in the browser. Read this before adding a card or changing the page. What the numbers mean belongs to the modules that compute them.

## Flow

[`build`](../../src/dashboard.py) loads the scorecard, makes one payload per game with [`_product_payload`](../../src/dashboard.py), and substitutes it into [`HTML_TEMPLATE`](../../src/dashboard.py), which builds the tabs, cards and charts in JavaScript. It writes into `reports/`, and the Pages workflow publishes that file as the site's index.

The several-lines card holds [`summary`](../../src/portfolio.py)'s results for 1 to 28 lines, and the script only looks up the entered count.

## Invariants

- **The page works from disk.** All data is embedded; only Chart.js and fonts come from the network.
- **A card renders only when its data is there.** The script checks each payload key before using it, because every analysis is best effort.
- **The build never needs the `ml` extra to succeed.** Optional imports are wrapped.
- **A logged ticket is shown, never recomputed.** When the scorecard's `next_prediction` is for the next draw, [`_product_payload`](../../src/dashboard.py) takes the for-fun lines and the position map's model pick from its `by_model` tickets; a line with nothing logged for that draw is computed the way the daily run would log it, the model pick coming from [`predict_next`](../../src/ml/joint.py).
- **The consensus votes are counted from the logged tickets.** `position_votes` comes from the `by_model` tickets of `next_prediction`, leaving out the consensus ticket itself, through [`_position_votes`](../../src/dashboard.py). Without it the script leaves the consensus block out.
- **`models` holds the current algorithms only.** The leaderboard, the real profit and loss and, through [`with_observed`](../../src/ml/ceiling.py), the ceiling card read it. `older` is optional: a scorecard stored before it existed lacks the key, and the older table and the sentences about versions then stay out.
- **The betting card reads the scored lines, not `models`.** It takes them through [`summary`](../../src/ml/evalue.py).

## Recipe

To add a card:

1. Compute a JSON-serialisable summary in its own module.
2. Add the key in [`_product_payload`](../../src/dashboard.py), with a best-effort wrapper if it can fail.
3. Build the card's markup in the template script, guarded on the key, and place it in the panel, inside its section: the section bar links to the first card of each section by id, and a link whose card is missing is removed.
4. Give captions the `note` class. Tables are wrapped in a sideways scroller after the panel is appended, so the card's markup needs nothing for that. A table's scrolling region is named after the nearest `h3` before it, so a second table in a card needs its own `h3`.
5. For a chart, add a draw function and call it both on load and in [`activate`](../../src/dashboard.py).

## Gotchas

- **A failing analysis disappears silently.** The wrappers such as [`_ceiling_summary`](../../src/dashboard.py) return nothing on any error, so a missing card means: run that module's own command to see the traceback.
- **The ceiling card's conclusions come from the data.** It prints the `verdict` and `band_note` sentences of [`with_observed`](../../src/ml/ceiling.py); a claim typed into the template goes false when the scores move.
- **The betting card's conclusions come from the data too.** It prints the `verdict` and `lone_note` of [`summary`](../../src/ml/evalue.py).
- **The several-lines card takes its row text and verdict from [`compare`](../../src/portfolio.py).** Every row shows the same expected loss by design.
- **The template is a raw string with `__DATA__`-style placeholders**, not an f-string; JavaScript braces stay single.
- **A hidden tab's chart is not drawn until the tab is opened.**
- **Never put `overflow-x:hidden` on `body` or `.wrap`.** It hides a layout that is too wide instead of fixing it, and can break the sticky section bar.
- **Trend lines start at a predictor's 10th scored draw**, so a running mean over one or two draws does not set the axis. With no series that long, the card is left out.
- **A `ResizeObserver` on each table and its wrapper runs [`markScrollers`](../../src/dashboard.py).** It measures the active panel only, because a hidden panel measures zero and it cannot tell there what overflows. No caller needs to run it.

## Flagged / unverified

- The bankroll, jackpot, randomness and history cards' script was not read in full.
