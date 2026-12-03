import html
import json
import logging
import os
import sys
from pathlib import Path
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import duckdb
import plotly.graph_objects as go
import streamlit as st

from holdtheline.config import DEFAULT_SEASON, FAMILIES, ROOT
from holdtheline.evidence import (
    get_atoms, lineup_details, load_catalog, opponent_details,
    reserve_details, select_atoms, summarize,
)
from holdtheline.reserve_view import show_reserve
from holdtheline.help_view import show_comparison_help, show_group_help
from holdtheline.private_runtime import RUNTIME_FILES, fetch_runtime

st.set_page_config(page_title="Hold the Line", page_icon="🏀", layout="wide", initial_sidebar_state="collapsed")
st.html(Path(__file__).with_name("scouting.css"))

DEFAULT_PERIOD = "All periods"
DEFAULT_MARGIN = "All margins"
DEFAULT_OPPONENT = "All opponents"
PERIODS = [DEFAULT_PERIOD, "Quarter 1", "Quarter 2", "Quarter 3", "Quarter 4", "Overtime"]
MARGINS = [DEFAULT_MARGIN, "Within 5", "6–10", "11–20", "21+"]


@st.cache_resource(show_spinner=False)
def provision_runtime(destination, _settings):
    fetch_runtime(destination, _settings)


def private_runtime_settings():
    try:
        return st.secrets.get("private_runtime")
    except st.errors.StreamlitSecretNotFoundError:
        return None


def scouting_header(season, show_reset=False, help_data=None, help_kind="substitute"):
    season_label = html.escape(season.replace("-", "–"))
    with st.container(key="scouting_masthead"):
        columns = st.columns([4] + ([1.6] if help_data is not None else []) + ([1] if show_reset else []), vertical_alignment="center")
        brand, actions = columns[0], columns[-1]
        brand.html(
            '<div class="scout-brand">'
            '<p class="scout-wordmark">Hold the Line</p>'
            f'<p class="scout-season">{season_label} NBA regular season</p>'
            '</div>'
        )
        if help_data is not None:
            with columns[1].container(key="scouting_help"):
                if st.button("Help", key="comparison_help", icon=":material/help_outline:",
                             help="Definitions, methodology, and how to interpret the results.", width="stretch"):
                    if help_kind == "groups":
                        show_group_help()
                    else:
                        show_comparison_help(help_data)
        if show_reset:
            actions.button("Reset demo", on_click=reset_demo, width="stretch", icon=":material/restart_alt:")


@st.cache_data(show_spinner=False, max_entries=8)
def catalog(season, data_version):
    return load_catalog(season)


@st.cache_resource(show_spinner=False, max_entries=30)
def atoms(team, anchor, season, data_version):
    # Analysis helpers copy their inputs. Share the read-only frame across reruns.
    return get_atoms(team, anchor, season)


@st.cache_data(show_spinner=False, max_entries=150)
def stats(season, data_version, team, anchor, period, margin, opponent, _atoms):
    return summarize(select_atoms(_atoms, period, margin, opponent), reps=2500)


@st.cache_data(show_spinner=False, max_entries=150)
def personnel(season, data_version, team, anchor, period, margin, opponent, family, _atoms):
    view = select_atoms(_atoms, period, margin, opponent)
    deployment = view[view.bench.clip(upper=3).eq(family)]
    units = lineup_details(deployment, family)
    reserves = {
        lineup: reserve_details(deployment[deployment.lineup.eq(lineup)], family, lineup).head(3).to_dict()
        for lineup in units.lineup
    }
    return units, reserves, opponent_details(deployment, family)


def set_situation(period, margin):
    st.session_state.period = period
    st.session_state.margin = margin
    st.session_state.opponent = DEFAULT_OPPONENT
    st.session_state.performance_view = "Common context"


def situation_buttons():
    current = (
        st.session_state.get("period", DEFAULT_PERIOD),
        st.session_state.get("margin", DEFAULT_MARGIN),
    )
    full, close, overtime = st.columns(3)
    for slot, label, key, preset in (
        (full, "All minutes", "group_all", (DEFAULT_PERIOD, DEFAULT_MARGIN)),
        (close, "Close game", "group_close", (DEFAULT_PERIOD, "Within 5")),
        (overtime, "Overtime", "group_overtime", ("Overtime", DEFAULT_MARGIN)),
    ):
        slot.button(label, key=key, on_click=set_situation, args=preset,
                    type="primary" if current == preset else "secondary", width="stretch")


def reset_demo():
    st.session_state.demo_reset = st.session_state.get("demo_reset", 0) + 1


def choose_starter(cat, team_slot, starter_slot, demo_team="SAS", demo_starter="De'Aaron Fox", *, key_suffix=""):
    teams = sorted(cat.team.unique())
    team = team_slot.selectbox("Team", teams, index=teams.index(demo_team) if demo_team in teams else 0, key=f"team_{demo_team}{key_suffix}")
    team_starters = cat[cat.team.eq(team)]
    choices = team_starters[team_starters.starts.ge(10)].anchor.tolist() or team_starters.anchor.tolist()
    anchor = starter_slot.selectbox(
        "Starter off court", choices, index=choices.index(demo_starter) if team == demo_team and demo_starter in choices else 0,
        key=f"anchor_{team}{key_suffix}",
        help="Compare team lineups while this starter sits, using only games they started. Starter and reserve roles are assigned separately for each game.",
    )
    return team, anchor


season = os.environ.get("HTL_SEASON", DEFAULT_SEASON)
processed = ROOT / "data" / "processed" / season
atom_path = processed / "atoms.parquet"
if not all((processed / name).is_file() for name in RUNTIME_FILES):
    try:
        settings = private_runtime_settings()
        if settings is not None:
            with st.spinner("Loading game data…", show_time=True):
                provision_runtime(processed, settings)
    except Exception as error:
        # Connection errors may contain credentials or signed URLs.
        logging.getLogger(__name__).warning(
            "Private runtime initialization failed (%s%s)",
            type(error).__name__,
            f", HTTP {error.code}" if isinstance(error, HTTPError) else "",
        )
        st.error("The private runtime is unavailable. Contact the dashboard administrator.")
        st.stop()
if not atom_path.exists():
    st.error("This season’s data is not ready. Contact the dashboard administrator.")
    st.stop()
version = atom_path.stat()
data_version = (version.st_mtime_ns, version.st_size)
try:
    cat = catalog(season, data_version)
except (OSError, ValueError, duckdb.Error):
    st.error("This season’s data could not be read. Contact the dashboard administrator.")
    st.stop()
if cat.empty:
    st.error("No eligible regular-season observations are available for this season. Check the approved runtime data.")
    st.stop()

reserve_ready = (processed / "reserve_context.parquet").exists() and (processed / "reserve_validation.json").exists()
if reserve_ready:
    with st.container(key="analysis_nav"):
        mode = st.segmented_control(
            "Analysis view", ["Evaluate a substitute", "Compare reserve groups"],
            default="Evaluate a substitute", selection_mode="single", required=True,
            key="analysis_view", label_visibility="collapsed", width="stretch",
        )
    if mode != "Compare reserve groups":
        scouting_header(season, show_reset=True, help_data=processed)
        controls = st.container(key="scouting_controls")
        team_slot, starter_slot, player_slot = controls.columns([.75, 1.125, 1.125])
        # New widget identities discard stale browser inputs after Reset demo.
        reset_count = st.session_state.get("demo_reset", 0)
        key_suffix = f"__{reset_count}" if reset_count else ""
        team, anchor = choose_starter(cat, team_slot, starter_slot, "CHI", "Isaac Okoro", key_suffix=key_suffix)
        a = atoms(team, anchor, season, data_version)
        show_reserve(a, processed, (season, data_version, team, anchor), player_slot, controls, key_suffix=key_suffix)
        st.stop()

scouting_header(season, help_data=processed, help_kind="groups")
controls = st.container(key="scouting_controls")
team_slot, starter_slot = controls.columns([.75, 2.25])
team, anchor = choose_starter(cat, team_slot, starter_slot)
a = atoms(team, anchor, season, data_version)
with controls:
    st.markdown("**Game situation**")
    situation_buttons()
    with st.expander("More filters"):
        period_slot, margin_slot, opponent_slot = st.columns(3)
        period = period_slot.selectbox("Period", PERIODS, key="period")
        margin = margin_slot.selectbox("Score gap", MARGINS, key="margin",
                                        help="Size of the lead, regardless of which team is ahead.")
        st.session_state.opponent = DEFAULT_OPPONENT
        opponent = opponent_slot.selectbox(
            "Opponent team", [DEFAULT_OPPONENT], key="opponent", disabled=True,
            help="A group needs 15 games for a supported estimate. This regular-season sample has at most five games against one opponent.",
        )
        st.caption("Narrower filters may leave too little comparable data. Opponent filtering is unavailable for this season.")

selection = (season, data_version, team, anchor, period, margin, opponent)
score_situation = margin if margin == DEFAULT_MARGIN else f"{margin} points"
situation = f"{period} · {score_situation} · {opponent} · {season} regular season"

st.title(f"{team} · {anchor} off court")
st.caption(situation)
if not reserve_ready:
    st.caption("Named substitute comparisons are unavailable for this season.")

result = stats(*selection, a)
fams = {row["family"]: row for row in result["families"]}
supported = {number for number, row in fams.items() if row["coverage"] >= .5 and row["lo"] is not None}
comparisons = [
    pair for pair in result.get("comparisons", [])
    if {pair["first"], pair["second"]} <= supported
]
pair = next((p for p in comparisons if (p["first"], p["second"]) == (2, 3)), comparisons[0] if comparisons else None)
winner = None
if not fams:
    st.warning("**Insufficient comparable data to estimate.** No playing time matches these filters. Choose All minutes to clear the filters.")
elif pair is None:
    st.warning("**Insufficient comparable data to estimate.** The groups do not meet the requirements for playing time, games, or comparable situations. Choose All minutes to clear the filters.")
elif not pair["direction_resolved"]:
    st.warning("**Direction uncertain.** Keep both options open: the interval includes zero.")
else:
    winner = pair["second"] if pair["difference"] > 0 else pair["first"]
    st.success(f"**Rotation to review first: {FAMILIES[winner]}.**")

if pair is not None:
    first, second = pair["first"], pair["second"]
    st.info(
        f"**Historical difference: {-pair['difference']:+.2f} net points / 4 minutes** "
        f"({FAMILIES[first]} minus {FAMILIES[second].lower()}). "
        f"95% uncertainty interval {-pair['hi']:+.2f} to {-pair['lo']:+.2f}."
    )
    st.caption("Historical team lineup results for film review. Teammates and coaching choices also affect these results.")

c1, c2, c3 = st.columns(3)
c1.metric("Minutes without the starter", f"{result.get('minutes', 0):,.0f}")
c2.metric("Games in selection", result.get("games", 0))
c3.metric("Comparable situations", len(result["common_cells"]))
if not fams:
    st.stop()

default_family = winner or next((f for f in fams if f in supported), next(iter(fams)))
units, _, _ = personnel(*selection, default_family, a)
if winner is not None and not units.empty:
    unit = units.iloc[0]
    st.markdown(f"**Most-played lineup example in that group** · {unit.minutes:.1f} min across {unit.games} games")
    names = "".join(f'<span>{html.escape(name)}</span>' for name in unit.lineup.split("|"))
    st.html(f'<div class="unit"><div class="names">{names}</div></div>')

mode = st.radio(
    "Scoring comparison", ["Common context", "Raw historical"], horizontal=True, key="performance_view",
    format_func=lambda value: {"Common context": "Similar situations", "Raw historical": "All selected minutes"}[value],
    help="Similar situations compares the same mix of game situations for each group. All selected minutes shows unadjusted results; the recommendation still uses similar situations.",
)
st.markdown("### Scoring margin per four minutes")
st.caption(
    "Four minutes is a benchmark for a short starter rest. Zero means the group held the margin. " +
    ("Bars show 95% uncertainty intervals. Orange indicates enough comparable data; gray indicates limited evidence."
     if mode == "Common context" else "Raw rates reflect the selected game mix.")
)
fig=go.Figure();labels=[]
for r in result['families']:
    label={1:'4 starters + 1 reserve',2:'3 starters + 2 reserves',3:'≤2 starters + 3+ reserves'}[r['family']];labels.append(label)
    val=r['estimate'] if mode=='Common context' else r['raw_net4']
    if val is None:continue
    good=r['coverage']>=.5 and r['lo'] is not None
    color='#b44a16' if good else '#776b60'
    if mode=='Common context' and r['lo'] is not None:
        fig.add_trace(go.Scatter(x=[r['lo'],r['hi']],y=[label,label],mode='lines+markers',line=dict(color=color,width=3),marker=dict(symbol='line-ns',size=13,line=dict(color=color,width=2)),showlegend=False,hovertemplate='95% interval endpoint: %{x:.2f}<extra></extra>'))
    fig.add_trace(go.Scatter(x=[val],y=[label],mode='markers',marker=dict(size=15,color=color,line=dict(color='#fbf8f4',width=2)),name=label,showlegend=False,customdata=[[r['minutes'],r['games'],r['coverage']]],hovertemplate='%{y}<br>%{x:.2f} net pts / 4 min<br>%{customdata[0]:.1f} minutes · %{customdata[1]} games<br>%{customdata[2]:.0%} of minutes in comparable situations<extra></extra>'))
fig.add_vline(x=0,line_width=1.5,line_dash='dot',line_color='#827365')
fig.update_layout(height=220,paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)',font=dict(size=15,color='#25211d'),colorway=['#b44a16','#776b60'],margin=dict(l=10,r=25,t=10,b=45),xaxis=dict(title='Net points / 4 minutes',zeroline=False,gridcolor='#dfd2c5'),yaxis=dict(categoryorder='array',categoryarray=labels[::-1],showgrid=False))
st.plotly_chart(fig,width='stretch',config={'displayModeBar':False})

if mode == "Raw historical":
    st.info("Unadjusted results include different game situations and game speeds. The recommendation above uses Similar situations.")

pick = st.radio(
    "Inspect a rotation group", list(fams), index=list(fams).index(default_family),
    format_func=lambda f: FAMILIES[f], horizontal=True,
)
r = fams[pick]
units, reserves, opposing_units = personnel(*selection, pick, a)
left, right = st.columns([1.5, 1], gap="large")
with left:
    st.markdown("### The five on the floor")
    st.caption("Lineup examples ranked by time played together. The group result includes all qualifying lineups.")
    for row in units.itertuples():
        names = "".join(f'<span>{html.escape(name)}</span>' for name in row.lineup.split("|"))
        st.markdown(
            f'<div class="unit"><div class="names">{names}</div><small>'
            f'{row.minutes:.1f} minutes · {row.games} games · {row.net4:+.2f} net points / 4 min (unadjusted)</small></div>',
            unsafe_allow_html=True,
        )
        roles = reserves[row.lineup]
        if roles:
            st.caption("Game-specific reserves: " + ", ".join(f"{names} ({minutes:.1f} min)" for names, minutes in roles.items()))
with right:
    st.markdown("### Data behind this group")
    st.markdown(f"**{r['minutes']:,.1f} minutes** across **{r['games']} games**")
    st.caption(f"{100 * r['coverage']:.0f}% of this group’s minutes are in comparable situations.")
    scored, allowed = st.columns(2)
    scored.metric("Scored / 4 min", f"{r['offense4']:.2f}")
    allowed.metric("Allowed / 4 min", f"{r['defense4']:.2f}")
    evidence_label = {
        "Limited sample": "Too little playing time or too few games",
        "Limited comparable context": "Too little comparable data",
        "Positive historical net": "Team outscored opponents in comparable minutes",
        "Negative historical net": "Team was outscored in comparable minutes",
        "Interval crosses zero": "Direction uncertain",
    }.get(r["status"], r["status"])
    st.markdown(f"**Evidence:** {evidence_label}")
    st.markdown("**Opponent lineup examples**")
    for row in opposing_units.itertuples():
        st.caption(" · ".join(row.opponent.split("|")) + f" — {row.minutes:.1f} min")
