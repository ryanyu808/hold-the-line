"""Streamlit view for evaluating a named substitute."""

import html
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


def featured_fives(result):
    on_lineup, on_minutes = next(iter(result["on_fives"].items()))
    off_lineup, off_minutes = next(iter(result["off_fives"].items()))
    on, off = on_lineup.split("|"), off_lineup.split("|")
    shared = [name for name in on if name in off]
    rows = ["| With reserve | Without reserve |", "| --- | --- |"]
    rows.extend(f"| {html.escape(name)} | {html.escape(name)} |" for name in shared)
    rows.extend(
        f"| **{html.escape(left)}** | **{html.escape(right)}** |"
        for left, right in zip(
            (name for name in on if name not in shared), (name for name in off if name not in shared)
        )
    )
    rows.append(f"| {on_minutes:.1f} matched min | {off_minutes:.1f} matched min |")
    return "\n".join(rows)


def show_reserve(atoms, processed, selection, player_slot, controls):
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
    team, starter = selection[2:]
    player = player_slot.selectbox(
        "Reserve", choices, index=choices.index(default_reserve) if default_reserve in choices else 0,
        key=f"reserve_{team}_{starter}",
    )
    wp = validation.get("win_probability", {})
    situations = ["All minutes", "Close game"]
    if wp.get("usable"):
        situations.append("High stakes")
    situation = controls.segmented_control(
        "Game situation", situations, default="All minutes", required=True, key="reserve_situation",
        help="Close game means within five points. High stakes means a few points would move the modeled chance of winning substantially.",
        width="stretch",
    )
    decision = st.container()
    lineups = st.container(key="scouting_lineups")
    with st.expander("More filters"):
        period = st.selectbox("Period", ["All periods", "Quarter 1", "Quarter 2", "Quarter 3", "Quarter 4", "Overtime"], key="reserve_period")
        opponent = st.selectbox("Opponent team", ["All opponents", *sorted(atoms.opponent_team.unique())], key="reserve_opponent")
        exact = st.checkbox(
            "Match exact opposing five", key="reserve_exact_opponents",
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
            with st.container(key="scouting_result"):
                call, score = st.columns([1.8, 1], gap="medium")
                call.html('<p class="scout-kicker">Coaching call</p>')
                call.title(action, anchor=False)
                if result["lo"] > 0 or result["hi"] < 0:
                    side = "with" if result["lo"] > 0 else "without"
                    call.markdown(f"Lineups {side} {player} performed better in comparable historical minutes.")
                else:
                    call.markdown("The 95% interval includes zero.")
                score.html(
                    '<div class="scout-score">'
                    f'<p class="scout-kicker">With {html.escape(player)} minus without</p>'
                    f'<p class="scout-number">{result["difference"]:+.1f}</p>'
                    '<p class="scout-unit">Net points per 100 estimated possessions</p>'
                    '</div>'
                )
                score.caption(
                    f"{result['games']} matched games · 95% interval "
                    f"{result['lo']:+.1f} to {result['hi']:+.1f}"
                )
        if situation == "High stakes" and "high_on_minutes" in result:
            st.caption(
                f"Higher leverage before matching · {result['high_on_minutes']:.0f} min with "
                f"{player} · {result['high_off_minutes']:.0f} min without"
            )

    if "on_fives" in result:
        with lineups.expander("See the lineups"):
            st.caption("Most-played five on each side · Different players in bold")
            st.markdown(featured_fives(result))
            left, right = st.columns(2)
            for column, side, label in ((left, "on", "With reserve"), (right, "off", "Without reserve")):
                column.markdown(f"**{label}**")
                for caption, fives in (
                    ("Other teammate units", list(result[f"{side}_fives"].items())[1:]),
                    ("Opposing fives", result[f"opposing_{side}"].items()),
                ):
                    if fives:
                        column.caption(caption)
                    for lineup, minutes in fives:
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
