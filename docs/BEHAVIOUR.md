# Lucky Predictions behaviour map

`CLAUDE.md` and the architecture docs say how Lucky Predictions is built. This file says **what must keep working, and everywhere it shows up.** Most behaviours appear in several places at once. A change that reaches one place breaks the others unseen.

Each entry is one line the user would recognise, **every surface** it appears on, and the test that guards it, or **untested**.

## How to use it

- **Before you change an area, read its entries.** Check each surface listed, not only the one you are working on.
- **A fix adds or updates its entry and its test.** Put the issue number in the behaviour text, e.g. "(#27)".
- **A feature adds its entries** in the same change, with the surfaces it reaches.
- **Test names are exact.** Format: `<test file>::<Class>::<test>`. A bare class name means every test in that class applies. `<gate>::<case>` is a case of the release gate, which runs on built artifacts, not in CI.
- **A check usually covers one surface.** Where a test covers only some of the surfaces, the Guarded-by cell says which, e.g. "(W only)". The surfaces it does not name are unguarded, and the last section lists them.
- **When the map grows too large to read whole,** make this file the index: keep How to use it, Surfaces, Escapes, Harness escapes and the backlog here, add an `## Areas` table (`| Area | File | Rows |`) naming each `docs/behaviour/<area>.md` and the row IDs it holds, and move each area's table there.

## Surfaces

| Code | Surface |
| --- | --- |
| **W** | the HTML dashboard (GitHub Pages) |
| **CLI** | `run.py` commands |
| **A** | the daily task and the deploy workflow |

## 1. Draw data

| Behaviour | Surfaces | Guarded by |
| --- | --- | --- |
| **DA-01** New draws are read from each game's results page with ISO dates; a first page without draws fails that game's crawl and leaves its stored draws alone. | CLI A | `tests/test_crawler.py::test_parses_rows_and_converts_dates`, `tests/test_crawler.py::test_empty_html_is_safe`, `tests/test_crawler.py::test_a_645_row_has_six_numbers_and_no_bonus`, `tests/test_crawler.py::test_the_first_two_pages_are_the_newest_draws`, `tests/test_crawler.py::test_each_game_is_read_from_its_own_results_page`, `tests/test_crawler.py::test_an_empty_first_page_is_an_error_and_leaves_the_stored_file_alone`, `tests/test_crawler.py::test_an_empty_later_page_keeps_the_draws_already_read` (a sample of the pages, not the live site) |
| **DA-02** A crawl keeps existing draws, adds only unseen ids and keeps them sorted. | CLI A | `tests/test_crawler.py::test_a_crawl_keeps_stored_draws_and_adds_only_unseen_ones_in_order` |
| **DA-03** Only the six main numbers count; the 6/55 bonus is shown apart. | W CLI | `tests/test_scoring.py::test_uses_only_main_numbers` (scoring only) |
| **DA-04** The next draw date follows each game's days and 18:00 Vietnam time. | W CLI A | `tests/test_config.py::test_next_draw_date_schedule` |

## 2. Statistics and honesty checks

| Behaviour | Surfaces | Guarded by |
| --- | --- | --- |
| **ST-01** Frequency, hot and cold, and overdue numbers are shown per game; overdue days count from the Vietnam date. | W CLI | `tests/test_stats.py::test_dashboard_overdue_counts_from_the_vietnam_date`, `tests/test_stats.py::test_analyze_and_daily_report_overdue_count_from_the_vietnam_date` (overdue days only) |
| **ST-02** The uniformity test reports a p-value for the draws. | W CLI | `tests/test_stats.py::test_uniformity_pvalue_valid` |
| **ST-03** Playing every draw is shown to lose money. | W CLI | `tests/test_stats.py::test_bankroll_loses_money` |
| **ST-04** A line's expected value does not depend on the numbers chosen. | W CLI | `tests/test_ticket_ev.py::test_ev_does_not_depend_on_the_numbers_chosen` (not the page's calculator) |
| **ST-05** No predictor is reported as a discovery unless it beats what the position law allows after the multiple-comparison correction; beating a random ticket is stated separately. | W CLI | `tests/test_ceiling.py::test_a_stored_score_keeps_its_tie_with_an_equal_simulated_score`, `tests/test_ceiling.py::test_a_scorecard_stored_before_the_fix_keeps_its_tie`, `tests/test_ceiling.py::test_a_player_of_the_laws_best_ticket_is_not_reported_as_a_discovery`, `tests/test_ceiling.py::test_a_planted_predictor_that_beats_the_law_is_reported`, `tests/test_ceiling.py::test_one_lucky_score_among_many_predictors_is_not_a_discovery`, `tests/test_ceiling.py::test_the_verdict_follows_the_data`, `tests/test_ceiling.py::test_any_significant_always_agrees_with_the_random_ticket_p_it_is_shown_beside`, `tests/test_residual.py::test_binom_tail_and_sidak_maths`, `tests/test_ceiling.py::test_the_dashboard_card_states_both_comparisons_and_claims_nothing_of_its_own` (the card is guarded in its template only) |
| **ST-06** Draws are tested for dependence on earlier draws, and a planted one is caught. | W CLI | `tests/test_independence.py::test_detects_a_planted_dependency` |
| **ST-07** A ticket fitted to past draws is shown to fail on unseen ones. | W CLI | `tests/test_genetic.py::test_overfitting_shrinks_as_training_data_grows` |
| **ST-08** Each predictor's current record is bet against a random ticket and against the ceiling, checked after every draw; the bar rises with every bet opened, only crossing the ceiling line is called a discovery to investigate, and beating a random ticket is stated as not an edge. | W CLI | `tests/test_evalue.py::test_wealth_follows_a_hand_worked_example`, `tests/test_evalue.py::test_a_later_draw_never_changes_earlier_wealth`, `tests/test_evalue.py::test_a_skill_free_predictor_rarely_reaches_20_even_when_checked_after_every_draw`, `tests/test_evalue.py::test_the_laws_best_ticket_is_not_caught_by_the_ceiling_line`, `tests/test_evalue.py::test_a_planted_cheat_is_caught`, `tests/test_evalue.py::test_knowing_only_the_position_law_is_never_called_a_discovery`, `tests/test_evalue.py::test_a_wealth_just_under_the_bar_is_not_rounded_up`, `tests/test_evalue.py::test_every_bet_ever_opened_raises_the_bar`, `tests/test_evalue.py::test_older_and_after_draw_tickets_place_no_bet`, `tests/test_evalue.py::test_no_scored_draw_gives_an_empty_table_and_says_so`, `tests/test_evalue.py::test_the_verdict_follows_the_data_and_the_command_prints_it`, `tests/test_evalue.py::test_the_card_shows_both_lines_and_takes_its_conclusion_from_the_data`, `tests/test_evalue.py::test_lone_predictors_on_the_random_line_are_not_explained_by_the_number_of_bets`, `tests/test_evalue.py::test_lone_predictors_on_the_ceiling_line_are_put_down_to_the_number_of_bets`, `tests/test_evalue.py::test_wealth_follows_the_draw_dates_not_the_order_of_the_lines` (the card is guarded in its template only) |
| **ST-09** For a chosen game and number of lines, a wheel, random lines and spread-out lines are compared by their chance of any prize, with the same expected loss stated beside each. | W CLI | `tests/test_portfolio.py::test_wheel_chance_matches_enumeration`, `tests/test_portfolio.py::test_random_chance_matches_enumeration`, `tests/test_portfolio.py::test_spread_chance_matches_enumeration`, `tests/test_portfolio.py::test_spread_chance_past_the_disjoint_limit_matches_enumeration`, `tests/test_portfolio.py::test_one_line_equals_ticket_ev`, `tests/test_portfolio.py::test_known_figures_at_seven_lines`, `tests/test_portfolio.py::test_every_way_has_the_value_of_its_real_payouts`, `tests/test_portfolio.py::test_every_count_loses_the_same_whichever_way`, `tests/test_portfolio.py::test_the_report_states_the_loss_beside_each_chance`, `tests/test_portfolio.py::test_the_row_text_says_whether_the_lines_fit`, `tests/test_portfolio.py::test_a_count_out_of_range_is_refused`, `tests/test_portfolio.py::test_the_wheel_row_says_whether_the_wheel_is_full`, `tests/test_portfolio.py::test_wheel_lines_are_in_colexicographic_order`, `tests/test_portfolio.py::test_the_page_payload_and_card_carry_the_comparison` (the card is guarded in its template only) |

## 3. Tickets and scoring

| Behaviour | Surfaces | Guarded by |
| --- | --- | --- |
| **TK-01** Every model's ticket is six distinct in-range numbers, ascending. | W CLI A | `tests/test_models.py::test_joint_ticket_valid`, `tests/test_models.py::test_ml_models_valid`, `tests/test_models.py::test_classifier_tickets_valid`, `tests/test_models.py::test_sampler_ticket_valid` |
| **TK-02** A prediction is logged once per model and draw, before the draw, with the number of the algorithm that made it; a retired predictor (gap-ridge) gets no new ticket; its logged tickets are still scored and its record, bets and place in the correction stay. | A CLI | `tests/test_scoring.py::test_each_new_ticket_is_logged_once_with_its_algorithm`, `tests/test_scoring.py::test_a_retired_predictors_tickets_are_still_scored_and_counted`, `tests/test_scoring.py::test_a_predictor_at_the_same_algorithm_repeats_its_logged_ticket` (scikit-learn models' tickets are not replayed) |
| **TK-03** A logged ticket is scored when its draw arrives, by hits and by position; the scored line keeps its algorithm and older lines keep their content. | A CLI W | `tests/test_scoring.py::test_scoring_keeps_the_algorithm_and_leaves_old_lines_alone`, `tests/test_scoring.py::test_position_accuracy_example`, `tests/test_report.py::test_a_daily_run_that_scores_keeps_a_ledger_line_that_is_not_an_object` (data and maths only) |
| **TK-04** The leaderboard ranks predictors by position score and shows the expected score beside it. It, the trend, the net result and the p-values use each predictor's current algorithm; the older record shows apart, and a ticket written after its draw counts in neither. | W CLI | `tests/test_scoring.py::test_older_and_after_draw_tickets_stay_out_of_the_current_record`, `tests/test_scoring.py::test_a_predictor_with_only_older_tickets_has_no_current_record`, `tests/test_scoring.py::test_the_scorecard_holds_the_position_score_and_the_expected_score`, `tests/test_scoring.py::test_p_values_use_only_the_current_algorithm`, `tests/test_dashboard.py::test_the_page_builds_with_and_without_an_older_record` (data only; the order and the older table's rendering are checked in a browser only) |
| **TK-05** The consensus and every predictor's ticket for the next logged draw show right after the latest result, with the draw date; when that draw is also the next draw, the for-fun card shows the same for-fun tickets. | W | **untested** |
| **TK-06** For a draw with a logged ticket, the for-fun lines and the position map's model pick show that ticket; for a draw with none they are computed: the model pick is the ticket `joint-grid` would log for the same draws, and the for-fun lines stay the same until a new result is stored. The same holds in the daily report too, also when that same run logged the draw. | W CLI | `tests/test_dashboard.py::test_fun_lines_show_the_tickets_logged_for_the_next_draw`, `tests/test_dashboard.py::test_fun_lines_ignore_tickets_logged_for_an_earlier_draw`, `tests/test_dashboard.py::test_fun_lines_for_an_unlogged_draw_do_not_change_with_the_day`, `tests/test_dashboard.py::test_model_pick_shows_the_joint_ticket_logged_for_the_next_draw`, `tests/test_dashboard.py::test_model_pick_for_an_unlogged_draw_is_the_ticket_joint_grid_would_log`, `tests/test_report.py::test_the_report_shows_the_tickets_logged_for_the_next_draw`, `tests/test_report.py::test_a_draw_with_nothing_logged_still_gets_its_lines`, `tests/test_report.py::test_the_daily_report_shows_tickets_logged_by_the_same_run` (the W tests cover the payload only) |
| **TK-07** The strip under the consensus ticket shows, for each sorted position, the three most-voted numbers there, always including the ticket's own number, and how many other numbers got votes. | W | `tests/test_dashboard.py::test_consensus_votes_are_counted_per_position`, `tests/test_dashboard.py::test_no_position_votes_without_voters_or_a_consensus_ticket` (data only; the rendering is checked in a browser only) |

## 4. Page and automation

| Behaviour | Surfaces | Guarded by |
| --- | --- | --- |
| **PA-01** The dashboard builds as one file with a tab per game, and works opened from disk. | W | `tests/test_dashboard.py::test_build_writes_one_page_with_both_games` (build only) |
| **PA-02** A failing analysis drops its card without breaking the page. | W | **untested** |
| **PA-03** The daily run finishes and rebuilds the page even when the crawl fails. | CLI A | `tests/test_report.py::test_the_daily_report_is_written_when_the_model_loop_or_the_ledger_fails`, `tests/test_report.py::test_a_ledger_line_that_is_not_an_object_does_not_stop_the_daily_run`, `tests/test_report.py::test_a_daily_run_that_scores_keeps_a_ledger_line_that_is_not_an_object` (a failing model loop, an unreadable ledger or a ledger line that is not an object; a failing crawl is untested) |
| **PA-04** A push of new data publishes the site; the cloud commits nothing. | A | **untested** |
| **PA-05** Crawl, analyze and the dashboard build work without the `ml` extra. | CLI | `tests/test_evalue.py::test_it_runs_without_the_ml_extra` (the betting summary only), `tests/test_report.py::test_the_daily_report_builds_without_the_ml_extra` (the daily report) |
| **PA-06** The daily run's pull succeeds, and keeps the edit, when a tracked file has an uncommitted change. | A | `tests/test_daily_bat.py::test_pull_succeeds_with_an_uncommitted_tracked_edit` (the pull command only) |
| **PA-07** The page never scrolls sideways from 320px up; wide tables scroll inside their card, and each past prediction shows its score without a sideways scroll. | W | `tests/test_dashboard.py::test_a_phone_history_row_puts_the_ticket_under_the_score` (the template's phone layout only; the widths are checked in a browser) |
| **PA-08** Text is at least 12px and secondary text reaches 4.5:1 contrast. | W | `tests/test_dashboard.py::test_no_text_is_smaller_than_12px`, `tests/test_dashboard.py::test_secondary_text_is_readable_on_a_card` |
| **PA-09** Each section is reachable from the section bar, and a dropped card drops its link. | W | **untested** |
| **PA-10** Each scrolling table region has its own name matching what it holds, and is reachable by keyboard, also after a resize or a tab change. | W | `tests/test_dashboard.py::test_scrolling_tables_are_named_again_when_their_size_changes` (the observer only; the names are checked in a browser) |
| **PA-11** Tabs, inputs and buttons use the page's body font. | W | `tests/test_dashboard.py::test_controls_use_the_page_font` |
| **PA-12** The daily run's output and error lines appear as plain text, live on screen and in logs/daily.log, which is UTF-8 throughout. | A | `tests/test_daily_bat.py::test_error_output_reaches_the_screen_and_the_log_as_plain_text`, `::test_every_line_of_the_log_is_utf8` (Windows only, skipped on CI; live output is untested) |

## Escapes

Every bug found after a release gets one line here, in the same change as its fix, and that change adds the check named: "#NN (vX.Y.Z): should have been caught by <check>; added <test / map entry / release-gate case>".

- No issue (live, 2026-12-24): a rounded score and a random-ticket null reported a false discovery on 6/45; should have been caught by an ST-05 test of `with_observed`; added `tests/test_ceiling.py::test_a_stored_score_keeps_its_tie_with_an_equal_simulated_score` and `::test_a_player_of_the_laws_best_ticket_is_not_reported_as_a_discovery`.
- No issue (live, 2026-12-24): the for-fun card recomputed a logged ticket and showed another 'overdue' line for the same draw; should have been caught by a TK test comparing the page's for-fun lines with the logged tickets; added TK-06 and `tests/test_dashboard.py::test_fun_lines_show_the_tickets_logged_for_the_next_draw`.
- No issue (live, 2026-12-24): "Most overdue" counted from the machine's date, one day short on a UTC runner between 00:00 and 07:00 Vietnam time; should have been caught by an ST-01 test with a clock on which the machine's date and the Vietnam date differ; added `tests/test_stats.py::test_dashboard_overdue_counts_from_the_vietnam_date` and `::test_analyze_and_daily_report_overdue_count_from_the_vietnam_date`.
- No issue (live, 2026-12-25): a line in `predictions/ledger.jsonl` that is valid JSON but not an object stopped the daily run before the report and the page; should have been caught by a PA-03 test with such a line, since the ledger case covered only a line that is not JSON; added `tests/test_report.py::test_a_ledger_line_that_is_not_an_object_does_not_stop_the_daily_run` and `::test_a_daily_run_that_scores_keeps_a_ledger_line_that_is_not_an_object`.
- No issue (live, 2026-12-25): vietlott.vn was rebuilt, so both games' crawls returned 404; no offline test can see the site change, and the daily run's own "skipped" message is what caught it; added `tests/test_crawler.py::test_each_game_is_read_from_its_own_results_page`, `::test_the_first_two_pages_are_the_newest_draws` and `::test_a_crawl_keeps_stored_draws_and_adds_only_unseen_ones_in_order`, which pin the new pages, and `::test_an_empty_first_page_is_an_error_and_leaves_the_stored_file_alone`, so a page that changes again without a 404 is reported too.
- No issue (live, 2026-12-25): `daily.bat` let PowerShell merge stderr, so the first error line was wrapped in a NativeCommandError block on screen and in the log; should have been caught by a test running that line with a program that writes to stderr; added PA-12 and `tests/test_daily_bat.py::test_error_output_reaches_the_screen_and_the_log_as_plain_text`.
- No issue (live, 2026-12-25): `daily.bat` let `Tee-Object` append UTF-16 to a log `cmd` writes in single bytes, and read Python's UTF-8 in the console's code page, so text searches missed lines; should have been caught by a PA-12 test reading the whole log as one encoding; added `tests/test_daily_bat.py::test_every_line_of_the_log_is_utf8`.

## Harness escapes

A process rule broken by a session (not a bug in the product) gets one line here: what happened, and the hook case or permission rule that now stops it. A session that breaks a process rule adds, in the same change, the guard rule (`.claude/devflow.json`) or `deny` / `ask` rule that would have stopped it; a new `deny` or `ask` rule needs the maintainer's approval.

---

## Untested: backlog

- **Untested:** TK-05, PA-02, PA-04, PA-09.
- **Guarded in part:** DA-01, DA-03, ST-01, ST-04, ST-05, ST-08, ST-09, TK-02, TK-03, TK-04, TK-06, TK-07, PA-01, PA-03, PA-05, PA-06, PA-07, PA-10, PA-12.
