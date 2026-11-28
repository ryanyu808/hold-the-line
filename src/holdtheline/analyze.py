import argparse,json
import numpy as np,pandas as pd
from .config import ROOT,DEFAULT_SEASON
from .evidence import load_catalog,get_atoms,summarize,prepare,lineup_details,opponent_details

def run(season=DEFAULT_SEASON):
    out=ROOT/'data'/'processed'/season;cat=load_catalog(season);cat.to_csv(out/'catalog.csv',index=False)
    choices=cat.drop_duplicates('team')[['team','anchor']].to_records(index=False).tolist()
    if ('SAS',"De'Aaron Fox") not in choices:choices.append(('SAS',"De'Aaron Fox"))
    results=[];screens=[]
    for team,anchor in choices:
        a=get_atoms(team,anchor,season);s=summarize(a,reps=500)
        # Grouping support comparisons use exposure only, never performance ranking.
        x=prepare(a);units=x[x.seconds>0].groupby('lineup').agg(minutes=('minutes','sum'),games=('game_id','nunique'))
        exact=int(((units.minutes>=100)&(units.games>=15)).sum())
        reserves={p for l,z in zip(x.lineup,x.starters) for p in set(l.split('|'))-set(z.split('|'))}
        supported_reserves=0
        for p in reserves:
            on=x[[p in l.split('|') and p not in z.split('|') for l,z in zip(x.lineup,x.starters)]];off=x.drop(on.index)
            if min(on.minutes.sum(),off.minutes.sum())>=100 and min(on[on.seconds>0].game_id.nunique(),off[off.seconds>0].game_id.nunique())>=15:supported_reserves+=1
        eligible=[r for r in s['families'] if r['minutes']>=100 and r['games']>=15]
        score=min([r['minutes']*r['coverage'] for r in eligible],default=0) if len(eligible)>=2 else 0
        results.append(dict(team=team,anchor=anchor,summary=s,selection_score=score))
        screens.append(dict(team=team,anchor=anchor,exact_units_100min_15games=exact,continuity_families_100min_15games=len(eligible),reserve_present_comparisons_100min_15games=supported_reserves,anchor_off_minutes=float(x.minutes.sum()),games=x.game_id.nunique()))
        print(team,anchor,round(x.minutes.sum(),1),'min',len(eligible),'families',round(score,1),'comparable min',flush=True)
    # Primary demo was retained from Phase 2 before new performance estimates.
    demo=next(r for r in results if r['team']=='SAS' and r['anchor']=="De'Aaron Fox")
    a=get_atoms('SAS',"De'Aaron Fox",season);demo['summary']=summarize(a,reps=2500)
    demo['lineups']={str(f):lineup_details(a,f).to_dict('records') for f in [1,2,3]}
    demo['opponents']={str(f):opponent_details(a,f).to_dict('records') for f in [1,2,3]}
    for name,obj in [('grouping_support.json',screens),('anchor_summaries.json',results),('demo.json',demo)]:
        (out/name).write_text(json.dumps(obj,indent=2,default=str),encoding='utf-8')
    print('DEMO',json.dumps(demo['summary'],indent=2),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--season',default=DEFAULT_SEASON);run(p.parse_args().season)
