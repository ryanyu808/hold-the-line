"""Streamlit view for evaluating a named substitute."""

import html
import json

import duckdb
import streamlit as st

from holdtheline.reserves import add_context, compare_reserve, load_turnovers, reserve_catalog


@st.cache_resource(show_spinner=False, max_entries=20)
def reserve_inputs(selection, context_path, context_version, turnover_path, _atoms):
    turnovers = load_turnovers(turnover_path, *selection[2:]) if turnover_path is not None else None
    return reserve_catalog(_atoms), add_context(_atoms, context_path), turnovers


@st.cache_data(show_spinner=False, max_entries=100)
def reserve_result(selection, context_version, player, period, margin, opponent,
                   threshold, exact_opponent, higher_only, _atoms, _turnovers):
    return compare_reserve(
        _atoms, player, period, margin, opponent, threshold, exact_opponent,
        higher_only=higher_only, turnovers=_turnovers,
    )


@st.cache_data(show_spinner=False, max_entries=300)
def reserve_support(selection, context_version, player, period, margin, threshold,
                    exact, higher_only, _atoms):
    return compare_reserve(
        _atoms, player, period, margin, "All opponents", threshold, exact,
        higher_only=higher_only, support_only=True,
    )


def clear_reserve_filters(key_suffix):
    """Keep personnel while returning to the broadest comparison."""
    st.session_state[f"reserve_period{key_suffix}"] = "All periods"
    st.session_state[f"reserve_situation{key_suffix}"] = "All minutes"
    st.session_state[f"reserve_exact_opponents{key_suffix}"] = False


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


def show_chicago_film_cues():
    """Show curated film references for the 2025–26 Chicago demo."""
    st.subheader("What to watch")
    st.markdown(
        "**Start with Chicago’s turnovers.** While Okoro sat, Chicago committed "
        "**17.1 turnovers with Williams on** and **12.9 with both players off** "
        "per 100 estimated possessions in comparable situations."
    )
    st.markdown(
        "| Game | Quarter | Williams on | Both players off |\n"
        "| --- | --- | --- | --- |\n"
        "| Nov. 19, 2025 · CHI at POR | Q2 | 10:05 · Stepped out | 6:34 · Offensive foul |\n"
        "| Dec. 14, 2025 · NOP at CHI | Q4 | 8:24 · Offensive foul | 10:07 · Bad pass |"
    )
    st.caption(
        "Clocks show time remaining. Start the film a few seconds before each cue and look at the "
        "ball handler’s options. The organizer’s play-by-play identifies these turnovers while Okoro sat."
    )


def show_comparison_details(result, player, exact_opponent, higher_only, *, show_film_cues=False):
    if "reason" in result:
        st.info(result["reason"])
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
        rows = [
            f"| Team stats per 100 estimated possessions | With {player} | Without {player} |",
            "| --- | ---: | ---: |",
            f"| Points scored | {result['on_points_scored']:.1f} | {result['off_points_scored']:.1f} |",
            f"| Points allowed | {result['on_points_allowed']:.1f} | {result['off_points_allowed']:.1f} |",
        ]
        if "on_turnover_rate" in result:
            rows.append(f"| Turnovers | {result['on_turnover_rate']:.1f} | {result['off_turnover_rate']:.1f} |")
        st.markdown("\n".join(rows))
        st.caption("Each row uses the same comparable situations and weights as the scoring margin.")
        if show_film_cues:
            show_chicago_film_cues()
        with st.expander("Before and after matching"):
            st.markdown(
                f"**Before matching {result['raw_difference']:+.1f}** · "
                f"**After matching {result['difference']:+.1f}**"
            )
            st.caption(
                "Net points per 100 estimated possessions with the reserve on minus off. "
                "Both use the selected filters and games where both options played. "
                "Matching keeps comparable situations and gives both options the same mix of situations."
            )
    if "games" in result:
        st.markdown("\n".join([
            f"| Playing time while the starter sat | With {player} | Without {player} |",
            "| --- | ---: | ---: |",
            f"| Eligible minutes | {result['eligible_on_minutes']:.1f} | {result['eligible_off_minutes']:.1f} |",
            f"| Matched minutes (need 40 each) | {result['on_minutes']:.1f} | {result['off_minutes']:.1f} |",
            f"| Share of eligible minutes matched (need 20% each) | {result['on_coverage']:.0%} | {result['off_coverage']:.0%} |",
            f"| Games with matched playing time (need 10 each) | {result['on_games']} | {result['off_games']} |",
            f"| Estimated possessions in matched minutes | {result['on_possessions']:,.0f} | {result['off_possessions']:,.0f} |",
        ]))
        st.caption(
            "Eligible minutes are the time considered from games that used both options. "
            "Matched minutes are the comparable situations that had enough playing time on both sides."
        )
    if higher_only and "high_on_minutes" in result:
        st.caption(
            f"Before matching, {result['high_on_minutes']:.0f} minutes with {player} and "
            f"{result['high_off_minutes']:.0f} without met the High stakes cutoff."
        )


def show_reserve_summary(result, starter, player):
    """Explain the comparison and its uncertainty in plain language."""
    difference = result["difference"]
    low, high = result["lo"], result["hi"]
    favors_with = low > 0 and difference > 0
    favors_without = high < 0 and difference < 0
    resolved = favors_with or favors_without

    if favors_with:
        action = f"Review lineups with {player} first"
        takeaway = f"With {starter} on the bench, the team had a better scoring margin when {player} played."
    elif favors_without:
        action = f"Review lineups without {player} first"
        takeaway = f"The team had a better scoring margin when both {starter} and {player} were on the bench."
    else:
        action = "Keep both options open"
        if difference < 0:
            takeaway = f"The estimate leans toward the minutes when both {starter} and {player} were on the bench."
        elif difference > 0:
            takeaway = f"The estimate leans toward the minutes when {player} played while {starter} was on the bench."
        else:
            takeaway = f"The estimate is even for both lineups while {starter} was on the bench."

    strength = "" if resolved else "Estimated "
    if difference == 0:
        score_text = "0.0 difference"
    else:
        direction = "higher" if difference > 0 else "lower"
        score_text = f"{abs(difference):.1f} {direction}"

    with st.container(key="scouting_result"):
        call, score = st.columns([1.8, 1], gap="medium")
        call.html('<p class="scout-kicker">Which lineups to review</p>')
        call.title(action, anchor=False)
        call.markdown(takeaway)
        if not resolved:
            explanation = (
                "Either option could have the better scoring margin."
                if low < 0 < high else "The two options could have the same scoring margin."
            )
            call.markdown(f"**Why it’s uncertain:** The 95% interval includes zero, which means no difference. {explanation}")
        call.caption(
            f"We compare {player} playing and sitting, with {starter} on the bench in both groups."
        )
        score.html(
            '<div class="scout-score">'
            f'<p class="scout-kicker">{strength}team scoring margin gap</p>'
            f'<p class="scout-number">{score_text}</p>'
            f'<p class="scout-unit">{html.escape(player)} playing vs. on the bench<br>'
            'Points per 100 estimated possessions</p>'
            '</div>'
        )
        score.caption(f"95% interval: {low:+.1f} to {high:+.1f}")
        score.caption(f"{result['games']} matched games")
        call.caption("Scoring margin is points scored minus points allowed. A possession is roughly one turn with the ball.")


def show_reserve(atoms, processed, selection, player_slot, controls, *, key_suffix=""):
    context = processed / "reserve_context.parquet"
    try:
        version = context.stat()
        metadata = processed / "reserve_validation.json"
        metadata_version = metadata.stat()
        turnover_file = processed / "reserve_turnovers.parquet"
        turnover_path = turnover_file if turnover_file.is_file() else None
        turnover_version = turnover_path.stat().st_mtime_ns if turnover_path is not None else None
        version_key = (version.st_mtime_ns, version.st_size, metadata_version.st_mtime_ns, turnover_version)
        validation = json.loads(metadata.read_text(encoding="utf-8"))
        choices, reserve_atoms, turnovers = reserve_inputs(selection, context, version_key, turnover_path, atoms)
    except (OSError, ValueError, KeyError, duckdb.Error):
        st.error("This comparison’s data is unavailable. Contact the dashboard administrator.")
        return
    if not choices:
        st.warning("No substitutes played in the available starter-off sample.")
        return

    default_reserve = "Patrick Williams" if selection[2:] == ("CHI", "Isaac Okoro") else choices[0]
    team, starter = selection[2:]
    wp = validation.get("win_probability", {})
    situations = ["All minutes", "Close game"]
    situation_help = (
        "**All minutes** covers any score or period allowed by More filters, including overtime.\n\n"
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
    with controls.expander("More filters"):
        period_slot, opponent_slot, matching_slot = st.columns([1, 1, 1.3], vertical_alignment="bottom")
        st.caption("Narrower filters may leave too little comparable data. Opponent filtering is unavailable for this season.")
        period = period_slot.selectbox("Period", ["All periods", "Quarter 1", "Quarter 2", "Quarter 3", "Quarter 4", "Overtime"], key=f"reserve_period{key_suffix}")
        opponent = opponent_slot.selectbox(
            "Opponent team", ["All opponents"], disabled=True, key=f"reserve_opponent{key_suffix}",
            help="A supported estimate needs 10 matched games per side. This regular-season sample has at most five games against one opponent.",
        )
        exact = matching_slot.checkbox(
            "Require same five opponents", key=f"reserve_exact_opponents{key_suffix}",
            help="Require the same five opposing players. The default matches by opposing reserve mix (0–2 or 3+).",
        )
    margin = "Within 5" if situation == "Close game" else "All margins"
    threshold = wp["higher_leverage_threshold"] if wp.get("usable") else None
    higher_only = situation == "High stakes"
    # Keep option labels stable across filter changes so the selected reserve persists.
    availability = {
        name: reserve_support(selection, version_key, name, "All periods", "All margins",
                              threshold, False, False, reserve_atoms)
        for name in choices
    }
    with player_slot.container(key="reserve_picker"):
        player = st.selectbox(
            "Reserve", choices, index=choices.index(default_reserve) if default_reserve in choices else 0,
            key=f"reserve_{team}_{starter}{key_suffix}",
            help="A reserve is a player who comes off the bench. Choose one to compare how the team played with that player on and off the court while the starter sat. The name colors apply to the default filters.",
        )
        st.html(
            '<p class="reserve-availability-legend">'
            '<span class="reserve-available">Black: enough data to compare</span>'
            ' · <span class="reserve-insufficient">Gray: too little data</span>'
            '<br>Applies to the default filters.</p>'
        )
    # Streamlit's option data-key is the original index, including during search.
    # Scope to the Reserve listbox because dropdowns render outside the widget container.
    option_colors = "\n".join(
        f'[data-testid="stSelectboxVirtualDropdown"] [role="listbox"][aria-label="Reserve"] '
        f'[role="option"][data-key="{index}"] {{ color: {"#737373" if "reason" in availability[name] else "#111111"} !important; }}'
        for index, name in enumerate(choices)
    )
    selected_color = "#737373" if "reason" in availability[player] else "#111111"
    st.html(
        f'<style>{option_colors}\n'
        f'.st-key-reserve_picker input {{ color: {selected_color} !important; -webkit-text-fill-color: {selected_color}; }}'
        '</style>'
    )
    result = reserve_result(
        selection, version_key, player, period, margin, opponent, threshold, exact, higher_only,
        reserve_atoms, turnovers,
    )
    chicago_film_cues = (
        (selection[0], team, starter, player)
        == ("2025-2026", "CHI", "Isaac Okoro", "Patrick Williams")
        and situation == "All minutes" and period == "All periods"
        and opponent == "All opponents" and not exact
    )
    with decision:
        summary, detail_tab = st.tabs(["Comparison summary", "Comparison details"])
        with detail_tab:
            show_comparison_details(
                result, player, exact, higher_only and period != "Overtime",
                show_film_cues=chicago_film_cues,
            )
        with summary:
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
                message = f"**Insufficient comparable data to estimate.**\n\n{result['reason']}"
                if active:
                    message += " Try clearing a filter in **More filters** or use **Broaden comparison** below."
                elif situation != "All minutes":
                    message += " Try **All minutes** for a wider comparison."
                st.warning(message)
            if "reason" in result and (active or situation != "All minutes"):
                st.button("Broaden comparison", key=f"broaden_reserve{key_suffix}",
                          on_click=clear_reserve_filters, args=(key_suffix,))
            if "reason" not in result:
                show_reserve_summary(result, starter, player)
                if chicago_film_cues:
                    st.markdown(
                        "**Start with turnovers.** Open **Comparison details → What to watch** "
                        "for four game-clock timestamps."
                    )
                if exact:
                    st.caption("Matched on score, time left, the number of team reserves, and the same opposing five.")
                else:
                    st.caption("Matched on score, time left, and the number of reserves on both teams.")
                st.caption("Historical team lineup results for film review. Teammates and coaching choices also affect these results.")

    if "on_fives" in result:
        with summary.container(key="scouting_lineups"):
            with st.expander("Lineup examples", expanded=True):
                st.caption("Most played five on each side. The result includes all matched lineups.")
                st.markdown(featured_fives(result))
                left, right = st.columns(2)
                for column, side, label in ((left, "on", "With reserve"), (right, "off", "Without reserve")):
                    column.markdown(f"**{label}**")
                    for caption, fives in (
                        ("More lineup examples", list(result[f"{side}_fives"].items())[1:]),
                        ("Opponent lineup examples", result[f"opposing_{side}"].items()),
                    ):
                        if fives:
                            column.caption(caption)
                        for lineup, minutes in fives:
                            chips = "".join(
                                f'<span role="listitem" class="scout-name-chip{" scout-name-chip-selected" if name == player else ""}">{html.escape(name)}</span>'
                                for name in lineup.split("|")
                            )
                            column.html(
                                '<div class="scout-lineup-example">'
                                f'<div class="scout-name-chips" role="list" aria-label="Lineup players">{chips}</div>'
                                f'<p class="scout-lineup-minutes">Matched time: {minutes:.1f} min</p>'
                                '</div>'
                            )
    if not wp.get("usable"):
        st.caption("High stakes is unavailable for this season because the win-chance model did not pass validation.")
