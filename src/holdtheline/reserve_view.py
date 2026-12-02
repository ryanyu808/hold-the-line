"""Streamlit view for evaluating a named substitute."""

import json

import duckdb
import streamlit as st

from holdtheline.reserves import add_context, compare_reserve, reserve_catalog


@st.cache_resource(show_spinner=False, max_entries=20)
def reserve_inputs(selection, context_path, context_version, _atoms):
    return reserve_catalog(_atoms), add_context(_atoms, context_path)


@st.cache_data(show_spinner=False, max_entries=100)
def reserve_result(selection, context_version, player, period, margin, opponent,
                   threshold, exact_opponent, higher_only, _atoms):
    return compare_reserve(
        _atoms, player, period, margin, opponent, threshold, exact_opponent, higher_only=higher_only
    )


def show_reserve(atoms, processed, selection, player_slot):
    context = processed / "reserve_context.parquet"
    try:
        version = context.stat()
        metadata = processed / "reserve_validation.json"
        metadata_version = metadata.stat()
        version_key = (version.st_mtime_ns, version.st_size, metadata_version.st_mtime_ns)
        validation = json.loads(metadata.read_text(encoding="utf-8"))
        choices, reserve_atoms = reserve_inputs(selection, context, version_key, atoms)
    except (OSError, ValueError, KeyError, duckdb.Error):
        st.error("Reserve comparison data is unavailable. Rebuild the private reserve context for this season.")
        return
    if not choices:
        st.warning("No substitutes played in the available starter-off sample.")
        return

    default_reserve = "Patrick Williams" if selection[2:] == ("CHI", "Isaac Okoro") else choices[0]
    player = player_slot.selectbox("Reserve", choices, index=choices.index(default_reserve) if default_reserve in choices else 0)
    wp = validation.get("win_probability", {})
    situations = ["All minutes", "Close game"]
    if wp.get("usable"):
        situations.append("High stakes")
    situation = st.segmented_control(
        "Game situation", situations, default="All minutes", required=True, key="reserve_situation",
        help="Close game means within five points. High stakes means a few points would move the modeled chance of winning substantially.",
        width="stretch",
    )
    decision = st.container()
    lineups = st.container()
    with st.expander("More filters"):
        period = st.selectbox("Period", ["All periods", "Quarter 1", "Quarter 2", "Quarter 3", "Quarter 4", "Overtime"], key="reserve_period")
        opponent = st.selectbox("Opponent team", ["All opponents", *sorted(atoms.opponent_team.unique())], key="reserve_opponent")
        exact = st.checkbox(
            "Match exact opposing five",
            help="The default compares shared situations with the same opposing reserve mix (0–2 or 3+).",
        )
    margin = "Within 5" if situation == "Close game" else "All margins"
    threshold = wp["higher_leverage_threshold"] if wp.get("usable") else None
    result = reserve_result(
        selection, version_key, player, period, margin, opponent, threshold, exact,
        situation == "High stakes", reserve_atoms,
    )
    with decision:
        active = []
        if period != "All periods":
            active.append(period)
        if opponent != "All opponents":
            active.append(f"vs. {opponent}")
        if exact:
            active.append("Exact opposing five")
        if active:
            st.caption(" · ".join(active))
        if "reason" in result:
            st.warning("Too little evidence to make a call.")
        else:
            action = f"Review lineups with {player} first" if result["lo"] > 0 else (
                f"Review lineups without {player} first" if result["hi"] < 0 else "Keep both options open"
            )
            st.title(action)
            st.markdown(f"**{result['difference']:+.1f} net points per 100 estimated possessions** with {player} versus without")
            st.caption(f"{result['games']} matched games · 95% interval {result['lo']:+.1f} to {result['hi']:+.1f}")
        if situation == "High stakes" and "high_on_minutes" in result:
            st.caption(
                f"Higher leverage before matching · {result['high_on_minutes']:.0f} min with "
                f"{player} · {result['high_off_minutes']:.0f} min without"
            )

    if "on_fives" in result:
        with lineups.expander("See the lineups"):
            left, right = st.columns(2)
            for column, side, label in ((left, "on", "With reserve"), (right, "off", "Without reserve")):
                column.markdown(f"**{label}**")
                for caption, name in (("Teammate units", f"{side}_fives"), ("Opposing fives", f"opposing_{side}")):
                    column.caption(caption)
                    for lineup, minutes in result[name].items():
                        column.text(f"{' · '.join(lineup.split('|'))} · {minutes:.1f} min")
    if "games" in result or "reason" in result:
        with st.expander("Comparison details"):
            if "difference" in result:
                left, right = st.columns(2)
                left.metric("With reserve", f"{result['on_rate']:+.1f}")
                right.metric("Without reserve", f"{result['off_rate']:+.1f}")
                st.caption("Net points per 100 estimated possessions")
            if "games" in result:
                st.caption(
                    f"{result['games']} matched games · {result['on_minutes']:.1f} min with "
                    f"({result['on_coverage']:.0%} of eligible time) · {result['off_minutes']:.1f} min without "
                    f"({result['off_coverage']:.0%} of eligible time)"
                )
            if "reason" in result:
                st.caption(result["reason"])
    if not wp.get("usable"):
        st.caption("The win-probability model did not clear the evaluation thresholds for this season.")
    with st.expander("How the comparison works"):
        st.write(
            "Both options come from games where this player appeared as a reserve while the selected starter was off. "
            "The 95% interval comes from reweighting whole games. "
            "We start with games that contain both options. Both rates use the same mix of first or second half, "
            "early or late in the quarter, score band, reserve mix and opposing reserve mix or exact five. "
            "Both options need at least 40 matched minutes, 20% coverage and 10 matched games in total. "
            "Historical lineup differences can reflect teammates, "
            "opponents and why the coach chose the substitution."
        )
        st.write(
            "Estimated possessions use quarter pace from shot attempts, weighted free throws, "
            "turnovers and offensive rebounds. Pace is applied to the time each lineup played in that quarter."
        )
        if wp.get("usable"):
            st.write(
                f"The model trained and calibrated on {wp['training_season']} games. "
                f"It was evaluated on {wp['evaluation_games']:,} games in the displayed season. "
                f"Higher leverage requires a {wp['higher_leverage_threshold']:.1%} model swing "
                "between two points down and two points up from the selected score. "
                "Model-based leverage applies to regulation."
            )
