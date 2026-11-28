"""Conservative candidate possession endings for feasibility auditing only."""
def candidate_possessions(records):
    endings=[];pending=None;current_period=None;andones=set()
    for r in records:
        typ=(str(r.get('type') or '')+' '+str(r.get('description') or '')).lower()
        if r['event_type']=='free throw' and r.get('outof')==1 and 'technical' not in typ:
            andones.add((r['period'],r['rem'],r['team']))
    for r in records:
        if current_period!=r['period']:
            pending=None;current_period=r['period']
        event=r['event_type'];team=r.get('team');typ=(str(r.get('type') or '')+' '+str(r.get('description') or '')).lower();reason=str(r.get('reason') or '').lower()
        opponent=r['home_team'] if team==r['away_team'] else r['away_team']
        end=None;cause=None
        if event in ['shot','turnover'] and team:pending=team
        if event=='turnover':end=team;cause='turnover'
        elif event=='shot' and r.get('result')=='made' and (r['period'],r['rem'],team) not in andones:end=team;cause='made field goal'
        elif event=='rebound' and 'defensive' in typ and 'dead' not in typ:end=opponent;cause='defensive rebound'
        elif event=='free throw':
            special=any(x in typ+' '+reason for x in ['technical','flagrant','clear path','away from play','transition take','defensive 3'])
            if not special:
                pending=team
                if r.get('num')==r.get('outof') and r.get('result')=='made':end=team;cause='final free throw'
        elif event=='jump ball':
            new=r.get('team_possession')
            if pending and new in [r['away_team'],r['home_team']] and new!=pending:end=pending;cause='jump-ball change'
        elif event=='end of period' and pending:end=pending;cause='period expiry'
        if end:
            endings.append(dict(seq=r['seq'],period=r['period'],team=end,cause=cause));pending=None
    return endings
