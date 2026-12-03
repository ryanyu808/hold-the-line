# Methodology and decision record

This document describes the reserve-group view and its earlier diagnostic models. See [Evaluating an individual substitute](RESERVE_EVALUATION.md) for the default dashboard view, estimated-possession rates, and separate-season win-probability validation.

Scope update recorded November 30, 2026: Milan confirmed that all supplied seasons and in-season tournament games may be used for analysis, training and out-of-sample validation; outside basketball data is prohibited. The existing 2025–26 Regular Season-labeled cohort is a deliberate analytical choice, not a competition restriction. All numerical results below still refer to that cohort. See `DATA_SCOPE.md`; historical validation artifacts were created before this clarification.

## Coaching question and unit of analysis

When a selected game starter is absent from the observed five, how did recurring reserve deployments preserve the scoring margin? A starter is one of the five players in the first valid period-one, zero-elapsed snapshot, separately for each game and team. Everyone else in that team's observed unit is a game-specific reserve. The anchor must have started that game. Absence can reflect rest or other circumstances; its cause and future availability are unknown.

The central grouping is continuity: four starters/one reserve, three starters/two reserves, and two or fewer starters/three or more reserves. These groups pool changing personnel; they do not estimate isolated player impact. Actual fives, game-specific reserve names and opposing fives remain inspectable. No hypothetical combinations are generated.

Exact five-man units are too sparse for the original best-unit claim. The outcome-blind inventory compares exact-unit support, continuity-family support and reserve-present versus absent support. Reserve-present comparisons overlap and cannot be summed as independent evidence. In the reserve-group view, continuity is the grouping because it is basketball-interpretable and supports repeated game exposure without hundreds of player-effect parameters. The SAS/Fox example was carried forward from Phase 2 rather than selected by the largest favorable outcome.

## Time and scoring ledgers

The source sequence number is the permanent event identity. Game IDs remain strings, including zero-prefixed forms. Repeated play IDs are preserved; they are not deduplicated. Regulation elapsed time is `(period−1)×720+720−remaining`; overtime uses `2880+(period−5)×300+300−remaining`.

A time atom covers positive elapsed seconds between successive rows in the same period using that row's valid ten-player snapshot. A score atom assigns scoreboard increments to the actual valid event snapshot, with zero elapsed exposure. A row can contribute to both disjoint ledgers. Points are never moved to a neighboring unit or allocated invented seconds. Zero-time lineup states alone are not invalid; zero-time points can be aggregated to an adequately exposed deployment family. A five with zero total minutes has no reported standalone rate.

This corrects the pilot's unnecessary rule that any scored zero-duration stint invalidates its entire game. At the broader group level, points and exposure are summed separately, then divided. The resulting rate describes scoring attributed to that group per observed group clock exposure. It is not an expected score of an uninterrupted future four-minute stint.

Scoring contexts use the pre-event margin; elapsed intervals use the post-event margin. All filters apply separately to both ledgers. Changes to filters therefore change both numerator and denominator with these stated event conventions. Period transitions supply no extra playing time. Complete same-clock substitution actions are replayed sequentially: transient partial snapshots are not treated as played units. All 41,272 final clock batches reconcile.

Games are quarantined for backward clocks, unresolved scoring snapshots, decreasing scores, invalid positive-time snapshots, absent opening starters, or scoreboard/event-point inconsistency. This season has only two exclusions:

| Game ID | Issue | Treatment |
|---|---|---|
| 0022500449 | Three-second backward clock | Whole-game performance quarantine |
| 22500508 | One point scored at an invalid snapshot | Whole-game performance quarantine |

The missing point's group cannot be known. Keeping its minutes while dropping its point changes the estimand and can bias a tiny rate, so the full game remains quarantined. All source rows and the uncertainty audit remain local and inspectable. We recover safe games, rather than guessing the problematic events.

| Validation scope | Previous | Revised |
|---|---:|---:|
| All-label retained games | 1,027 | 1,320 |
| Game clock minutes | 49,486 | 63,705 |
| Quarantined games | 295 | 2 |

Recovery adds 293 games and 14,219 minutes. Across 762,154 source rows, 159,051 scoreboard-changing events were identified; one event/one point remains ambiguous. Score and clock totals reconcile for every retained team/game. Player-time equals ten times game-clock minutes: 637,050 player-minutes. These are internal conservation checks, not independent verification against an outside NBA box score.

The full source has 1,164 Regular Season, 67 In-Season Tournament, six play-in and 85 playoff games. Dashboard analysis uses 1,162 accepted Regular Season-labeled games. The validation sample across labels is larger than the estimation sample. Recovery is reported by source label in the execution report; tournament labels are not silently treated as eligible regular-season data.

## Primary metric

For family f and shared context c, let P_fc and A_fc be scored and allowed points and M_fc be clock minutes, all within the selected anchor's observed absences in games he started. Context c is half (first/second/overtime), absolute margin (within 10/wider), and home/away. Only families with at least 100 minutes and 15 positive-exposure games are eligible. A shared cell needs at least five minutes and three positive-exposure games for every eligible family. Let C be the intersection of those cells.

`w_c = Σ_eligible f M_fc / Σ_eligible f Σ_c∈C M_fc`

`R_f = 4 × Σ_c∈C w_c × (P_fc − A_fc) / M_fc`

R_f is **common-context net points per four clock minutes**. The reference population is pooled observed exposure of the supported families in their shared contexts for the current filters. Weights sum to one and remain fixed within the bootstrap. Every eligible family receives the same context mix. A difference is `R_second−R_first`. Positive R means historical outscoring; zero means holding the margin. This is an absolute margin rate, not a comparison with the starter on court.

At least 50% of each family's clock minutes must be represented in shared cells for a supported interpretation. The app displays exposure, independent games, shared-context coverage and effective game count `(Σgame M)^2 / Σgame M²`. Effective games describes concentration, not additional independent observations. Overtime is separate and is omitted from a comparison if it lacks shared support.

Uncertainty resamples whole game IDs with replacement, retaining every time and scoring atom of each sampled game. The same draw is used for every family, preserving within-game dependence and paired contrasts. Percentile 2.5/97.5% bounds use 2,500 draws in both the production app and fixed demonstration. Draws missing any required cell exposure are invalid; no band is shown unless at least 80% are valid. Default app and slide intervals now match exactly. These are exploratory pointwise intervals, conditional on the observed shared cells and fixed reference weights, not multiplicity-adjusted confirmatory significance tests. They assume games are sufficiently exchangeable and do not account for all serial/roster dependence, confounding or model-selection uncertainty. An interval containing zero does not demonstrate equivalence.

No estimate is promoted if support/overlap fails. Raw rates remain available with explicit game-mix and pace caveats. Raw offense and defense are `4P/M` and `4A/M`; they are scoring rates, not possession-normalized offensive/defensive ratings.

## Earlier diagnostic possessions: gate not passed (reserve-group view)

The candidate state machine handles made shots, potential and-ones, defensive rebounds, turnovers, technical/known retained-possession free throws, jump-ball changes and pending period endings. Technical free throws do not end normal possessions. It processes 1,158 technical free throws in accepted games. One game still differs by more than three candidate endings between teams; 195 adjacent same-team endings remain unexplained. Team/dead-ball rebounds, special sequences and within-possession lineup changes require deeper attribution review. No independent official possession totals are supplied.

Consequently candidate counts are diagnostics only. The reserve-group view **does not meet a validated possession-based pace adjustment requirement**. The named-reserve view instead uses estimated game-period possessions, as documented in RESERVE_EVALUATION.md. The primary measure remains pace sensitive and is never called net rating per 100 possessions. The raw scoring advantage can reflect both pace and efficiency.

## Earlier diagnostic win probability: gate not passed (reserve-group view)

Regular-season snapshots use one actual row per elapsed minute. Entire games are separated chronologically into 734 training, 178 calibration and 250 test games; cutoffs are February 11 and March 12, 2026. Each game's total fitting weight is equal. A score/time logistic baseline is calibrated on the middle block. A shallow boosted-tree candidate is calibrated separately. No game appears in multiple blocks.

The baseline test Brier score is 0.13237 and expected calibration error is 0.06503. The implemented suitability screen required ECE ≤0.05 and Brier <0.20; it failed calibration. The tree did not improve the Brier score. No model-derived leverage is used in reserve-group estimates. The named-reserve view uses the separate-season model described in RESERVE_EVALUATION.md. Half and score-margin bands are descriptive context, **not calibrated win-probability leverage**. The reserve-group view does not provide formal leverage. The primary measure also does not balance exact time remaining within a half; quarter filters provide inspection rather than a fine-clock adjustment.

## Context and personnel model audit

Complete chronological games are split 852 training/310 test for game/team/family scoring-rate prediction, weighted by minutes. A team baseline has RMSE 2.9314 points/four minutes; coarse regularized context models score about 2.7166. Adding 1,164 actual teammate/opponent minute-share indicators scores 2.7671 at penalty 100 and 2.7007 at penalty 1,000. These are exploratory test comparisons without a separate final model-selection holdout. The apparent predictive gain does not identify causal reserve effects.

We retain transparent common-context standardization as the primary measure: it is easier to explain, exposes overlap, and avoids presenting high-dimensional player coefficients as talent estimates. Actual opponent fives are shown; opponent talent, minute-by-minute matchups and defensive assignments are not controlled in the primary metric. The model audit demonstrates evaluated personnel adjustment, not an adjustment silently included in the displayed rate.

## Demonstration and robustness

SAS/Fox: 1,158.4 absence minutes across 67 games. The two-reserve family has 384.6 minutes/66 games, R=+1.7569 [0.7717,2.6884]. The heavier family has 685.35 minutes/67 games, R=+0.0697 [−0.7559,0.7775]. The paired two-reserve minus heavier difference is +1.6872 [0.4412,3.0566]. The four-starter family has only 88.45 minutes and is not a supported estimate. The two eligible groups cover 92.4% of all absence clock minutes and 100% of their own minutes in shared cells.

Raw two-reserve scored/allowed rates are 10.4845/8.7891 per four minutes, versus 8.9706/9.0348 for heavier reserves. Most of the raw net difference is on the scoring side; these are not measured changes in shooting efficiency or screening quality.

Leave-one-game estimates all favor the two-reserve group by about 1.50–1.89 points/four minutes. Earlier/later dates, home/away and narrow/wider margins keep the same point direction, but most subgroup intervals cross zero. Subgroup checks relax support to 50 minutes/10 games, and the eligible reference mix can change; they are sensitivity analyses, not independent replications. No exact Kornet/Wembanyama winner follows from the broader result.

Screens and pick-and-rolls are suggested film-review questions only. No external player roles, heights, injury, salary, tracking or scouting data enter this analysis. Exchangeability of games, residual teammate/opponent confounding, source validity, roster changes, exploratory multiplicity and pace all constrain inference and future use.
