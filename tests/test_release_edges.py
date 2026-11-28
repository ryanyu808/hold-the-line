import pandas as pd,pytest
from holdtheline.evidence import summarize,lineup_details,opponent_details

def test_scoring_only_third_family_does_not_crash_common_cells(fox):
    a=pd.concat([fox[fox.bench.ge(2)],fox[fox.bench.eq(1)&fox.seconds.eq(0)]])
    s=summarize(a,reps=60)
    assert {r['family'] for r in s['families']}=={2,3}
    assert len(s['common_cells'])>0
    assert all(r['estimate'] is not None for r in s['families'])

def test_scoring_only_game_not_counted_as_lineup_exposure(fox):
    unit=lineup_details(fox,2).iloc[0]
    scoring=fox[fox.lineup.eq(unit.lineup)&fox.bench.eq(2)&fox.seconds.eq(0)].copy()
    scoring['game_id']='score-only-fixture'
    a=pd.concat([fox,scoring],ignore_index=True)
    updated=lineup_details(a,2).set_index('lineup').loc[unit.lineup]
    assert updated.games==unit.games
    assert updated.minutes==pytest.approx(unit.minutes)
    assert updated.pf>=unit.pf

def test_only_scoring_has_no_rate(fox):
    s=summarize(fox[fox.seconds.eq(0)],reps=10)
    assert s['families']==[] and s['minutes']==0

def test_opponent_games_require_clock_exposure(fox):
    a=fox.copy();scoring=a[a.seconds.eq(0)].copy();scoring['game_id']='score-only-fixture'
    before=opponent_details(a,2,limit=10000).set_index('opponent')
    after=opponent_details(pd.concat([a,scoring]),2,limit=10000).set_index('opponent')
    assert before.games.to_dict()==after.games.to_dict()
