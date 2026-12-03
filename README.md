# HOLD THE LINE

**The Sixth Man Advantage — historical evidence for starter-rest rotations**

Which substitute lineups should a coach review for the minutes a starter is off the court? The dashboard compares actual lineups with and without a named reserve, using estimated possessions, comparable game situations and model-based leverage. The reserve-group view compares different mixes of starters and reserves.

[Open the live dashboard](https://hold-the-line-usc.streamlit.app/). Click **Reset demo** to load Chicago with Isaac Okoro off and Patrick Williams selected. The [presentation PDF](presentation/HOLD_THE_LINE.pdf) walks through the same example.

The selected analytical cohort is **2025–26, Regular Season label only**. Milan confirmed that all supplied seasons and in-season tournament games are permitted, including for training and out-of-sample validation; outside basketball data is prohibited. Cup, play-in and playoff labels remain outside the current estimates by analytical choice. See `docs/DATA_SCOPE.md`.

## Quick start

For the Okoro and Patrick Williams demo, use the [teammate setup guide](docs/TEAM_SETUP.md) and [75-second rehearsal script](docs/LIVE_DEMO.md).

Requires Python 3.12 or later (the tested release uses 3.12.14). The source-only GitHub checkout contains no organizer inputs or derived event files. Run from this repository folder:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-lock.txt
python -m pip install --no-deps -e .
```

On a fresh checkout, build the local analytical data first. Place the supplied files at `data/raw/2025-2026_combined_stats.csv` and `data/raw/2024-2025_combined_stats.csv`. The earlier season is used for win-probability training and calibration. Both files are excluded from Git.

```powershell
python -m holdtheline.build --season 2025-2026
python -m holdtheline.reserve_context
python -m holdtheline.analyze --season 2025-2026
python -m holdtheline.models --season 2025-2026
python -m holdtheline.robustness
python -m pytest -q --junitxml=reports/test-results.xml
python -m streamlit run dashboard/app.py
```

Build uses separate time and scoring ledgers. Analyze creates the support inventory and demonstration. Models evaluates possession boundaries, win probability and regularized context models; these diagnostics do not automatically become production metrics. Robustness evaluates the fixed SAS/Fox demonstration.

For another supplied season, pass its filename stem to `--season` and set `$env:HTL_SEASON='YYYY-YYYY'` before starting the dashboard. Older schemas fail explicitly and need a validated adapter. Re-evaluate model calibration, support and the demonstration after changing seasons; the current presentation and robustness scenario are specific to the selected cohort. The existing models have not been trained on all 24 seasons.

## Named reserve evaluation

Select **Evaluate a substitute** and choose a reserve. Both rates use a common mix of score, clock and opposing personnel contexts. They are measured in net points per 100 estimated possessions. The higher-leverage filter uses a win-probability model evaluated on a separate season. See [Reserve evaluation methodology](docs/RESERVE_EVALUATION.md).

## Dashboard usability update

The December 2 update makes both analysis views easier to navigate and interpret:

- Fixed bookmark-style view tabs and main-page filters replace sidebar navigation.
- A basketball-inspired orange palette, player-name chips, and collapsible lineup examples improve readability.
- Header help explains each view; the substitute view separates Comparison summary and Comparison details.
- Black and gray reserve names indicate baseline evidence availability. Single-opponent filters are disabled because the current cohort cannot meet their game requirements.
- Inconclusive estimates and intervals remain available under Comparison details. Insufficient-data messages explain support failures, and Broaden comparison clears restrictive filters while keeping the selected players.
- Consistent labels and shorter notes reduce jargon and repeated caveats.

The statistical estimates, matching rules, evidence thresholds, and uncertainty methods are unchanged. The only analysis-helper addition checks existing support requirements without calculating performance rates or intervals.

See the [consolidated dashboard review](docs/DASHBOARD_REVIEW.md) for the full change summary, coverage audit, validation results, and remaining work. The hosted dashboard requires deployment of this revision to show these changes.

## Reserve-group example

For SAS during De'Aaron Fox's observed absences in games he started, three-starter/two-reserve units had a common-context net **+1.76 points per four minutes** (95% interval +0.77 to +2.69; 384.6 minutes, 66 games). Heavier reserve groups were near flat: **+0.07** (−0.76 to +0.78; 685.4 minutes, 67 games). The paired difference favored the two-reserve group by **1.69** (+0.44 to +3.06).

These values describe this season's observed personnel and situations. They do not show that retaining one more starter causes an improvement, isolate reserve talent, or establish a future lineup recommendation. The demo was retained from Phase 2 before inspecting the broader results.

## Files

- `src/holdtheline/`: ingestion, ledgers, evidence, candidate possession parser, model audits and robustness.
- `dashboard/app.py`: interactive app with actual observed units and opponent personnel.
- `tests/`: source, basketball, uncertainty, leakage and interface checks.
- `docs/METHODOLOGY.md`: metric, exclusions, model gates and interpretation.
- `docs/DEPLOYMENT.md`: current hosting and local fallback.
- [AI tool disclosure](docs/AI_DISCLOSURE.md). OpenAI Codex assisted with analysis, development, testing, and documentation. Gemini provided review feedback.
- `reports/`: private local discovery, execution evidence and release audit; omitted from the source-only remote.
- `presentation/`: slide deck, PDF and four-minute speaking script.
- `data/raw/`, `data/processed/`: local restricted inputs and derived artifacts, excluded from Git.

## Current delivery boundary

The public dashboard runs on Streamlit Community Cloud. This public repository contains the code, documentation and presentation. The named reserve view uses estimated period pace and a win-probability model that passed held-out calibration checks. The secondary reserve-group view uses clock rates. See [Statistical defense](docs/STATISTICAL_DEFENSE.md) for interpretation.

Raw files and event-level artifacts stay private. The brief's required hosted dashboard is the basis for showing derived findings and observed-lineup evidence; unrestricted raw-data redistribution is not assumed. The private handoff archive contains local derived data for the team and must not be made public.

The hosted Chicago demo serves from three private files: `atoms.parquet`, `reserve_context.parquet` and `reserve_validation.json`. Full local integration tests also require events, games, demonstration and model artifacts produced by the rebuild steps. For a checkout without the supplied data, run `python -m pytest tests/test_possession.py tests/test_ingestion.py` for the parser and schema checks.
