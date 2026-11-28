from holdtheline.basketball import candidate_possessions

def event(seq,kind,**kw):
    return dict(seq=seq,event_type=kind,period=kw.pop('period',1),rem=kw.pop('rem',600),away_team='A',home_team='B',team=kw.pop('team','A'),**kw)

def test_technical_does_not_end_possession():
    assert candidate_possessions([event(1,'free throw',description='technical',num=1,outof=1,result='made')])==[]

def test_and_one_single_ending():
    z=candidate_possessions([event(1,'shot',result='made'),event(2,'free throw',num=1,outof=1,result='made')])
    assert len(z)==1 and z[0]['cause']=='final free throw'

def test_rebounds_and_turnovers():
    z=candidate_possessions([event(1,'shot',result='missed'),event(2,'rebound',type='offensive'),event(3,'shot',result='missed'),event(4,'rebound',type='defensive',team='B'),event(5,'turnover',team='B')])
    assert [x['team'] for x in z]==['A','B']

def test_retained_free_throw_and_period_expiry():
    z=candidate_possessions([event(1,'shot',result='missed'),event(2,'free throw',type='flagrant',num=2,outof=2,result='made'),event(3,'end of period',rem=0)])
    assert len(z)==1 and z[0]['cause']=='period expiry'

def test_jump_ball_and_overtime():
    z=candidate_possessions([event(1,'shot',result='missed'),event(2,'jump ball',team_possession='B'),event(3,'turnover',period=5,rem=250,team='B')])
    assert [x['team'] for x in z]==['A','B'] and z[-1]['period']==5
