import json
from holdtheline.config import ROOT,DEFAULT_SEASON

def test_source_rows_and_game_keys(db):
    assert db.execute('SELECT count(*),count(distinct seq),count(distinct game_id) FROM events').fetchone()==(762154,762154,1322)
    assert db.execute("SELECT count(*) FROM events WHERE game_id='0022500449'").fetchone()[0]>0
    assert db.execute('SELECT count(*) FROM events WHERE game_date IS NULL OR rem IS NULL OR t IS NULL').fetchone()[0]==0

def test_valid_lineups_and_bench_membership(db):
    assert db.execute("""SELECT count(*) FROM atoms WHERE list_unique(string_split(lineup,'|'))<>5 OR list_unique(string_split(opponent,'|'))<>5 OR list_count(list_intersect(string_split(lineup,'|'),string_split(opponent,'|')))<>0 OR bench<>5-list_count(list_intersect(string_split(lineup,'|'),string_split(starters,'|'))) OR bench NOT BETWEEN 0 AND 5""").fetchone()[0]==0

def test_score_and_clock_every_team_game(db):
    assert db.execute('''WITH a AS(SELECT game_id,team,sum(seconds) sec,sum(pf) pf,sum(pa) pa FROM atoms GROUP BY 1,2)
    SELECT count(*) FROM a JOIN games g USING(game_id) WHERE sec<>expected_seconds OR pf<>CASE WHEN team=away_team THEN final_a ELSE final_h END OR pa<>CASE WHEN team=away_team THEN final_h ELSE final_a END''').fetchone()[0]==0
    assert db.execute('SELECT count(*) FROM games WHERE accepted').fetchone()[0]==1320

def test_player_minute_conservation(db):
    total=db.execute("SELECT sum(seconds)/60 FROM atoms,unnest(string_split(lineup,'|')) u(player) WHERE kind='time'").fetchone()[0]
    assert total==637050
    assert db.execute("SELECT sum(seconds)/60/2 FROM atoms WHERE kind='time'").fetchone()[0]==63705

def test_period_boundaries_and_overtime(db):
    assert db.execute("SELECT count(*) FROM events WHERE accepted AND seconds>0 AND (next_period<>period OR next_t<=t)").fetchone()[0]==0
    assert db.execute("SELECT count(*) FROM events WHERE t<>CASE WHEN period<=4 THEN (period-1)*720+720-rem ELSE 2880+(period-5)*300+300-rem END").fetchone()[0]==0
    assert db.execute('SELECT count(*) FROM atoms WHERE period>4 AND seconds>0').fetchone()[0]>0
    assert db.execute('SELECT count(*) FROM games WHERE accepted AND mod(expected_seconds-2880,300)<>0').fetchone()[0]==0

def test_score_event_attribution_and_zero_clock(db):
    assert db.execute('SELECT count(*) FROM events WHERE accepted AND ((da>0 AND team<>away_team) OR (dh>0 AND team<>home_team))').fetchone()[0]==0
    assert db.execute("SELECT count(*) FROM atoms a JOIN events e USING(seq) WHERE a.kind='score' AND (NOT e.valid OR a.seconds<>0 OR a.lineup<>CASE WHEN a.home=1 THEN e.hkey ELSE e.akey END)").fetchone()[0]==0
    assert db.execute("SELECT count(*) FROM events WHERE accepted AND seconds=0 AND da+dh>0").fetchone()[0]>100
    assert db.execute("SELECT sum(pf)-sum(pa) FROM atoms").fetchone()[0]==0

def test_unsafe_games_excluded(db):
    assert set(r[0] for r in db.execute('SELECT game_id FROM games WHERE NOT accepted').fetchall())=={'0022500449','22500508'}
    assert db.execute('SELECT count(*) FROM atoms a JOIN games g USING(game_id) WHERE NOT g.accepted').fetchone()[0]==0
    assert db.execute('SELECT count(*) FROM events WHERE NOT valid AND (da<>0 OR dh<>0)').fetchone()[0]==1

def test_complete_substitution_batches(db):
    rows=db.execute('''WITH ordered AS(SELECT *,lag(akey) over(partition by game_id order by seq) prev_a,lag(hkey) over(partition by game_id order by seq) prev_h FROM events),
    sub AS(SELECT game_id,period,rem,arg_min(prev_a,seq) prev_a,arg_min(prev_h,seq) prev_h,
    list(struct_pack(side:=case when team=away_team then 'a' else 'h' end,entered:=entered,departed:="left") order by seq) actions
    FROM ordered WHERE event_type='substitution' GROUP BY 1,2,3),
    fin AS(SELECT game_id,period,rem,arg_max(akey,seq) filter(where valid) fa,arg_max(hkey,seq) filter(where valid) fh FROM events GROUP BY 1,2,3)
    SELECT prev_a,prev_h,actions,fa,fh FROM sub JOIN fin USING(game_id,period,rem)''').fetchall()
    assert len(rows)==41272
    for pa,ph,actions,fa,fh in rows:
        assert fa and fh
        states={'a':set((pa or '').split('|'))-{''},'h':set((ph or '').split('|'))-{''}}
        for act in actions:
            if act['entered']:states[act['side']].add(act['entered'])
            if act['departed']:states[act['side']].discard(act['departed'])
        assert states['a']==set(fa.split('|')) and states['h']==set(fh.split('|'))

def test_saved_validation_matches_artifacts(db):
    v=json.loads((ROOT/'data'/'processed'/DEFAULT_SEASON/'validation.json').read_text())
    assert v['retained_games']==1320 and v['recovered_games']==293
    assert v['points_for']==db.execute('SELECT sum(pf) FROM atoms').fetchone()[0]

def test_context_margin_uses_pre_score_and_post_time(db):
    assert db.execute('''SELECT count(*) FROM atoms a JOIN events e USING(seq)
    WHERE a.margin<>CASE WHEN a.home=0 THEN 1 ELSE -1 END *
    CASE WHEN a.kind='score' THEN (e.away_score-e.da)-(e.home_score-e.dh) ELSE e.away_score-e.home_score END''').fetchone()[0]==0
