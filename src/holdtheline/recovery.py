"""Fixed Phase-2 scenarios; revised separate-ledger raw sensitivity, no reselection."""
import argparse,json
from pathlib import Path
import numpy as np,pandas as pd,duckdb
from .config import ROOT,DEFAULT_SEASON

def run(frozen_scenarios,old_games):
    out=ROOT/'data'/'processed'/DEFAULT_SEASON
    scenarios=json.loads(Path(frozen_scenarios).read_text())
    old=pd.read_csv(old_games,dtype={'game_id':str});games=pd.read_parquet(out/'games.parquet')
    oldids=set(old.loc[old.accepted,'game_id']);games['previously_retained']=games.game_id.isin(oldids)
    composition=games.groupby('data_set').agg(source_games=('game_id','size'),previous_games=('previously_retained','sum'),revised_games=('accepted','sum')).reset_index().to_dict('records')
    c=duckdb.connect();a=c.execute("SELECT * FROM read_parquet(?) WHERE contains(lower(data_set),'regular')",[str(out/'atoms.parquet')]).fetchdf()
    results=[]
    for r in scenarios:
        x=a[a.team.eq(r['team'])&a.lineup.isin(r['options'])&pd.to_datetime(a.game_date).between(r['first'],r['last'])].copy()
        if r['kind']=='A':x=x[[r['key'] in s.split('|') and r['key'] not in l.split('|') for s,l in zip(x.starters,x.lineup)]]
        else:x=x[[next(iter(set(l.split('|'))-set(r['key'].split('|')))) not in s.split('|') for s,l in zip(x.starters,x.lineup)]]
        x['option']=x.lineup.map({r['options'][0]:0,r['options'][1]:1});x['minutes']=x.seconds/60;x['net']=x.pf-x.pa
        g=x.groupby(['game_id','option'])[['minutes','net']].sum().unstack(fill_value=0).reindex(columns=pd.MultiIndex.from_product([['minutes','net'],[0,1]]),fill_value=0)
        m=g['minutes'].to_numpy();n=g['net'].to_numpy();point=4*np.diff(n.sum(0)/m.sum(0))[0]
        rng=np.random.default_rng(20261127);b=rng.multinomial(len(g),np.ones(len(g))/len(g),size=2500);bm=b@m;bn=b@n;ok=(bm>0).all(1);draw=4*np.diff(bn[ok]/bm[ok],axis=1)[:,0]
        lo,hi=np.quantile(draw,[.025,.975])
        results.append(dict(kind=r['kind'],team=r['team'],key=r['key'],options=r['options'],date_range=[r['first'],r['last']],previous_minutes=r['minutes'],revised_minutes=m.sum(0).tolist(),previous_games=r['games'],revised_games=(m>0).sum(0).tolist(),previous_raw_difference=r['raw']['estimate'],previous_raw_ci=r['raw']['ci95'],revised_raw_difference=float(point),revised_raw_ci=[float(lo),float(hi)],direction_resolved=bool(lo>0 or hi<0)))
    output=dict(composition=composition,fixed_scenarios=results,interpretation='Same selected units/date ranges and game-specific roles; raw rates from revised separate ledgers. Not a rerun of the pilot contextual regression; no new selection.')
    (out/'recovery_comparisons.json').write_text(json.dumps(output,indent=2,default=int));print(json.dumps(output,indent=2,default=int))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('frozen_scenarios');p.add_argument('old_games');args=p.parse_args();run(args.frozen_scenarios,args.old_games)
