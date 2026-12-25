# Crawler and daily run

Where draws come from and how a new one reaches the live site. Read this before changing the crawler, the `daily` command, the batch files or the deploy workflow.

## Flow

The scheduled task runs `daily.bat`, which runs [`cmd_daily`](../../run.py): [`crawl`](../../src/crawler.py) both games, run the predict-then-score loop, write the report, build the dashboard. The batch file then commits `data/` and `predictions/`, pulls with rebase and autostash, then pushes. That push triggers [`deploy-pages`](../../.github/workflows/daily.yml), after a rebuild with `--no-crawl`.

[`fetch_pages`](../../src/crawler.py) GETs the game's public results page, then `?page=2` and up for older draws, and hands each page's HTML to [`_parse_html`](../../src/crawler.py). [`crawl`](../../src/crawler.py) keeps existing records, adds unseen draw ids and rewrites the file sorted by date and id.

## Invariants

- **The report is built after the loop.** It shows the tickets the loop logs.
- **Existing records are never overwritten.** A draw is identified by its `id`.
- **Only the PC crawls.** Runner IPs got a 403 from the old site, untested on the new one; see `CLAUDE.md`.
- **The cloud commits nothing.** It would collide with the PC's next push.
- **Line endings are pinned by `.gitattributes`.** Without it a Windows run rewrites whole data files.

## Recipe

None: nothing here repeats. A new game is one entry in [`PRODUCTS`](../../src/config.py).

## Gotchas

- **A broken crawl looks like a quiet day.** A failed request, or a first page with no draws on it, raises; `cmd_daily` prints that the game was skipped and carries on with the stored draws. An empty later page only prints a warning. Check `logs/daily.log`.
- **The workflow redeploys only on `data/**` and `predictions/**`.** A dashboard change pushed alone is not published until the next data push or a manual run.
- **The site's HTML is the fragile part.** `tests/test_crawler.py` parses a sample, not the live page.
- **An uncommitted edit that overlaps an incoming change is left conflicted.** The pull still exits 0 and the edit stays in `git stash list`. Until it is resolved, later daily commits fail while the log can still say pushed.
- **`cmd` merges stderr in `daily.bat`, not PowerShell.** Windows PowerShell 5.1 wraps a native program's stderr in error records when it applies `2>&1` itself.
- **`logs/daily.log` is UTF-8 because `daily.bat` sets it twice.** `chcp 65001` covers `cmd` and how PowerShell reads Python; the `Out-File:Encoding` default covers `Tee-Object`, which has no `-Encoding` in 5.1.

## Flagged / unverified

- The header comment of `.github/workflows/daily.yml` says the cloud crawls and commits data; its steps do not.
