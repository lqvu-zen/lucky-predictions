# Lucky Predictions: project status

Kept by the project manager (`/devflow:manage-project`). **This file is the master.** Coding sessions **read** it but don't edit it: plan progress goes in each plan's own Status table. Last updated 2026-12-24 14:28 (UTC+7).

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
| 0.2.0 | A daily run that publishes. Steps 1 (daily push with uncommitted edits), 2 (honest significance) and 6 (two for-fun tickets for one draw) done. Then 8 (Vietnam time for "Most overdue"), 3 to 5 (one record per algorithm, bet against chance, several lines at once), 9 and 10 (one model pick, report shows logged tickets) and 7 (dashboard leftovers), not started. Other ideas are in `docs/ROADMAP.md` | `docs/plans/release-0.2.0.md` |

## Where we are (2026-12-24)

- The daily task crawls, scores and pushes; GitHub Pages redeploys on each push. No releases or tags.
- 92 tests pass (CI green on 67e998f).
- Draws on record: 6/55 up to 2026-12-22.
- Landed: `6269ee9` adopted devflow (pushed 2026-12-24, tests green).
- Landed: `0266c59` the daily push pulls with `--autostash` (step 1).
- Landed: `c78be03` the ceiling report no longer flags a false discovery (step 2, card left).
- Landed: `15b58f6` dashboard readable on phones, section bar, tickets card (outside the plan).
- Landed: `c9bc530` both comparisons on the ceiling card (step 2 done).
- Landed: `28d635a` the dashboard shows the logged tickets instead of recomputing them (step 6).

## Vu Le-Quang to do

- Review `docs/BEHAVIOUR.md`.
- Check `logs/daily.log` after a daily run with an uncommitted edit (step 1).
- Look at the dashboard on a real phone (15b58f6 was checked in headless Edge only).
- Look at the for-fun card and the number × position map after the next deploy (step 6).
- Before 0.2.0 step 3: change D2 (the leaderboard restarts at the current algorithms) in the plan if the default is wrong.

## Open GitHub issues (checked 2026-12-24)

None.

## Parked and dropped

- **Dropped:** more games (Keno / Power 5/35), Telegram notifications.

## Decision log

- 2026-12-24 14:28: **Put step 6's three follow-ups in 0.2.0 as steps 8, 9 and 10.** "Most overdue" in Vietnam time (a bug, before the features), one model pick before and after logging, and logged tickets in the daily report.
- 2026-12-24 13:45: **Put the dashboard redesign's follow-ups in 0.2.0: the two-tickets bug as step 6, the leftovers as step 7.** The bug goes before the features; the polish goes last.
- 2026-12-24 12:41: **The 160 `bf` tickets were probably a mistake; leave them out of every score.** Those inspected were created after their draw. Their lines stay in the files (0.2.0 step 3, D1).
- 2026-12-24 12:40: **Improve the evaluation first, then add two new algorithms (0.2.0 steps 2 to 5).** The models already play tickets worth 93 to 100% of the ceiling, and the 6/45 ceiling check reports a false discovery. Not chosen: a round of new daily predictors, or only two new charts.
- 2026-12-24 12:01: **Start a 0.2.0 plan with the `daily.bat` pull fix as step 1.** A refused pull could stop the daily site update.
- 2026-12-24: **Adopted devflow.** Committed in the repository, no AI attribution, devflow-release and prune off for this project.
