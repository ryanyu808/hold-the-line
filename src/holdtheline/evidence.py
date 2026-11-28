"""Descriptive standardization and uncertainty clustered on whole games."""
import json,hashlib
from pathlib import Path
import duckdb,numpy as np,pandas as pd
from .config import ROOT,DEFAULT_SEASON,FAMILIES,MIN_MINUTES,MIN_GAMES

def load_catalog(season=DEFAULT_SEASON,root=ROOT):
    path=root/'data'/'processed'/season/'atoms.parquet'
    c=duckdb.connect()
    return c.execute('''SELECT team,p anchor,count(distinct game_id) starts,sum(seconds) filter(where list_contains(string_split(lineup,'|'),p))/60 starter_minutes FROM read_parquet(?),unnest(string_split(starters,'|')) u(p)
    WHERE kind='time' and contains(lower(data_set),'regular') GROUP BY 1,2 ORDER BY team,starter_minutes DESC,p''',[str(path)]).fetchdf()

def get_atoms(team,anchor,season=DEFAULT_SEASON,root=ROOT):
    c=duckdb.connect();path=root/'data'/'processed'/season/'atoms.parquet'
    return c.execute('''SELECT * FROM read_parquet(?) WHERE team=? and list_contains(string_split(starters,'|'),?) and NOT list_contains(string_split(lineup,'|'),?) and contains(lower(data_set),'regular') ORDER BY game_date,game_id,seq,kind''',[str(path),team,anchor,anchor]).fetchdf()

def select_atoms(a,period='All periods',margin='All margins',opponent='All opponents',date_start=None,date_end=None):
    mask=np.ones(len(a),dtype=bool)
    if period!='All periods':mask &= a.period.ge(5) if period=='Overtime' else a.period.eq(int(period[-1]))
    if margin!='All margins':
        b=a.margin.abs();mask &= {'Within 5':b.le(5),'6–10':b.between(6,10),'11–20':b.between(11,20),'21+':b.ge(21)}[margin]
    if opponent!='All opponents':mask &= a.opponent_team.eq(opponent)
    if date_start is not None:mask &= pd.to_datetime(a.game_date).ge(pd.Timestamp(date_start))
    if date_end is not None:mask &= pd.to_datetime(a.game_date).le(pd.Timestamp(date_end))
    return a.loc[mask].copy()

def prepare(a):
    a=a.copy();a['family']=a.bench.clip(upper=3).astype(int)
    a['cell']=pd.Series(np.where(a.period<=2,'H1',np.where(a.period<=4,'H2','OT')),index=a.index)+'_'+pd.Series(np.where(a.margin.abs()<=10,'close','wide'),index=a.index)+'_'+a.home.astype(str)
    a['minutes']=a.seconds/60;a['net']=a.pf-a.pa
    return a

def summarize(a,reps=800,min_minutes=MIN_MINUTES,min_games=MIN_GAMES,seed=20261127):
    if len(a)==0:return dict(status='Insufficient evidence',families=[],common_cells=[],note='No observed deployments match these filters.')
    a=prepare(a);tot=a.groupby('family').agg(minutes=('minutes','sum'),games=('game_id','nunique'),pf=('pf','sum'),pa=('pa','sum'))
    tot['games']=a[a.seconds>0].groupby('family').game_id.nunique().reindex(tot.index,fill_value=0)
    tot=tot[tot.minutes>0];eligible=list(tot[(tot.minutes>=min_minutes)&(tot.games>=min_games)].index)
    gc=a.groupby(['game_id','family','cell'],observed=True)[['minutes','pf','pa']].sum().reset_index()
    cells=[]
    if len(eligible)>=2:
        for f in eligible:
            z=gc[(gc.family==f)&gc.minutes.gt(0)].groupby('cell').agg(minutes=('minutes','sum'),games=('game_id','nunique'))
            valid=set(z[(z.minutes>=5)&(z.games>=3)].index)
            cells=list(valid) if not cells and f==eligible[0] else list(set(cells)&valid)
    cells=sorted(cells);gs=sorted(a.game_id.unique());families=list(tot.index);shape=(len(gs),len(families),max(1,len(cells)))
    M=np.zeros(shape);P=M.copy();D=M.copy();gi={v:i for i,v in enumerate(gs)};fi={v:i for i,v in enumerate(families)};ci={v:i for i,v in enumerate(cells)}
    for r in gc.itertuples():
        if r.cell in ci and r.family in fi:
            ix=(gi[r.game_id],fi[r.family],ci[r.cell]);M[ix]=r.minutes;P[ix]=r.pf;D[ix]=r.pa
    ixeligible=[fi[x] for x in eligible]
    weights=M[:,ixeligible].sum(axis=(0,1)) if cells else np.array([])
    if weights.size and weights.sum()>0:weights/=weights.sum()
    rng=np.random.default_rng(seed);boot=rng.multinomial(len(gs),np.ones(len(gs))/len(gs),size=reps)
    draws=np.full((reps,len(families)),np.nan);rows=[]
    for f in families:
        z=a[a.family==f];r=tot.loc[f];game_min=z.groupby('game_id').minutes.sum();coverage=M[:,fi[f],:].sum()/r.minutes if cells else 0
        rate=None;lo=None;hi=None;valid_reps=0
        if f in eligible and cells:
            den=M[:,fi[f]].sum(axis=0);pf=P[:,fi[f]].sum(axis=0);pa=D[:,fi[f]].sum(axis=0)
            rate=float(4*np.sum(weights*(pf-pa)/den))
            bm=boot@M[:,fi[f]];bn=boot@(P[:,fi[f]]-D[:,fi[f]])
            ok=(bm>0).all(axis=1);draws[ok,fi[f]]=4*((bn[ok]/bm[ok])*weights).sum(axis=1);valid_reps=int(ok.sum())
            if valid_reps>=.8*reps:lo,hi=map(float,np.nanquantile(draws[:,fi[f]],[.025,.975]))
        status='Limited sample'
        if f in eligible:
            status='Limited comparable context' if coverage<.5 or lo is None else ('Positive historical net' if lo>0 else 'Negative historical net' if hi<0 else 'Interval crosses zero')
        rows.append(dict(family=int(f),label=FAMILIES[f],minutes=float(r.minutes),games=int(r.games),effective_games=float(game_min.sum()**2/(game_min**2).sum()),raw_net4=float(4*(r.pf-r.pa)/r.minutes),offense4=float(4*r.pf/r.minutes),defense4=float(4*r.pa/r.minutes),estimate=rate,lo=lo,hi=hi,coverage=float(coverage),valid_bootstraps=valid_reps,status=status))
    comparisons=[]
    for i,f in enumerate(eligible):
        for h in eligible[i+1:]:
            d=draws[:,fi[h]]-draws[:,fi[f]];valid=np.isfinite(d)
            if valid.sum()>=.8*reps:
                lo,hi=np.quantile(d[valid],[.025,.975]);point=next(r['estimate'] for r in rows if r['family']==h)-next(r['estimate'] for r in rows if r['family']==f);comparisons.append(dict(first=int(f),second=int(h),difference=float(point),lo=float(lo),hi=float(hi),direction_resolved=bool(lo>0 or hi<0)))
    return dict(status='Observed historical evidence',families=rows,common_cells=cells,games=len(gs),minutes=float(a.minutes.sum()),comparisons=comparisons,note='Game bootstrap; shared half/margin/home contexts. Historical association, with changing teammates and opponents. Clock rates remain pace sensitive.')

def lineup_details(a,family,limit=5):
    a=prepare(a);a=a[a.family.eq(family)]
    x=a.groupby('lineup').agg(minutes=('minutes','sum'),games=('game_id','nunique'),pf=('pf','sum'),pa=('pa','sum')).reset_index()
    x['games']=x.lineup.map(a[a.seconds.gt(0)].groupby('lineup').game_id.nunique()).fillna(0).astype(int)
    x=x[x.minutes>0].sort_values(['minutes','lineup'],ascending=[False,True]).head(limit)
    x['net4']=4*(x.pf-x.pa)/x.minutes
    return x

def opponent_details(a,family,limit=3):
    a=prepare(a);a=a[a.family.eq(family)]
    x=a.groupby('opponent').agg(minutes=('minutes','sum'),games=('game_id','nunique'))
    x['games']=a[a.seconds.gt(0)].groupby('opponent').game_id.nunique().reindex(x.index,fill_value=0)
    return x.query('minutes>0').sort_values('minutes',ascending=False).head(limit).reset_index()

def reserve_details(a,family,lineup):
    a=prepare(a);a=a[a.family.eq(family)&a.lineup.eq(lineup)&a.seconds.gt(0)].copy()
    a['reserves']=[' | '.join(sorted(set(l.split('|'))-set(s.split('|')))) for l,s in zip(a.lineup,a.starters)]
    return a.groupby('reserves').minutes.sum().sort_values(ascending=False)
