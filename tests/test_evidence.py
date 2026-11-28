import json
import numpy as np,pandas as pd,pytest
from holdtheline.config import ROOT,DEFAULT_SEASON
from holdtheline.evidence import summarize,select_atoms,prepare,lineup_details,opponent_details

def test_absence_scope_and_actual_units(fox):
    assert all("De'Aaron Fox" in x.split('|') for x in fox.starters)
    assert all("De'Aaron Fox" not in x.split('|') for x in fox.lineup)
    assert fox.game_id.nunique()==67
    assert fox.data_set.str.contains('Regular Season').all()
    assert all(x in set(fox.lineup) for x in lineup_details(fox,2).lineup)
    assert all(x in set(fox.opponent) for x in opponent_details(fox,2).opponent)

@pytest.mark.parametrize('period',['Quarter 1','Quarter 2','Quarter 3','Quarter 4','Overtime'])
def test_period_filters(fox,period):
    a=select_atoms(fox,period=period)
    assert a.period.ge(5).all() if period=='Overtime' else a.period.eq(int(period[-1])).all()
    assert a.seconds.sum()<fox.seconds.sum()

@pytest.mark.parametrize('margin',['Within 5','6–10','11–20','21+'])
def test_margin_filters(fox,margin):
    a=select_atoms(fox,margin=margin);m=a.margin.abs()
    checks={'Within 5':m.le(5),'6–10':m.between(6,10),'11–20':m.between(11,20),'21+':m.ge(21)}
    assert checks[margin].all() and a.seconds.sum()<fox.seconds.sum()

def test_opponent_date_empty_and_limited_states(fox):
    opp=fox.opponent_team.iloc[0];a=select_atoms(fox,opponent=opp)
    assert a.opponent_team.eq(opp).all()
    assert all(r['status']=='Limited sample' for r in summarize(a,reps=40)['families'])
    assert summarize(select_atoms(fox,date_start='2100-01-01'))['status']=='Insufficient evidence'

def test_context_features_and_direction(fox):
    a=prepare(fox)
    assert set(a.cell.str.split('_').str[0])<= {'H1','H2','OT'}
    assert (a.family==a.bench.clip(upper=3)).all()
    s=summarize(fox,reps=2500);r={x['family']:x for x in s['families']}
    assert r[2]['estimate']==pytest.approx(1.7569171755)
    assert r[2]['lo']>0 and r[3]['lo']<0<r[3]['hi']
    d=s['comparisons'][0]
    assert d['difference']==pytest.approx(r[3]['estimate']-r[2]['estimate'])
    assert d['hi']<0 and d['direction_resolved']
    assert r[1]['estimate'] is None and r[1]['status']=='Limited sample'
    saved=json.loads((ROOT/'data'/'processed'/DEFAULT_SEASON/'demo.json').read_text())['summary']
    assert s==saved

def test_whole_game_bootstrap_invariant_to_splitting_atoms(fox):
    # Splitting each game event into two weighted rows must not narrow intervals.
    doubled=pd.concat([fox,fox],ignore_index=True)
    doubled[['seconds','pf','pa']]=doubled[['seconds','pf','pa']]/2
    a=summarize(fox,reps=150);b=summarize(doubled,reps=150)
    for x,y in zip(a['families'],b['families']):
        assert x['games']==y['games']
        for k in ['estimate','lo','hi','minutes']:assert x[k]==pytest.approx(y[k]) if x[k] is not None else y[k] is None

def test_model_game_separation():
    p=ROOT/'data'/'processed'/DEFAULT_SEASON
    d=pd.read_parquet(p/'wp_snapshots.parquet')
    assert d.groupby('game_id').split.nunique().max()==1
    assert d[d.split=='train'].game_date.max()<d[d.split=='calibration'].game_date.min()
    assert d[d.split=='calibration'].game_date.max()<d[d.split=='test'].game_date.min()
    assert not json.loads((p/'wp_model.json').read_text())['usable']
    for fn in ['model_validation.json','rotation_model_validation.json']:assert json.loads((p/fn).read_text())['game_sets_disjoint']
