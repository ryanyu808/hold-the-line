import json
import numpy as np,pandas as pd
from .config import ROOT,DEFAULT_SEASON
from .evidence import get_atoms,summarize,select_atoms

def run(season=DEFAULT_SEASON):
    a=get_atoms('SAS',"De'Aaron Fox",season);dates=pd.to_datetime(a.game_date);mid=sorted(dates.unique())[len(dates.unique())//2]
    subsets={'All':a,'Earlier dates':a[dates<mid],'Later dates':a[dates>=mid],'Home':a[a.home.eq(1)],'Away':a[a.home.eq(0)],'Within 10 points':a[a.margin.abs().le(10)],'Wider margins':a[a.margin.abs().gt(10)]}
    out=[]
    for label,x in subsets.items():
        s=summarize(x,reps=1000,min_minutes=50,min_games=10);pair=next((r for r in s['comparisons'] if r['first']==2 and r['second']==3),None)
        out.append(dict(subset=label,minutes=s.get('minutes'),games=s.get('games'),comparison_heavy_minus_two_reserves=pair,families=s['families']))
    estimates=[]
    for gid in sorted(a.game_id.unique()):
        s=summarize(a[~a.game_id.eq(gid)],reps=1);v={r['family']:r['estimate'] for r in s['families']}
        if v.get(2) is not None and v.get(3) is not None:estimates.append(v[3]-v[2])
    result=dict(demo='SAS / Fox off',split_date=str(mid),subsets=out,leave_one_game_out_heavy_minus_two=[float(min(estimates)),float(max(estimates))],loo_games=len(estimates),interpretation='Sensitivity analyses, not independent replications. Subset screens relaxed to 50 min/10 games and shown explicitly; main screen remains 100 min/15 games.')
    (ROOT/'data'/'processed'/season/'robustness.json').write_text(json.dumps(result,indent=2,default=str));print(json.dumps({k:v for k,v in result.items() if k!='subsets'},indent=2));print([(r['subset'],r['comparison_heavy_minus_two_reserves']) for r in out])

if __name__=='__main__':run()
