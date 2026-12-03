# Hold the Line dashboard review

December 2, 2026 · Team handoff · Branch `fix/header-help`

The default **Evaluate a substitute** view describes historical team lineup performance with versus without a named reserve while the selected starter sits. Supported comparisons are sparse, particularly under stricter filters. The dashboard now exposes that availability, preserves inconclusive numerical results, and provides recovery from unsupported filters. Evidence thresholds and directional-call rules are unchanged.

## Follow-up before merge

More filters now starts collapsed in both views. The substitute view leads with **Keep both options open** for uncertain results. The estimate and interval are available under **Comparison details**. All 46 tests passed with the required local artifacts.

## Changes in the original branch review

| Area | Implemented behavior |
| --- | --- |
| Basketball theme | Burnt orange accents, charcoal text, warm court backgrounds, and matching chart colors across both views. Black and gray reserve availability colors remain distinct from the orange theme. |
| Header help | Both views provide Help & methodology in the header with view-specific definitions, units, evidence requirements, uncertainty, and limits. The substitute view retains Comparison summary and Comparison details tabs. The group view’s long bottom methodology expander is consolidated into header help. |
| Opponent selection | Both views disable single-opponent selection. At most five observed games per opponent cannot meet the ten-game named-reserve or 15-game reserve-group requirements; each control explains why in its help tooltip. |
| Reserve availability | Reserve names use black for an available estimate and gray for insufficient data in All minutes, All periods, standard opponent matching. A separate legend explains the colors; gray options remain selectable. The baseline is stated directly beneath the legend. Names and colors remain stable as filters change, preserving the selected reserve. Availability uses support checks without calculating bootstrap intervals or ranking outcomes. |
| Reserve group controls | Compare reserve groups uses the same header and main-page filter area as Evaluate a substitute: team and starter first, game-situation shortcuts, then an inline More filters row. Period and score-gap filters retain their group-specific behavior and evidence rules. Opponent selection stays at All opponents. The two analysis views are selected using fixed bookmark-style tabs above the top divider, visible while scrolling; no filters or view switch are hidden in the sidebar. |
| Filter guidance | More filters appears inline directly below the main controls, with period, opponent, and exact-opposing-five controls in a row. A short note explains that stricter selections can leave too little comparable data; detailed requirements are in help and Comparison details. Failure messages show the first unmet requirement for the selected filters; there is no separate availability panel. |
| Plain language and shorter notes | All minutes and Close game are used consistently. The group chart uses Similar situations and All selected minutes, with plain-language explanations. Duplicate scope, threshold, lineup, and footer notes are removed. Player chips also make reserve-group lineup examples easier to scan, and the live-demo script uses the current labels. Units and evidence requirements remain distinct between methods and are explained in each view’s help. |
| Recovery | Insufficient comparable data to estimate is distinct from Direction uncertain. Failure messages explain the failed requirement; Comparison details includes observed support and required thresholds when matching statistics exist. Broaden comparison clears period, situation, and exact-opponent restrictions while keeping team, starter, and reserve. It does not guarantee support. |
| Inconclusive estimates | Direction uncertain keeps the signed estimate and 95% interval visible beside the headline. Supported directional results also show their interval there. Unsupported comparisons do not show an estimate. |
| Lineup examples | Lineup examples appear in an expandable panel in the Comparison summary tab, open by default. The lineup section explicitly labels the featured fives as examples and says the headline pools all matched lineups. Additional teammate and opposing lineups show full player names as wrapping chips, highlight the selected reserve, and place matched time on a separate line. |
| Interpretation | Help and result copy explain that historical team lineup comparisons do not isolate causal player contribution, establish the best replacement, or guarantee future performance. |
| Documentation | METHODOLOGY.md now scopes the earlier diagnostic possession and win-probability failures to the reserve-group view and links the named-reserve method. RESERVE_EVALUATION.md describes the current named-reserve analysis. |

## Evidence coverage audit

The prior exhaustive menu sweep covered 30 teams, 276 selectable starters, and 4,357 starter–reserve pairings in each of three situations, totaling 13,071 comparisons. Period was All periods, opponent was All opponents, and exact opposing five was off. The saved audit results contain zero execution errors; their counts were checked during this review.

| Situation | Supported estimate | Clear directional call |
| --- | ---: | ---: |
| All minutes | 1,136 / 4,357 (26.1%) | 175 / 4,357 (4.0%) |
| Close game | 212 / 4,357 (4.9%) | 23 / 4,357 (0.5%) |
| High stakes | 6 / 4,357 (0.14%) | 1 / 4,357 (0.02%) |

A supported estimate clears evidence requirements and can still have an interval including zero. A clear directional call has a 95% interval entirely above or below zero. These are equally weighted menu coverage proportions, not probabilities of future performance. The large number of exploratory selections also limits interpretation of individual directional calls.

A separate benchmark tested 1,080 filter combinations using each team's default pairing. It was not an exhaustive sweep of advanced filters across every pairing.

| All minutes setting | Default pairings producing estimates |
| --- | ---: |
| All periods, standard matching | 28 / 30 |
| Quarter 1 | 1 / 30 |
| Quarter 2 | 1 / 30 |
| Quarter 3 | 0 / 30 |
| Quarter 4 | 4 / 30 |
| Overtime | 0 / 30 |
| Exact opposing five, all periods | 0 / 30 |

The maximum accepted regular-season game count for any team–opponent combination is five, independently rechecked against the local ledger. A single-opponent comparison therefore cannot meet the ten-game rule under this cohort.

Audit intermediates are local at `/tmp/htl-filter-audit/audit.py` and `results.json`. The script uses the original checkout and private data; these temporary files are not a durable repository artifact. Repeating the exhaustive sweep requires those private inputs. This review checked the saved counts rather than rerunning all 13,071 comparisons.

## Methods and interpretation

| View | Outcome and uncertainty | Primary documentation |
| --- | --- | --- |
| Evaluate a substitute | With-reserve minus without-reserve net points per 100 estimated possessions; 2,000 whole-game Bayesian bootstrap draws; shared clock, score, rotation and opposition contexts | [Reserve evaluation](RESERVE_EVALUATION.md) |
| Compare reserve groups | Common-context net points per four clock minutes; 2,500 whole-game resamples; broader continuity families | [Methodology](METHODOLOGY.md) |

The named-reserve support requirements remain at least 40 matched minutes, ten matched games, and 20% of eligible minutes on **each** side. A shared situation still requires three minutes and three positive-exposure games per side. No threshold was lowered to increase availability. Availability indicators use these same checks and reveal no performance direction.

Teammates, coaching choices, game mix, roster changes, possession estimation, and exploratory selection constrain the interpretation. The headline includes all matched lineups, not a head-to-head estimate for the displayed example fives. An interval spanning zero does not prove equivalence.

## Validation

- Eight targeted dashboard and reserve-engine tests passed after the clarity review, excluding the existing dashboard check requiring missing `demo.json`. Checks cover help opening and closing, retained selections and results, numeric inconclusive results, availability labels, unsupported states, recovery, disabled opponent selection, support-only agreement with the full comparison, and group-help filter preservation and unit explanations.
- Latest full suite after the clarity review: **41 passed, five failed**. An isolated export of the unchanged branch produced **38 passed and the same five failures**. Three failures require missing `demo.json`; one requires missing `wp_snapshots.parquet`; the runtime bundle test expects `model_validation.json`, which is absent. These are existing local artifact problems, not newly passing checks.
- `git diff --check` passed.
- Desktop and mobile layout remain visually unverified because the browser access host was unavailable. Responsive header CSS has automated behavior coverage only through the application tests, not a visual layout assertion.

## Remaining work

1. Visually inspect desktop and narrow mobile widths: title, Help & methodology, Reset demo, reserve labels, result and interval, and dialog scrolling and dismissal. Use the previously configured preview port 8505 after starting the updated checkout.
2. Consider availability indicators at the team and starter level. This change colors reserve choices after selecting a starter; it does not scan all starters in advance.
3. Measure first-load and filter-change latency across larger rosters. Support checks are cached and skip bootstrap draws, but cold loads inspect multiple reserves. A precomputed support index may be appropriate if latency becomes noticeable.
4. Restore the missing private test artifacts using the existing build and analysis workflows, then rerun the full suite. Keep all generated datasets out of version control.
5. If the cohort or evidence policy changes, recheck the single-opponent restriction and audit coverage. Do not relax thresholds merely to create more estimates or hide inconclusive results.

## Files and handoff

Review `.streamlit/config.toml`, `dashboard/app.py`, `dashboard/scouting.css`, `src/holdtheline/help_view.py`, `src/holdtheline/reserve_view.py`, `src/holdtheline/reserves.py`, `tests/test_dashboard.py`, `tests/test_reserves.py`, `docs/METHODOLOGY.md`, `docs/RESERVE_EVALUATION.md`, `docs/LIVE_DEMO.md`, and this file.

This change set is maintained on `fix/header-help` for team review. It contains source, tests, and documentation only. Local datasets, the locally excluded `data` symlink, temporary audit intermediates, and test logs are excluded. Rebuild private inputs using [Team setup](TEAM_SETUP.md) before running the complete integration suite. Deploy the reviewed revision to update the hosted dashboard.
