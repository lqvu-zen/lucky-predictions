# Lucky Predictions: project status

Kept by the project manager (`/devflow:manage-project`). **This file is the master.** Coding sessions **read** it but don't edit it: plan progress goes in each plan's own Status table. Last updated 2026-12-25 09:01 (UTC+7).

## Roles

- **Vu Le-Quang (maintainer):** decides, merges, runs the manual checks, reviews the behaviour map.
- **Coding sessions:** Claude Code running `/devflow:add-feature` and `/devflow:fix-bug` with the `devflow:*` agents (locator, designer, implementer, reviewer).
- **Project manager:** `/devflow:manage-project`. Keeps this file, the decision log and the open items; checks GitHub issues; writes plan steps when the maintainer decides something. Never writes code; commits only its own doc files (none in a local-only project) and never pushes.
- **Planner:** the `devflow:planner` agent, called by the project manager for a whole plan or a big feature.

## Working practices

- **Coding sessions:** one fresh conversation per plan step, on Sonnet; the agents' models come from the board in `.claude/devflow.json` (the plugin's pins where it says `default`); `python <plugin>/tools/model_check.py --board` shows them. The prompts to continue, which name no plan file:
  > /devflow:next-step

  The same in words, for a session where the skill doesn't fire:
  > Read the status file (docs/STATUS.md, or the same path in the store a session-start Store: line names) to find the current plan, then continue with its next open step in Order that is not already in progress. If no open step in the current plan can start (each is claimed by another tab, at a Gate that must be met before the step starts, waiting on a human, or needs a step that isn't done), take the next plan's first open step in Order whose Needs are all done and whose Files line overlaps no step in progress, and say which and why. Claim it first, and update the Status table when it's done. Run it with the skill its Who does what row names (/devflow:add-feature or /devflow:fix-bug); never do a step by hand.
- **The project manager:** run `/devflow:manage-project` at the start of each working day, so this file catches up with the plans' Status tables and the git log.
- **Prompts:** paste-ready prompts for every kind of session are in `docs/PROMPTS.md`.
- **Status and plan edits** (`docs/plans/*.md`, `docs/STATUS.md`) may arrive uncommitted. Coding sessions commit them with their next change, unless they are gitignored or in a local-only store, and never revert them.

## Plans

| Plan | What | File |
|---|---|---|
| 0.3.0 | A bad ledger line does not stop the site. Its one step done 2026-12-25; closed. No tag or release, and the version number is unchanged | `docs/archive/release-0.3.0.md` |
| 0.2.0 | A daily run that publishes. All 10 steps done 2026-12-25; closed. No tag or release, and the version number is unchanged | `docs/archive/release-0.2.0.md` |

## Where we are (2026-12-25)

- The daily task crawls, scores and pushes; GitHub Pages redeploys on each data push. No releases or tags.
- 180 tests pass, 1 skipped; CI green on c890db2.
- No plan is open.
- Draws on record: 6/55 up to 2026-12-24, 6/45 up to 2026-12-23.
- The live site was last deployed 2026-12-24 20:00, before steps 5, 7 and 9 landed. They go live with the next data push.
- `logs/daily.log` shows both 2026-12-24 runs that stashed uncommitted edits, restored them and pushed (step 1).
- Landed: `c890db2` a ledger line that is not an object no longer stops the daily run (0.3.0 step 1).
- Landed: `0266c59` the daily push pulls with `--autostash` (step 1).
- Landed: `c78be03`, `c9bc530` no false discovery on the ceiling card (step 2).
- Landed: `49f8cce`, `d4129b9` one track record per algorithm (step 3).
- Landed: `475612b` each predictor bets against chance (step 4).
- Landed: `0d5c149` wheel, random and spread-out lines compared (step 5).
- Landed: `28d635a` the dashboard shows the logged tickets (step 6).
- Landed: `d49f04f` dashboard leftovers on phones, fonts and table names (step 7).
- Landed: `c99aa55` "Most overdue" counts from the Vietnam date (step 8).
- Landed: `ec82606` the same model pick before and after logging (step 9).
- Landed: `4f20686` the daily report shows the logged tickets (step 10).

## Vu Le-Quang to do

After the next daily run (2026-12-25 20:00):

- Look at the live page on a real phone, and rotate it: past predictions, the several-lines and betting cards, the leaderboard, the model pick, the for-fun card and the number × position map (steps 3 to 7 and 9).
- Compare `reports/latest.md` with the page (step 10).

Any time:

- Review `docs/BEHAVIOUR.md`.

## Follow-ups, not planned

- `run.py predict` still recomputes instead of showing the logged tickets (step 10).
- `tests/test_scoring.py` needs the `ml` extra to collect (step 3).
- Weak tests: the same-run report test uses a fake model loop (step 10); the phone-row and resize tests miss name wrapping and the naming function (step 7).
- A ledger line that is not JSON at all (a torn write, a merge-conflict marker) still stops scoring and prediction until someone repairs the file (0.3.0 step 1).
- A ledger object with missing fields, such as `{}`, still makes the daily run skip scoring; it first needs a decision on what makes an entry valid (0.3.0 step 1).
- No test covers the bad-line warning of `run.py ml-loop` (0.3.0 step 1).
- Page wording and style: "no record yet" beside an older record (step 3), the unstyled "model pick" label (step 9), "1 hits" in the history (step 7).

## Open GitHub issues (checked 2026-12-25)

None.

## Parked and dropped

- **Dropped:** more games (Keno / Power 5/35), Telegram notifications.

## Decision log

- 2026-12-25 09:01: **Close 0.3.0 and leave its two follow-ups unplanned.** Its one step landed; a ledger line that is not JSON and an entry with missing fields stay listed above.
- 2026-12-25 08:29: **Start a 0.3.0 plan with only the ledger fix.** One bad line in the ledger could stop the site from updating; the other 0.2.0 follow-ups stay unplanned.
- 2026-12-24 14:28: **Put step 6's three follow-ups in 0.2.0 as steps 8, 9 and 10.** "Most overdue" in Vietnam time (a bug, before the features), one model pick before and after logging, and logged tickets in the daily report.
- 2026-12-24 13:45: **Put the dashboard redesign's follow-ups in 0.2.0: the two-tickets bug as step 6, the leftovers as step 7.** The bug goes before the features; the polish goes last.
- 2026-12-24 12:41: **The 160 `bf` tickets were probably a mistake; leave them out of every score.** Those inspected were created after their draw. Their lines stay in the files (0.2.0 step 3, D1).
- 2026-12-24 12:40: **Improve the evaluation first, then add two new algorithms (0.2.0 steps 2 to 5).** The models already play tickets worth 93 to 100% of the ceiling, and the 6/45 ceiling check reports a false discovery. Not chosen: a round of new daily predictors, or only two new charts.
- 2026-12-24 12:01: **Start a 0.2.0 plan with the `daily.bat` pull fix as step 1.** A refused pull could stop the daily site update.
- 2026-12-24: **Adopted devflow.** Committed in the repository, no AI attribution, devflow-release and prune off for this project.
