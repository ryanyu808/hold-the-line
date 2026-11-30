import sys,json,os,html
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import streamlit as st
import plotly.graph_objects as go
import pandas as pd
import duckdb
from holdtheline.config import ROOT,DEFAULT_SEASON,FAMILIES
from holdtheline.evidence import load_catalog,get_atoms,select_atoms,summarize,lineup_details,opponent_details,reserve_details

st.set_page_config(page_title='Hold the Line',page_icon='🏀',layout='wide',initial_sidebar_state='auto')
st.markdown('''<style>
@import url('https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700&family=Inter:wght@400;500;600;700&display=swap');
html,body,[class*="css"],.stApp{font-family:Inter,Arial,sans-serif;background:#0c1220;color:#edf2fa} .block-container{padding-top:4rem;max-width:1480px}
[data-testid="stSidebar"]{background:#111c2e;border-right:1px solid #26344b} h1{font-family:'Barlow Condensed',Arial,sans-serif!important;font-size:4rem!important;letter-spacing:.035em;color:#f3f6fb;margin-bottom:0!important}
h2,h3{letter-spacing:-.025em} h3{font-size:1.35rem!important} [data-testid="stMain"] h1{font-size:3.1rem!important;line-height:1.1!important} [data-testid="stSidebar"] h1{font-size:1.8rem!important;line-height:1.1!important} [data-testid="stVerticalBlock"]{gap:.65rem} .eyebrow{font-size:12px;letter-spacing:.16em;color:#6fe4d0;font-weight:700} .sub{font-size:15px;color:#aab8cb;max-width:850px;margin-bottom:12px}
.rule{height:1px;background:#26344b;margin:16px 0 24px} .unit{padding:16px 0;border-bottom:1px solid #253249}.unit .names{font-size:17px;color:#e7edf7;line-height:1.7}.unit small{color:#9aabc2}
[data-testid="stMetricValue"]{color:#e7edf7;font-size:2rem} [data-testid="stMetricLabel"]{color:#9aabc2} .method{color:#9caec5;font-size:13px;line-height:1.6}.status{color:#5eead4;font-size:13px;font-weight:600} .stButton button{border-radius:6px} footer{visibility:hidden}
@media(max-width:768px){.block-container{padding:3.5rem 1rem 2rem!important}[data-testid="stMain"] h1{font-size:2.6rem!important}}
</style>''',unsafe_allow_html=True)

@st.cache_data(show_spinner=False)
def catalog(season):return load_catalog(season)
@st.cache_data(show_spinner=False,max_entries=30)
def atoms(team,anchor,season):return get_atoms(team,anchor,season)
@st.cache_data(show_spinner=False,max_entries=100)
def stats(a):return summarize(a,reps=2500)

season=os.environ.get('HTL_SEASON',DEFAULT_SEASON)
processed=ROOT/'data'/'processed'/season
if not (processed/'atoms.parquet').exists():
    st.error('The analytical data has not been built. Run python -m holdtheline.build and python -m holdtheline.analyze.');st.stop()
try:cat=catalog(season)
except (OSError,ValueError,duckdb.Error):
    st.error('The runtime data is unreadable or has an incompatible schema. Restore the approved dataset and restart the app.');st.stop()
if cat.empty:
    st.error('No eligible regular-season observations are available for this season. Check the approved runtime data.');st.stop()
with st.sidebar:
    st.markdown('<div class="eyebrow">ROTATION RESEARCH</div>',unsafe_allow_html=True)
    st.title('The rest window')
    teams=sorted(cat.team.unique());team=st.selectbox('Team',teams,index=teams.index('SAS') if 'SAS' in teams else 0)
    choices=cat[(cat.team==team)&cat.starts.ge(10)].anchor.tolist() or cat[cat.team==team].anchor.tolist()
    anchor=st.selectbox('Starting player off court',choices,index=choices.index("De'Aaron Fox") if "De'Aaron Fox" in choices else 0,key='anchor_'+team)
    st.caption('Only games this player started. Historical absences can reflect rest or other circumstances.')
    a=atoms(team,anchor,season)
    period=st.selectbox('Period',['All periods','Quarter 1','Quarter 2','Quarter 3','Quarter 4','Overtime'])
    margin=st.selectbox('Absolute score margin',['All margins','Within 5','6–10','11–20','21+'])
    opponent=st.selectbox('Opponent team',['All opponents']+sorted(a.opponent_team.unique()))
    st.divider();st.caption(f'{season} • Regular Season label only')
    st.caption('All supplied seasons and Cup games are permitted. This view deliberately uses the selected season’s Regular Season label only. Availability is unknown outside observed participation.')

view=select_atoms(a,period,margin,opponent);result=stats(view)
st.markdown('<div class="eyebrow">THE SIXTH MAN ADVANTAGE</div>',unsafe_allow_html=True)
st.title('HOLD THE LINE')
st.markdown('<div class="sub">How does a team preserve the margin when a starter leaves the floor?</div>',unsafe_allow_html=True)
st.markdown(f'### {team} · {anchor} off court')
st.caption('Observed reserve deployments grouped by the number of game-specific starters retained. Every filter updates scoring, exposure, samples and uncertainty.')
c1,c2,c3=st.columns(3)
c1.metric('Observed absence minutes',f"{result.get('minutes',0):,.0f}")
c2.metric('Games represented',result.get('games',0))
c3.metric('Comparable situations',len(result.get('common_cells',[])))
st.markdown('<div class="rule"></div>',unsafe_allow_html=True)
if not result['families']:
    st.warning('Insufficient Evidence — no observed reserve deployments match this view. Broaden the filters to review a larger historical sample.');st.stop()
mode=st.radio('Performance view',['Common context','Raw historical'],horizontal=True,label_visibility='collapsed')
st.markdown('### Net points over four minutes')
st.caption('Positive values mean the team outscored its opponents. Zero means it held the margin.'+(' The bands are 95% exploratory intervals from 2,500 whole-game bootstrap draws.' if mode=='Common context' else ' Raw rates describe the selected game mix; no uncertainty bands are shown.'))
fig=go.Figure();labels=[]
for r in result['families']:
    label={1:'4 starters + 1 reserve',2:'3 starters + 2 reserves',3:'≤2 starters + 3+ reserves'}[r['family']];labels.append(label)
    val=r['estimate'] if mode=='Common context' else r['raw_net4']
    if val is None:continue
    good=r['coverage']>=.5 and r['lo'] is not None
    color='#63e6cc' if good else '#7e8fa8'
    if mode=='Common context' and r['lo'] is not None:
        fig.add_trace(go.Scatter(x=[r['lo'],r['hi']],y=[label,label],mode='lines+markers',line=dict(color=color,width=3),marker=dict(symbol='line-ns',size=13,line=dict(color=color,width=2)),showlegend=False,hovertemplate='95% interval endpoint: %{x:.2f}<extra></extra>'))
    fig.add_trace(go.Scatter(x=[val],y=[label],mode='markers',marker=dict(size=15,color=color,line=dict(color='#0c1220',width=2)),name=label,showlegend=False,customdata=[[r['minutes'],r['games'],r['coverage']]],hovertemplate='%{y}<br>%{x:.2f} net pts / 4 min<br>%{customdata[0]:.1f} minutes · %{customdata[1]} games<br>%{customdata[2]:.0%} of minutes in shared contexts<extra></extra>'))
fig.add_vline(x=0,line_width=1.5,line_dash='dot',line_color='#899ab2')
fig.update_layout(height=250,paper_bgcolor='#0c1220',plot_bgcolor='#0c1220',font=dict(family='Inter, Arial',color='#e1e9f4',size=15),margin=dict(l=10,r=25,t=10,b=45),xaxis=dict(title='Net points / 4 minutes',zeroline=False,gridcolor='#26344b'),yaxis=dict(categoryorder='array',categoryarray=labels[::-1],gridcolor='#0c1220'))
st.plotly_chart(fig,width='stretch',config={'displayModeBar':False})
if mode=='Raw historical':st.info('Raw rates include the observed game mix and are pace sensitive. Common context uses only overlapping half, margin-band and home/away situations. Raw rates are descriptive and have no uncertainty bands in this view.')
else:
    supported=[r for r in result['families'] if r['coverage']>=.5 and r['lo'] is not None]
    resolved=[r for r in result.get('comparisons',[]) if r['direction_resolved'] and all(next(v for v in result['families'] if v['family']==f)['coverage']>=.5 for f in [r['first'],r['second']])]
    if len(supported)<2:st.warning('Insufficient comparable evidence — raw deployments are visible below, but these filters do not support a stable common-context comparison. Broaden the view.')
    else:
        pairs=[p for p in result.get('comparisons',[]) if all(next(v for v in result['families'] if v['family']==f)['coverage']>=.5 for f in [p['first'],p['second']])]
        pair=next((p for p in pairs if p['first']==2 and p['second']==3),pairs[0] if pairs else None)
        if pair:
            short={1:'4 starters / 1 reserve',2:'3 starters / 2 reserves',3:'≤2 starters / 3+ reserves'}
            st.info(f"**Historical difference: {-pair['difference']:+.2f} net points / 4 minutes** (95% bootstrap interval {-pair['hi']:+.2f} to {-pair['lo']:+.2f}). {short[pair['first']]} minus {short[pair['second']]}.")
            st.caption('Exploratory association. Changing teammates, opponents, pace and coaching choices can explain the difference. An interval containing zero does not establish equivalence.')
        else:st.warning('A reliable paired interval could not be estimated for these filters. This does not establish that the deployments perform equally. Broaden the view.')

fams={r['family']:r for r in result['families']}
default_family=next((f for f,r in fams.items() if r['estimate'] is not None and r['coverage']>=.5),next(iter(fams)))
pick=st.radio('Inspect an observed deployment',list(fams),index=list(fams).index(default_family),format_func=lambda f:FAMILIES[f],horizontal=True)
r=fams[pick]
left,right=st.columns([1.5,1],gap='large')
with left:
    st.markdown('### The five on the floor')
    st.caption('Most observed units by clock minutes. These are historical combinations, not a proposed active roster.')
    for row in lineup_details(view,pick).itertuples():
        st.markdown(f'<div class="unit"><div class="names">'+ html.escape(' · '.join(row.lineup.split('|')))+f'</div><small>{row.minutes:.1f} minutes · {row.games} exposure games · {row.net4:+.2f} raw net pts / 4 min</small></div>',unsafe_allow_html=True)
        roles=reserve_details(view,pick,row.lineup)
        if len(roles):st.caption('Game-specific reserves: '+'; '.join(f'{names} ({minutes:.1f} min)' for names,minutes in roles.head(3).items()))
with right:
    st.markdown('### Evidence & tradeoff')
    st.markdown(f"**{r['minutes']:,.1f} minutes** across **{r['games']} games**")
    st.caption(f"{r['effective_games']:.1f} effective games by exposure concentration. {100*r['coverage']:.0f}% of this deployment’s minutes lie in the shared contexts.")
    p,q=st.columns(2);p.metric('Scored / 4 min',f"{r['offense4']:.2f}");q.metric('Allowed / 4 min',f"{r['defense4']:.2f}")
    st.caption('Raw scoring rates. Different pace and game mix can affect both.')
    st.markdown(f"**Evidence:** {r['status']}")
    st.markdown('**Opposing personnel actually observed**')
    for row in opponent_details(view,pick).itertuples():st.caption(' · '.join(row.opponent.split('|'))+f' — {row.minutes:.1f} min')
    st.markdown('**Coaching review**')
    st.write('Which reserves supplied these minutes, which starters stayed, and does the scoring tradeoff fit the intended rest spell? Review film to test possible screening or pick-and-roll explanations; those actions are not measured here.')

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
