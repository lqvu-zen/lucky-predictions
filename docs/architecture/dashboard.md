# Dashboard

The single self-contained HTML page: a Python payload per game, injected into a template that renders it in the browser. Read this before adding a card or changing the page. What the numbers mean belongs to the modules that compute them.

## Flow

[`build`](../../src/dashboard.py) loads the scorecard, makes one payload per game with [`_product_payload`](../../src/dashboard.py), and substitutes it into [`HTML_TEMPLATE`](../../src/dashboard.py), which builds the tabs, cards and charts in JavaScript. It writes into `reports/`, and the Pages workflow publishes that file as the site's index.

## Invariants

- **The page works from disk.** All data is embedded; only Chart.js and fonts come from the network.
- **A card renders only when its data is there.** The script checks each payload key before using it, because every analysis is best effort.
- **The build never needs the `ml` extra to succeed.** Optional imports are wrapped.

## Recipe

To add a card:

1. Compute a JSON-serialisable summary in its own module.
2. Add the key in [`_product_payload`](../../src/dashboard.py), with a best-effort wrapper if it can fail.
3. Build the card's markup in the template script, guarded on the key, and place it in the panel.
4. For a chart, add a draw function and call it both on load and in [`activate`](../../src/dashboard.py).

## Gotchas

- **A failing analysis disappears silently.** The wrappers such as [`_ceiling_summary`](../../src/dashboard.py) return nothing on any error, so a missing card means: run that module's own command to see the traceback.
- **The template is a raw string with `__DATA__`-style placeholders**, not an f-string; JavaScript braces stay single.
- **A hidden tab's chart is not drawn until the tab is opened.**

## Flagged / unverified

- The bankroll, jackpot, randomness and history cards' script was not read in full.
