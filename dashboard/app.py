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


def scouting_header(season, show_reset=False):
    season_label = html.escape(season.replace("-", "–"))
    with st.container(key="scouting_masthead"):
        brand, actions = st.columns([4, 1], vertical_alignment="center")
        brand.html(
            '<div class="scout-brand">'
            '<p class="scout-wordmark">Hold the Line</p>'
            f'<p class="scout-season">{season_label} NBA regular season</p>'
            '</div>'
        )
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
    full, close, overtime = st.columns(3)
    full.button("Full game sample", on_click=set_situation, args=(DEFAULT_PERIOD, DEFAULT_MARGIN), width="stretch")
    close.button("Within 5 points", on_click=set_situation, args=(DEFAULT_PERIOD, "Within 5"), width="stretch")
    overtime.button("Overtime", on_click=set_situation, args=("Overtime", DEFAULT_MARGIN), width="stretch")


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
    )
    return team, anchor


season = os.environ.get("HTL_SEASON", DEFAULT_SEASON)
processed = ROOT / "data" / "processed" / season
atom_path = processed / "atoms.parquet"
if not all((processed / name).is_file() for name in RUNTIME_FILES):
    try:
        settings = private_runtime_settings()
        if settings is not None:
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
    st.error("The analytical data has not been built. Run python -m holdtheline.build and python -m holdtheline.analyze.")
    st.stop()
version = atom_path.stat()
data_version = (version.st_mtime_ns, version.st_size)
try:
    cat = catalog(season, data_version)
except (OSError, ValueError, duckdb.Error):
    st.error("The runtime data is unreadable or has an incompatible schema. Restore the approved dataset and restart the app.")
    st.stop()
if cat.empty:
    st.error("No eligible regular-season observations are available for this season. Check the approved runtime data.")
    st.stop()

reserve_ready = (processed / "reserve_context.parquet").exists() and (processed / "reserve_validation.json").exists()
if reserve_ready:
    mode = st.sidebar.segmented_control(
        "Analysis view", ["Evaluate a substitute", "Compare reserve groups"],
        default="Evaluate a substitute", selection_mode="single", key="analysis_view",
    )
    if mode != "Compare reserve groups":
        scouting_header(season, show_reset=True)
        controls = st.container(key="scouting_controls")
        team_slot, starter_slot, player_slot = controls.columns([.75, 1.125, 1.125])
        # New widget identities discard stale browser inputs after Reset demo.
        reset_count = st.session_state.get("demo_reset", 0)
        key_suffix = f"__{reset_count}" if reset_count else ""
        team, anchor = choose_starter(cat, team_slot, starter_slot, "CHI", "Isaac Okoro", key_suffix=key_suffix)
        a = atoms(team, anchor, season, data_version)
        show_reserve(a, processed, (season, data_version, team, anchor), player_slot, controls, key_suffix=key_suffix)
        st.stop()

with st.sidebar:
    st.title("Choose a rotation")
    team, anchor = choose_starter(cat, st, st)
    a = atoms(team, anchor, season, data_version)
    period = st.selectbox("Period", PERIODS, key="period")
    margin = st.selectbox("Absolute score margin", MARGINS, key="margin")
    opponents = [DEFAULT_OPPONENT, *sorted(a.opponent_team.unique())]
    if st.session_state.get("opponent") not in opponents:
        st.session_state.opponent = DEFAULT_OPPONENT
    opponent = st.selectbox("Opponent team", opponents, key="opponent")
    st.caption("Only games the selected player started. Starter and reserve roles are defined for each game.")
    st.caption("All supplied seasons and Cup games are permitted. This tool uses the selected regular-season cohort.")

selection = (season, data_version, team, anchor, period, margin, opponent)
score_situation = margin if margin == DEFAULT_MARGIN else f"{margin} points"
situation = f"{period} · {score_situation} · {opponent} · {season} regular season"

scouting_header(season)
st.title(f"{team} · {anchor} off court")
st.caption(situation)
situation_buttons()
if not reserve_ready:
    st.caption("Build the private reserve context to enable named substitute evaluation.")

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
    st.warning("**Insufficient evidence.** No observed rotation minutes here. Return to the full game sample.")
elif pair is None:
    st.warning("**Insufficient comparable evidence.** Broaden the situation before choosing between reserve groups.")
elif not pair["direction_resolved"]:
    st.warning("**Keep both options open.** The historical comparison is inconclusive in this situation.")
else:
    winner = pair["second"] if pair["difference"] > 0 else pair["first"]
    st.success(f"**Rotation to review first: {FAMILIES[winner]}.**")

if pair is not None:
    first, second = pair["first"], pair["second"]
    st.info(
        f"**Historical difference: {-pair['difference']:+.2f} net points / 4 minutes** "
        f"({FAMILIES[first]} minus {FAMILIES[second].lower()}). "
        f"95% bootstrap interval {-pair['hi']:+.2f} to {-pair['lo']:+.2f}."
    )
    st.caption("Compare historical scoring margins in similar situations. Teammates, opponents and pace can affect the gap.")

c1, c2, c3 = st.columns(3)
c1.metric("Minutes without the starter", f"{result.get('minutes', 0):,.0f}")
c2.metric("Games represented", result.get("games", 0))
c3.metric("Shared game situations", len(result["common_cells"]))
if not fams:
    st.stop()

default_family = winner or next((f for f in fams if f in supported), next(iter(fams)))
units, _, _ = personnel(*selection, default_family, a)
if winner is not None and not units.empty:
    unit = units.iloc[0]
    st.markdown(f"**Most-used observed five in that group** · {unit.minutes:.1f} min across {unit.games} games")
    st.write(" · ".join(unit.lineup.split("|")))

mode = st.radio("Scoring comparison", ["Common context", "Raw historical"], horizontal=True, key="performance_view")
st.markdown("### Scoring margin per four minutes")
st.caption(
    "Zero means the group held the margin. " +
    ("Bars show 95% intervals from resampling whole games."
     if mode == "Common context" else "Raw rates reflect the selected game mix.")
)
fig=go.Figure();labels=[]
for r in result['families']:
    label={1:'4 starters + 1 reserve',2:'3 starters + 2 reserves',3:'≤2 starters + 3+ reserves'}[r['family']];labels.append(label)
    val=r['estimate'] if mode=='Common context' else r['raw_net4']
    if val is None:continue
    good=r['coverage']>=.5 and r['lo'] is not None
    color='#234d74' if good else '#627387'
    if mode=='Common context' and r['lo'] is not None:
        fig.add_trace(go.Scatter(x=[r['lo'],r['hi']],y=[label,label],mode='lines+markers',line=dict(color=color,width=3),marker=dict(symbol='line-ns',size=13,line=dict(color=color,width=2)),showlegend=False,hovertemplate='95% interval endpoint: %{x:.2f}<extra></extra>'))
    fig.add_trace(go.Scatter(x=[val],y=[label],mode='markers',marker=dict(size=15,color=color,line=dict(color='#f7f9fb',width=2)),name=label,showlegend=False,customdata=[[r['minutes'],r['games'],r['coverage']]],hovertemplate='%{y}<br>%{x:.2f} net pts / 4 min<br>%{customdata[0]:.1f} minutes · %{customdata[1]} games<br>%{customdata[2]:.0%} of minutes in shared contexts<extra></extra>'))
fig.add_vline(x=0,line_width=1.5,line_dash='dot',line_color='#66778a')
fig.update_layout(height=220,paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)',font=dict(size=15),margin=dict(l=10,r=25,t=10,b=45),xaxis=dict(title='Net points / 4 minutes',zeroline=False,gridcolor='#d4dde6'),yaxis=dict(categoryorder='array',categoryarray=labels[::-1],showgrid=False))
st.plotly_chart(fig,width='stretch',config={'displayModeBar':False})

if mode == "Raw historical":
    st.info("Raw rates describe the actual game mix and are pace sensitive. The coaching call above uses the common-context comparison.")

pick = st.radio(
    "Inspect a rotation group", list(fams), index=list(fams).index(default_family),
    format_func=lambda f: FAMILIES[f], horizontal=True,
)
r = fams[pick]
units, reserves, opposing_units = personnel(*selection, pick, a)
left, right = st.columns([1.5, 1], gap="large")
with left:
    st.markdown("### The five on the floor")
    st.caption("Observed units ranked by minutes played together.")
    for row in units.itertuples():
        names = html.escape(" · ".join(row.lineup.split("|")))
        st.markdown(
            f'<div class="unit"><div class="names">{names}</div><small>'
            f'{row.minutes:.1f} minutes · {row.games} exposure games · {row.net4:+.2f} raw net pts / 4 min</small></div>',
            unsafe_allow_html=True,
        )
        roles = reserves[row.lineup]
        if roles:
            st.caption("Game-specific reserves: " + ", ".join(f"{names} ({minutes:.1f} min)" for names, minutes in roles.items()))
with right:
    st.markdown("### Evidence and tradeoff")
    st.markdown(f"**{r['minutes']:,.1f} minutes** across **{r['games']} games**")
    st.caption(f"{100 * r['coverage']:.0f}% of this group’s minutes are in shared situations.")
    scored, allowed = st.columns(2)
    scored.metric("Scored / 4 min", f"{r['offense4']:.2f}")
    allowed.metric("Allowed / 4 min", f"{r['defense4']:.2f}")
    st.caption("Raw rates reflect the selected game mix and pace.")
    st.markdown(f"**Evidence:** {r['status']}")
    st.markdown("**Most observed opposing fives**")
    for row in opposing_units.itertuples():
        st.caption(" · ".join(row.opponent.split("|")) + f" — {row.minutes:.1f} min")

with st.expander('Metric, scope and interpretation'):
    st.markdown('''**Primary measure:** a weighted average of each deployment’s net points per minute across shared half, margin-band (within 10 / wider) and home/away contexts, multiplied by four. The common weights follow pooled clock exposure in those cells. The same reference context mix applies to every supported deployment.

**Support:** at least 100 minutes and 15 games per deployment. A shared cell needs five minutes in at least three games per deployment. At least half a deployment’s minutes must lie in those cells for a supported comparison. The 95% bands resample complete games, retaining all events in a sampled game. These are evidence screens, not confidence scores.

**Scope:** only this team’s observed absences in games the selected player started, with at least one game-specific substitute. Score events at zero elapsed clock remain in their actual valid lineup/deployment ledger. One clock-correction game and one ambiguous scoring game are excluded from performance analysis.

**Limits:** observational association, changing teammates and opponents, uncertain availability, and possible serial dependence. Clock rates are pace sensitive. Possession-normalized efficiency and formal leverage are not implied by these values. Exact opposing lineups are shown for context, not individual defensive assignments. Multiple comparisons and model choices limit any interpretation as a player-value ranking.''')
    wp_path=processed/'model_validation.json'
    if wp_path.exists():
        try:
            model=json.loads(wp_path.read_text());baseline=model['baseline']
            st.caption(f"Win-probability validation: {model['test_games']} held-out games; Brier score {baseline['brier']:.3f}; calibration error {baseline['ece']:.1%}. The 5% calibration gate was not met, so this tool uses descriptive score/time contexts rather than formal win-probability leverage.")
        except (OSError,ValueError,KeyError,TypeError):st.caption('The optional validation summary is unavailable. Formal win-probability leverage is not used.')
    st.caption('AI assisted data engineering, analysis, coding and presentation drafting. Team members remain responsible for review and defense.')
st.caption(f'HOLD THE LINE  ·  Historical rotation evidence  ·  {season} selected cohort  ·  No causal substitution claim')
