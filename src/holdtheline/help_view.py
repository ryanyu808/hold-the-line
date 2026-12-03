"""Header help for the named substitute comparison."""

import json

import streamlit as st


@st.dialog("Help & methodology", width="large")
def show_comparison_help(processed):
    st.markdown("### How the comparison works")
    st.write(
        "Starters and reserves are assigned for each game. In the games we use, the selected starter "
        "opened the game and the reserve played some minutes while that starter sat. The without group "
        "pools lineups where both players were off the court."
    )
    st.markdown("#### Comparable situations")
    st.write(
        "Both options must have playing time in the same games. We compare a common mix of clock, score "
        "and rotation situations across those games. Each option needs at least 40 matched minutes, "
        "20% of its eligible minutes and 10 games with matched time. Teammates and coaching choices can vary."
    )
    st.write(
        "Standard opponent matching groups lineups by their number of reserves (0–2 or 3+). "
        "Match exact opposing five instead requires the same five opposing players."
    )
    st.write("Single-opponent filtering is unavailable: this season has at most five games against an opponent, below the ten matched games required per option.")
    st.markdown("#### Scoring margin and uncertainty")
    st.write(
        "Team scoring margin is points scored minus points allowed. We estimate possessions using average "
        "period pace. A possession is a team’s turn with the ball; this puts different game speeds on a common scale. The 95% interval reweights whole games 2,000 times with the same matched situations and "
        "the same situation weights."
    )
    st.write(
        "Rates and differences are net points per 100 estimated possessions. A positive difference favors "
        "lineups with the reserve; a negative difference favors lineups without. If the interval includes "
        "zero, the direction is unclear. Insufficient evidence means the comparison did not meet the "
        "minimum requirements. An interval that includes zero does not show that the options are equal. The Comparison details tab above the result shows the numbers for your selection."
    )
    st.markdown("#### Game situations")
    st.write(
        "All minutes covers all score margins and periods allowed by your filters. Close game keeps "
        "moments within five points, including overtime."
    )
    try:
        wp = json.loads((processed / "reserve_validation.json").read_text(encoding="utf-8")).get("win_probability", {})
    except (OSError, ValueError):
        wp = {}
    if wp.get("usable"):
        st.write(
            f"High stakes keeps regulation moments where the estimated win chance moves by at least "
            f"{100 * wp['higher_leverage_threshold']:.1f} percentage points between two points below and "
            "two above the current margin. Any regulation quarter can qualify. High stakes changes which "
            "moments count. The comparison still uses scoring margin. "
            f"The win model used {wp['training_season']} games and was checked on "
            f"{wp['evaluation_games']:,} games from the displayed season."
        )
    st.caption(
        "Historical lineup comparisons support film review. They do not isolate a player's causal "
        "contribution, establish the best replacement, or guarantee future performance."
    )
    if st.button("Done", key="close_comparison_help"):
        st.rerun()


@st.dialog("Help & methodology", width="large")
def show_group_help():
    st.markdown("### Comparing reserve groups")
    st.write("Choose a starter to see how the team performed while that player sat. Each group is defined by how many of the game's starters stayed on the floor. Starters and reserves are assigned separately for every game.")
    st.markdown("#### Reading the numbers")
    st.write("Scoring margin is points scored minus points allowed. This view reports net points per four minutes of playing time. Positive values mean the team outscored its opponents; negative values mean it was outscored. These clock-based rates differ from the per-100-estimated-possessions rates in Evaluate a substitute, so the numbers from the two views should not be compared directly.")
    st.write("Similar situations compares groups using the same mix of game half, score gap, and home or away games. All selected minutes shows the unadjusted results for your filters. The recommendation always uses the similar-situations comparison. Game speed can affect both rates.")
    st.markdown("#### Enough data and uncertainty")
    st.write("Each group needs at least 100 minutes in 15 games. At least half of its minutes must be in situations shared by the groups being compared. Each shared situation needs five minutes in at least three games per group. These rules are unchanged when you narrow the filters.")
    st.write("The 95% uncertainty interval comes from resampling whole games 2,500 times. If the difference's interval includes zero, the direction is uncertain; this does not establish that the groups are equal. Insufficient comparable data means no supported comparison is available.")
    st.markdown("#### Filters and lineup examples")
    st.write("All minutes clears the period, score-gap, and opponent restrictions. Close game keeps moments within five points, including overtime. Overtime keeps only extra periods. The Score gap filter uses the size of the lead, regardless of which team leads. Single-opponent filtering is unavailable: at most five games against one opponent cannot meet the 15-game requirement.")
    st.write("Lineups are examples from the selected group, ranked by time played. The group result pools all its qualifying lineups; it is not a head-to-head comparison of the example fives.")
    st.markdown("#### Scope and limits")
    st.write("Both views use the displayed regular-season cohort from the supplied data. Historical lineup comparisons support film review. They do not isolate a player's causal contribution, establish the best replacement, or guarantee future performance. Teammates, opponents, coaching choices, and the search across players and filters can affect the findings.")
    st.caption("AI assisted the analysis, code, and presentation. Team members remain responsible for review and interpretation.")
    if st.button("Done", key="close_group_help"):
        st.rerun()
