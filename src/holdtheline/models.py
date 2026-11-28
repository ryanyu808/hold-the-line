"""Game-separated WP calibration and explicit possession-parser feasibility audit."""
import argparse,json
import numpy as np,pandas as pd,duckdb
from sklearn.linear_model import LogisticRegression,Ridge
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import brier_score_loss,log_loss
from scipy import sparse
from .config import ROOT,DEFAULT_SEASON
from .basketball import candidate_possessions

def sigmoid(x):return 1/(1+np.exp(-np.clip(x,-35,35)))

def wp_features(margin,seconds):
    return np.asarray(margin)/np.sqrt(np.maximum(np.asarray(seconds),1)/60+1)

def model_sensitivity(margin,seconds,model):
    def p(m):
        raw=wp_features(m,seconds)*model['coefficient']+model['intercept']
        return sigmoid(raw*model['calibration_coefficient']+model['calibration_intercept'])
    return np.abs(p(np.asarray(margin)+2)-p(np.asarray(margin)-2))

def run(season=DEFAULT_SEASON):
    out=ROOT/'data'/'processed'/season;c=duckdb.connect()
    ev=str(out/'events.parquet')
    d=c.execute('''SELECT game_id,game_date,period,rem,t,home_score-away_score margin,final_h>final_a win FROM
    (SELECT e.*,g.final_a,g.final_h FROM read_parquet(?) e JOIN read_parquet(?) g USING(game_id) WHERE e.accepted AND e.valid AND contains(lower(e.data_set),'regular') AND e.t<2880 AND e.rem>0
    QUALIFY row_number() over(partition by game_id,floor(t/60) order by seq desc)=1)''',[ev,str(out/'games.parquet')]).fetchdf()
    d=d.sort_values(['game_date','game_id','t']).reset_index(drop=True)
    dates=sorted(d.game_date.unique());cut1=dates[int(.65*len(dates))];cut2=dates[int(.8*len(dates))]
    train=d.game_date<cut1;val=(d.game_date>=cut1)&(d.game_date<cut2);test=d.game_date>=cut2
    # All rows of a game remain in exactly one chronological date block.
    sets=[set(d.loc[m,'game_id']) for m in [train,val,test]];assert not(sets[0]&sets[1] or sets[1]&sets[2] or sets[0]&sets[2])
    w=(1/d.groupby('game_id').game_id.transform('size')).to_numpy().copy();w*=len(d)/w.sum()
    left=(2880-d.t).to_numpy();base=wp_features(d.margin,left).reshape(-1,1);y=d.win.astype(int).to_numpy()
    lr=LogisticRegression(C=1000,max_iter=1000).fit(base[train],y[train],sample_weight=w[train])
    raw=lr.decision_function(base);cal=LogisticRegression(C=1000).fit(raw[val,None],y[val],sample_weight=w[val])
    baseline=cal.predict_proba(raw[test,None])[:,1]
    X=np.column_stack([d.margin,left/60,d.period]);advanced=HistGradientBoostingClassifier(max_iter=100,max_leaf_nodes=7,min_samples_leaf=150,l2_regularization=10,random_state=27).fit(X[train],y[train],sample_weight=w[train])
    ar=np.log(np.clip(advanced.predict_proba(X)[:,1],1e-6,1-1e-6)/np.clip(advanced.predict_proba(X)[:,0],1e-6,1-1e-6))
    ac=LogisticRegression(C=1000).fit(ar[val,None],y[val],sample_weight=w[val]);ap=ac.predict_proba(ar[test,None])[:,1]
    def metrics(pred):
        bins=np.clip((pred*10).astype(int),0,9);binsout=[];ece=0
        for k in range(10):
            z=bins==k
            if not z.any():continue
            pp=float(np.average(pred[z],weights=w[test][z]));actual=float(np.average(y[test][z],weights=w[test][z]));share=w[test][z].sum()/w[test].sum();ece+=share*abs(pp-actual)
            binsout.append(dict(bin=k,predicted=pp,observed=actual,snapshots=int(z.sum())))
        return dict(brier=float(brier_score_loss(y[test],pred,sample_weight=w[test])),log_loss=float(log_loss(y[test],pred,sample_weight=w[test])),ece=float(ece),calibration_bins=binsout)
    bm,am=metrics(baseline),metrics(ap)
    chosen=dict(coefficient=float(lr.coef_[0,0]),intercept=float(lr.intercept_[0]),calibration_coefficient=float(cal.coef_[0,0]),calibration_intercept=float(cal.intercept_[0]))
    chosen['usable']=bm['ece']<=.05 and bm['brier']<.2
    chosen['train_sensitivity_q75']=float(np.quantile(model_sensitivity(d.margin[train],left[train],chosen),.75))
    # More complex WP is evaluated but not selected without an interpretable export.
    # Keep the baseline if adequate; save the comparison rather than advertise an accuracy gain.
    evidence=dict(scope=f'{season} Regular Season label only',train_games=len(sets[0]),calibration_games=len(sets[1]),test_games=len(sets[2]),date_cutoffs=[str(cut1),str(cut2)],baseline=bm,tree_candidate=am,selected='Calibrated score/time logistic baseline' if chosen['usable'] else 'Descriptive score/time contexts only',game_sets_disjoint=True,limitations='Calibration is internal to one provisional season. Swing sensitivity is a model response to +/-2 margin, not causal player win contribution.')
    (out/'wp_model.json').write_text(json.dumps(chosen,indent=2));(out/'model_validation.json').write_text(json.dumps(evidence,indent=2))
    d.assign(split=np.where(train,'train',np.where(val,'calibration','test'))).to_parquet(out/'wp_snapshots.parquet',index=False)
    print(json.dumps(evidence,indent=2),flush=True)
    possession_audit(c,ev,out)
    context_model_audit(c,out)

def possession_audit(c,events_path,out):
    d=c.execute('''SELECT game_id,seq,period,rem,event_type,type,description,reason,result,team,team_possession,num,outof,away_team,home_team FROM read_parquet(?) WHERE accepted ORDER BY game_id,seq''',[events_path]).fetchdf().astype(object).where(lambda z:z.notna(),None)
    vals=[]
    for gid,g in d.groupby('game_id',sort=False):
        ends=candidate_possessions(g.to_dict('records'));z=pd.DataFrame(ends);s=z.groupby('team').size();teams=[g.away_team.iloc[0],g.home_team.iloc[0]]
        vals.append(dict(game_id=gid,candidate_away=int(s.get(teams[0],0)),candidate_home=int(s.get(teams[1],0)),technical_fts=int((g.event_type.eq('free throw')&g.description.fillna('').str.contains('technical',case=False)).sum()),same_team_adjacent_endings=int(((z.team==z.team.shift())&(z.period==z.period.shift())).sum())))
    v=pd.DataFrame(vals);v.to_csv(out/'possession_diagnostic_games.csv',index=False)
    report=dict(status='NOT VALIDATED — not used in dashboard denominators',games=len(v),games_abs_team_count_difference_gt3=int(((v.candidate_away-v.candidate_home).abs()>3).sum()),same_team_adjacent_candidate_endings=int(v.same_team_adjacent_endings.sum()),technical_free_throws=int(v.technical_fts.sum()),implemented=['Made shots defer to same-clock potential and-one final free throw','Defensive rebounds terminate the opposing team possession','Technical and known retained-possession free throws do not terminate an ordinary possession','Turnovers, jump-ball changes and unfinished period endings tracked'],unresolved=['Some event sequences still violate expected possession alternation','Within-possession lineup changes need an explicit fractional attribution policy','Team/dead-ball rebounds and special free throws require deeper manual audit','No independent official possession totals supplied'],edge_case_games=v.sort_values(['technical_fts','same_team_adjacent_endings'],ascending=False).head(8).to_dict('records'))
    (out/'possession_validation.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2),flush=True)

def context_model_audit(c,out):
    # Family/game rates; no separate five-man coefficients. Opponent/teammate composition
    # enters as observed player exposure, with one shared game split for both sides.
    q=c.execute('''SELECT game_id,min(game_date) date,team,least(bench,3) family,sum(seconds)/60 AS minutes,sum(pf-pa) net,
    sum(seconds*margin)/nullif(sum(seconds),0) margin,sum(seconds*opponent_bench)/nullif(sum(seconds),0) opponent_bench,
    avg(home) home FROM read_parquet(?) WHERE contains(lower(data_set),'regular') GROUP BY game_id,team,least(bench,3) HAVING sum(seconds)>0''',[str(out/'atoms.parquet')]).fetchdf()
    q=q.sort_values(['date','game_id']);dates=sorted(q.date.unique());cut=dates[int(.75*len(dates))];tr=q.date<cut;te=~tr
    X=pd.get_dummies(q[['team','family']],columns=['team','family'],dtype=float);X['margin']=q.margin.clip(-25,25)/10;X['opponent_bench']=q.opponent_bench;X['home']=q.home
    y=q.net/q.minutes;w=q.minutes
    base=q[tr].groupby('team').apply(lambda z:z.net.sum()/z.minutes.sum(),include_groups=False).to_dict();bp=q.loc[te,'team'].map(base).fillna(0)
    fits=[]
    for alpha in [10,100,1000]:
        model=Ridge(alpha=alpha).fit(X[tr],y[tr],sample_weight=w[tr]);pred=model.predict(X[te]);fits.append(dict(penalty=alpha,weighted_rmse_per4=float(4*np.sqrt(np.average((y[te]-pred)**2,weights=w[te])))))
    report=dict(train_games=q[tr].game_id.nunique(),test_games=q[te].game_id.nunique(),game_sets_disjoint=not bool(set(q[tr].game_id)&set(q[te].game_id)),team_baseline_rmse_per4=float(4*np.sqrt(np.average((y[te]-bp)**2,weights=w[te]))),ridge_candidates=fits,selection='Common-context descriptive standardization, not a predictive player effect model',limitations='Ridge audit controls coarse unit family, team, opposing bench mix, margin and home. It does not isolate personnel talent or causal effects.')
    exposure=c.execute('''WITH p AS(SELECT game_id,team,least(bench,3) family,seconds,'own' side,unnest(string_split(lineup,'|')) player FROM read_parquet(?) WHERE kind='time' AND contains(lower(data_set),'regular')
    UNION ALL SELECT game_id,team,least(bench,3),seconds,'opponent',unnest(string_split(opponent,'|')) FROM read_parquet(?) WHERE kind='time' AND contains(lower(data_set),'regular'))
    SELECT game_id,team,family,side,player,sum(seconds) AS seconds FROM p GROUP BY 1,2,3,4,5''',[str(out/'atoms.parquet'),str(out/'atoms.parquet')]).fetchdf()
    key={(r.game_id,r.team,r.family):i for i,r in enumerate(q.itertuples())};columns={p:i for i,p in enumerate(sorted(set(zip(exposure.side,exposure.player))))}
    rr=[];cc=[];vv=[]
    mins=q.minutes.to_numpy()
    for r in exposure.itertuples():
        i=key.get((r.game_id,r.team,r.family))
        if i is not None:rr.append(i);cc.append(columns[(r.side,r.player)]);vv.append(r.seconds/(mins[i]*60))
    person=sparse.coo_matrix((vv,(rr,cc)),shape=(len(q),len(columns))).tocsr();full=sparse.hstack([sparse.csr_matrix(X.to_numpy()),person],format='csr')
    personfits=[]
    for alpha in [100,1000]:
        model=Ridge(alpha=alpha,solver='lsqr',tol=1e-7).fit(full[tr.to_numpy()],y[tr],sample_weight=w[tr]);pred=model.predict(full[te.to_numpy()]);personfits.append(dict(penalty=alpha,weighted_rmse_per4=float(4*np.sqrt(np.average((y[te]-pred)**2,weights=w[te])))))
    report['personnel_model_candidates']=personfits;report['personnel_features']=len(columns);report['personnel_definition']='Minute-share indicators for each actual teammate and opposing player within game/family; coefficients not interpreted as individual talent.'
    (out/'rotation_model_validation.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--season',default=DEFAULT_SEASON);run(p.parse_args().season)
