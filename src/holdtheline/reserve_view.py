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


def show_comparison_details(result, player, exact_opponent, higher_only):
    with st.expander("Comparison details"):
        st.caption(
            "Opponent matching uses the same five opposing players." if exact_opponent else
            "Opponent matching groups lineups by how many reserves are on the floor (0–2 or 3+)."
        )
        if "difference" in result:
            left, right = st.columns(2)
            left.metric(f"With {player}", f"{result['on_rate']:+.1f}")
            right.metric(f"Without {player}", f"{result['off_rate']:+.1f}")
            st.caption(
                f"With minus without was {result['difference']:+.1f}. "
                f"The 95% interval was {result['lo']:+.1f} to {result['hi']:+.1f}. "
                "These rates and differences are net points per 100 estimated possessions."
            )
        if "games" in result:
            st.markdown("\n".join([
                f"| Playing time while the starter sat | With {player} | Without {player} |",
                "| --- | ---: | ---: |",
                f"| Eligible minutes | {result['eligible_on_minutes']:.1f} | {result['eligible_off_minutes']:.1f} |",
                f"| Matched minutes | {result['on_minutes']:.1f} | {result['off_minutes']:.1f} |",
                f"| Share of eligible minutes matched | {result['on_coverage']:.0%} | {result['off_coverage']:.0%} |",
                f"| Games with matched playing time | {result['on_games']} | {result['off_games']} |",
                f"| Estimated possessions in matched minutes | {result['on_possessions']:,.0f} | {result['off_possessions']:,.0f} |",
            ]))
            st.caption(
                "Eligible minutes come from games that used both options under these filters. "
                "Only situations with enough playing time on both sides count as matched minutes."
            )
        if higher_only and "high_on_minutes" in result:
            st.caption(
                f"Before matching, {result['high_on_minutes']:.0f} minutes with {player} and "
                f"{result['high_off_minutes']:.0f} without met the High stakes cutoff."
            )


def show_reserve(atoms, processed, selection, player_slot, controls, *, key_suffix=""):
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
        key=f"reserve_{team}_{starter}{key_suffix}",
    )
    wp = validation.get("win_probability", {})
    situations = ["All minutes", "Close game"]
    situation_help = (
        "**All minutes** covers any score or period, including overtime.\n\n"
        "**Close game** keeps moments within five points, including overtime."
    )
    if wp.get("usable"):
        situations.append("High stakes")
        situation_help += (
            "\n\n**High stakes** keeps regulation moments when a few points would swing "
            "the estimated chance of winning. Any quarter can qualify."
        )
    situation = controls.segmented_control(
        "Game situation", situations, default="All minutes", required=True, key=f"reserve_situation{key_suffix}",
        help=situation_help, width="stretch",
    )
    decision = st.container()
    lineups = st.container(key="scouting_lineups")
    with st.expander("More filters"):
        period = st.selectbox("Period", ["All periods", "Quarter 1", "Quarter 2", "Quarter 3", "Quarter 4", "Overtime"], key=f"reserve_period{key_suffix}")
        opponent = st.selectbox("Opponent team", ["All opponents", *sorted(atoms.opponent_team.unique())], key=f"reserve_opponent{key_suffix}")
        exact = st.checkbox(
            "Match exact opposing five", key=f"reserve_exact_opponents{key_suffix}",
            help="Require the same five opposing players. The default matches by opposing reserve mix (0–2 or 3+).",
        )
    margin = "Within 5" if situation == "Close game" else "All margins"
    threshold = wp["higher_leverage_threshold"] if wp.get("usable") else None
    higher_only = situation == "High stakes"
    result = reserve_result(
        selection, version_key, player, period, margin, opponent, threshold, exact, higher_only, reserve_atoms,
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
        if higher_only and period == "Overtime":
            st.warning("High stakes covers regulation. Choose a quarter or All periods in More filters.")
        elif "reason" in result:
            message = f"**Too little evidence to make a call.**\n\n{result['reason']}"
            if active:
                message += " Try clearing a filter in **More filters**."
            elif situation != "All minutes":
                message += " Try **All minutes** for a wider comparison."
            st.warning(message)
        else:
            favors_with = result["lo"] > 0 and result["difference"] > 0
            favors_without = result["hi"] < 0 and result["difference"] < 0
            if favors_with or favors_without:
                action = f"Review lineups {'with' if favors_with else 'without'} {player} first"
                takeaway = "Based on how the team scored and defended in comparable past minutes."
                direction = "higher" if favors_with else "lower"
                score_text = f"{abs(result['difference']):.1f} {direction}"
                score_unit = "<br>Points per 100 estimated possessions"
            else:
                action = "Keep both options open"
                takeaway = "The historical comparison leaves the better option unclear."
                score_text = "Unclear"
                score_unit = ""
            with st.container(key="scouting_result"):
                call, score = st.columns([1.8, 1], gap="medium")
                call.html('<p class="scout-kicker">Coaching call</p>')
                call.title(action, anchor=False)
                call.markdown(takeaway)
                score.html(
                    '<div class="scout-score">'
                    '<p class="scout-kicker">Team scoring margin</p>'
                    f'<p class="scout-number">{score_text}</p>'
                    f'<p class="scout-unit">With {html.escape(player)} vs. without{score_unit}</p>'
                    '</div>'
                )
                score.caption(f"{result['games']} matched games")

    if "on_fives" in result:
        with lineups.expander("See the lineups"):
            st.caption("Most played five on each side. The result includes all matched lineups.")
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
    show_comparison_details(result, player, exact, higher_only and period != "Overtime")
    if not wp.get("usable"):
        st.caption("The win-probability model did not clear the evaluation thresholds for this season.")
    with st.expander("How the comparison works"):
        st.write(
            "Starters and reserves are assigned for each game. In the games we use, the selected starter "
            "opened the game and the reserve played some minutes while that starter sat. The without group "
            "pools lineups where both players were off the court."
        )
        st.write(
            "Both options must have playing time in the same games. We compare a common mix of clock, score "
            "and rotation situations across those games. Each option needs at least 40 matched minutes, "
            "20% of its eligible minutes and 10 games with matched time. Teammates and coaching choices can vary."
        )
        st.write(
            "Team scoring margin is points scored minus points allowed. We estimate possessions using average "
            "period pace. The 95% interval reweights whole games 2,000 times with the same matched situations and "
            "the same situation weights."
        )
        if wp.get("usable"):
            st.write(
                f"High stakes keeps regulation moments where the estimated win chance moves by at least "
                f"{100 * threshold:.1f} percentage points between two points below and two above the current margin. "
                "High stakes changes which moments count. The comparison still uses scoring margin. "
                f"The win model used {wp['training_season']} games and was checked on "
                f"{wp['evaluation_games']:,} games from the displayed season."
            )
