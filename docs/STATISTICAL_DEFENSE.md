# Statistical defense audit — Phase 4

The Chicago demo uses the default named substitute view. [Evaluating an individual substitute](RESERVE_EVALUATION.md) explains its matched rates, win model validation, and checks of the Chicago result. This document covers the separate reserve-group view and its earlier diagnostic models.

## What the finding supports

The fixed SAS/Fox comparison describes observed team scoring while Fox was absent in games he started. It pools actual units by game-specific starter continuity. The saved paired contrast is `R_family2 − R_family3 = +1.6871996939` net points per four clock minutes, with percentile game-bootstrap interval `[+0.4412166525,+3.0565819653]`. The estimates and 2,500-draw intervals match **Compare reserve groups** and the saved SAS/Fox demonstration.

The interval excludes zero under the implemented resampling assumptions. It does not establish a causal substitution benefit, a probability of winning, an individual reserve's value, or the effect of the next four minutes. It is exploratory and pointwise, conditional on the selected grouping, sample, shared cells and fixed reference weights. Analytical choices and subgroup searches are not covered by a multiplicity correction. Retaining the earlier SAS demonstration reduces outcome-based scenario selection; it does not create preregistration.

## Bootstrap interpretation

Whole games are resampled jointly across families. All numerator and exposure contributions from a sampled game travel together; the paired contrast uses the same draw. This preserves dependence within a game. It assumes games are sufficiently exchangeable for this descriptive analysis and does not model serial/roster dependence across games. The interval quantifies sampling variation under this scheme, not systematic confounding or measurement uncertainty. Do not say “there is a 95% probability that this substitution adds points.”

Reference cells and weights are held fixed rather than reselected on every draw. These intervals are conditional on the observed reference mix. An interval containing zero is inconclusive about direction and does not demonstrate equivalence. A missing interval is a validation/support failure, not evidence of equal performance. Phase 4 removes that misleading dashboard wording.

## Standardization and selection

The primary formula is `R_f = 4 Σ_c w_c(P_fc−A_fc)/M_fc`. Shared cells are half, margin within 10/wider, and home/away. All eligible groups receive identical pooled exposure weights. This balances those coarse dimensions only. It does not fully balance teammate talent, opposing player strength, exact remaining clock within a half, fatigue, foul trouble, availability, or the coaching reasons for a substitution. Quarter filters allow inspection but are not an automatic fine-clock adjustment.

Support gates (100 minutes/15 positive-exposure games; five minutes/three games per cell; at least half of family minutes in shared cells; 80% valid bootstrap draws) are reliability screens. They are not calibrated confidence scores or guarantees of unbiased estimation. The four-starter SAS family has only 88.45 minutes and receives no supported standardized estimate. Usage is never interpreted as superiority.

## Reproducible claim map

| Claim | Local source | Audit |
|---|---|---|
| +1.69 paired difference; +0.44 to +3.06 interval | `data/processed/2025-2026/demo.json`, comparisons[0] with sign reversed | App figure and headline tests |
| Family estimates +1.76 and +0.07; 384.6/685.4 minutes, 66/67 games | Same file, summary.families | Display-to-output checks |
| 1,158.4 absence minutes, 67 games | Same file, summary | Scope/absence assertions |
| Actual five 1; Harper/Johnson reserves | Source atoms for selected five, game-specific starters | Source-derived card-role check |
| Actual five 2; Champagnie/Kornet roles vary | Same source, second five | 24.0/0.8 reserve-role minutes; no position inference |
| 293 games recovered, two quarantined | `validation.json`, `games.parquet` | Complete retained team/game score, clock and player-time checks |
| 28/30 principal-anchor screens support ≥2 families | `grouping_support.json` | Exposure screen only; not 28 performance winners |
| All six original exact-unit intervals cross zero | `recovery_comparisons.json` | Fixed units/date ranges; raw sensitivity, not old adjusted model |
| WP calibration fails | `model_validation.json`, `wp_model.json` | 250 held-out games; ECE 0.06503 > implemented 0.05 gate |
| Possessions not validated | `possession_validation.json` | 195 adjacent same-team candidate endings; within-possession lineup attribution unresolved |

These source files stay local. The source-only GitHub release omits event/lineup Parquet, evidence JSON/CSV, original PDFs, local test logs and historical evidence commits. Rebuilding from approved supplied data is required for full integration tests.

## Limits of the reserve-group view

- **Unmet:** validated possession-based pace normalization. Rates are clock-based and pace sensitive.
- **Unmet:** calibrated win-probability leverage. Close-score contexts are descriptive proxies and are not labeled leverage.
- **Partial:** period/clock context. Half and quarter views are available; exact time remaining within a half is not balanced in the primary rate.
- **Partial:** opposing personnel. Observed fives are visible and a separate predictive audit evaluated exposure indicators; the displayed primary estimate does not control individual opponent strength or defensive assignments.
- **Confirmed:** all supplied seasons and Cup games may be used, including for training/validation; outside basketball data is prohibited. Only the selected 2025–26 Regular Season-labeled cohort enters the current app. Permitted scope is broader than the analyzed sample. See `DATA_SCOPE.md` for the dashboard-display interpretation and raw-data boundary.

No additional experimental model is promoted before the deadline. Defensible immediate improvements are clearer labels, aligned intervals, tested abstention, source checks, release isolation and presentation clarity. Additional causal, tactical, pace or leverage claims require validation that this release does not have.
