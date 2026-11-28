"""Separate time and scoring ledgers; never move points to a neighboring lineup."""
import argparse,json,hashlib,time
from pathlib import Path
import duckdb
from .config import ROOT,DEFAULT_SEASON

def build(season=DEFAULT_SEASON,root=ROOT):
    out=root/'data'/'processed'/season;out.mkdir(parents=True,exist_ok=True)
    src=root/'data'/'raw'/f'{season}_combined_stats.csv'
    con=duckdb.connect();con.execute("SET memory_limit='2GB';SET threads=4")
    con.execute("CREATE TABLE raw AS SELECT row_number() over() seq,* FROM read_csv(?,header=true,all_varchar=true,delim=',',quote='\"',escape='\"')",[str(src)])
    names=[r[0] for r in con.execute('DESCRIBE raw').fetchall()]
    required={'away_team','home_team','team_possession'}
    if not required.issubset(names):raise ValueError('Selected season uses an unvalidated older schema. Add and validate a schema adapter before using it; no season substitution occurs automatically.')
    num=['period','away_score','home_score','points','num','outof']
    expr=','.join(f'try_cast("{c}" as integer) "{c}"' for c in num)
    con.execute('CREATE TABLE typed AS SELECT * EXCLUDE('+','.join(num)+'),'+expr+''',
    coalesce(try_cast(date as date),cast(try_strptime(date,'%m/%d/%Y') as date)) game_date,
    try_cast(split_part(remaining_time,':',1) as int)*3600+try_cast(split_part(remaining_time,':',2) as int)*60+try_cast(split_part(remaining_time,':',3) as double) rem,
    array_to_string(list_sort([a1,a2,a3,a4,a5]),'|') akey,array_to_string(list_sort([h1,h2,h3,h4,h5]),'|') hkey,
    list_unique([a1,a2,a3,a4,a5])=5 and list_unique([h1,h2,h3,h4,h5])=5 and list_unique([a1,a2,a3,a4,a5,h1,h2,h3,h4,h5])=10 valid
    FROM raw''')
    con.execute('''CREATE TABLE timeline AS WITH t AS(SELECT *,CASE WHEN period<=4 THEN (period-1)*720+720-rem ELSE 2880+(period-5)*300+300-rem END t FROM typed)
    SELECT *,lead(t) over w next_t,lead(period) over w next_period,lag(t) over w prev_t,
    away_score-coalesce(lag(away_score) over w,0) da,home_score-coalesce(lag(home_score) over w,0) dh
    FROM t WINDOW w AS(PARTITION BY game_id ORDER BY seq)''')
    con.execute('''CREATE TABLE games AS SELECT game_id,min(game_date) game_date,min(data_set) data_set,min(away_team) away_team,min(home_team) home_team,
    arg_min(akey,seq) filter(where period=1 and t=0 and valid) start_a,arg_min(hkey,seq) filter(where period=1 and t=0 and valid) start_h,
    max(t) expected_seconds,arg_max(away_score,seq) final_a,arg_max(home_score,seq) final_h,
    count(*) filter(where t<prev_t) clock_backwards,count(*) filter(where not valid and (da<>0 or dh<>0)) ambiguous_scoring,
    sum(da) ledger_a,sum(dh) ledger_h,sum(coalesce(points,0)) filter(where result='made') made_points,
    count(*) filter(where da<0 or dh<0) decreasing_scores,
    count(*) filter(where next_period=period and next_t>t and not valid) invalid_time_intervals
    FROM timeline GROUP BY 1''')
    con.execute('''ALTER TABLE games ADD COLUMN accepted BOOLEAN''')
    con.execute('''UPDATE games SET accepted=clock_backwards=0 and ambiguous_scoring=0 and decreasing_scores=0 and invalid_time_intervals=0 and start_a is not null and start_h is not null and ledger_a=final_a and ledger_h=final_h and made_points=final_a+final_h''')
    con.execute('''CREATE TABLE ledger AS SELECT t.*,g.start_a,g.start_h,g.accepted,
    case when next_period=period and next_t>t and valid then next_t-t else 0 end AS seconds
    FROM timeline t JOIN games g USING(game_id)''')
    # Two disjoint ledgers: elapsed intervals and score changes at event snapshots.
    con.execute('''CREATE TABLE atoms AS
    WITH base AS(SELECT *, 'time' kind,seconds exposure,0 for_a,0 for_h,away_score-home_score event_margin FROM ledger WHERE seconds>0
    UNION ALL SELECT *,'score',0,da,dh,(away_score-da)-(home_score-dh) FROM ledger WHERE (da<>0 or dh<>0) AND valid)
    SELECT seq,game_id,game_date,data_set,period,rem,t,kind,away_team team,home_team opponent_team,akey lineup,hkey opponent,start_a starters,start_h opponent_starters,
    0 home,exposure AS seconds,for_a pf,for_h pa,event_margin margin,
    5-list_count(list_intersect(string_split(akey,'|'),string_split(start_a,'|'))) bench,
    5-list_count(list_intersect(string_split(hkey,'|'),string_split(start_h,'|'))) opponent_bench
    FROM base WHERE accepted
    UNION ALL SELECT seq,game_id,game_date,data_set,period,rem,t,kind,home_team,away_team,hkey,akey,start_h,start_a,1,exposure,for_h,for_a,-event_margin,
    5-list_count(list_intersect(string_split(hkey,'|'),string_split(start_h,'|'))),5-list_count(list_intersect(string_split(akey,'|'),string_split(start_a,'|')))
    FROM base WHERE accepted''')
    for tbl,name in [('atoms','atoms.parquet'),('games','games.parquet')]:
        con.execute(f"COPY {tbl} TO ? (FORMAT PARQUET,COMPRESSION ZSTD)",[str(out/name)])
    con.execute("COPY (SELECT seq,game_id,period,rem,event_type,description,da,dh,akey,hkey,valid FROM ledger WHERE (da<>0 or dh<>0) AND (not valid OR seconds=0)) TO ? (HEADER,DELIMITER ',')",[str(out/'zero_clock_scoring_audit.csv')])
    def one(q):
        c=con.execute(q);return dict(zip([x[0] for x in c.description],c.fetchone()))
    summary=one('''SELECT count(*) games,count(*) filter(where accepted) retained_games,sum(expected_seconds)/60 all_clock_minutes,
    sum(expected_seconds) filter(where accepted)/60 retained_clock_minutes,
    count(*) filter(where clock_backwards>0) clock_games,count(*) filter(where ambiguous_scoring>0) ambiguous_score_games,
    count(*) filter(where ledger_a<>final_a or ledger_h<>final_h or made_points<>final_a+final_h) score_reconciliation_failures FROM games''')
    summary.update(one('''SELECT count(*) events,count(*) filter(where da<>0 or dh<>0) scoring_events,
    count(*) filter(where not valid and (da<>0 or dh<>0)) ambiguous_score_events,
    sum(da+dh) filter(where not valid) ambiguous_points FROM ledger'''))
    summary.update(one('''SELECT sum(seconds)/60/2 retained_atom_clock_minutes,sum(seconds)/60*5 expected_player_minutes,
    sum(pf) points_for,sum(pa) points_against FROM atoms'''))
    # A stronger artifact-level conservation check is also part of automated tests.
    summary.update(season=season,provisional=True,source_sha256=hashlib.sha256(src.read_bytes()).hexdigest())
    if season==DEFAULT_SEASON:
        summary.update(old_retained_games=1027,old_clock_minutes=49486.0)
        summary['recovered_games']=summary['retained_games']-1027;summary['recovered_clock_minutes']=summary['retained_clock_minutes']-49486
    (out/'validation.json').write_text(json.dumps(summary,indent=2,default=str),encoding='utf-8')
    # Keep a compact event sample for explicit possession and leverage evaluation.
    con.execute("COPY (SELECT * FROM ledger) TO ? (FORMAT PARQUET,COMPRESSION ZSTD)",[str(out/'events.parquet')])
    print(json.dumps(summary,indent=2));return summary

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--season',default=DEFAULT_SEASON);a=p.parse_args();build(a.season)
