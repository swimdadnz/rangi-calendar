#!/usr/bin/env python3
"""Published tournament statistics for all 80 fixture numbers.

Pool positions are determined ONLY from the original 40 pool results and
organiser-confirmed placings; crossover results update overall team quality,
attack, defence and strength-of-schedule comparisons without rewriting pools.

Cross-pool statistics include only matches with a published score AND verified
light/dark opponents, inferred from the official bracket or explicitly supplied.
Unresolved matches are reported rather than silently assigned to a team.

This model is judgement-anchored: no pool cross-comparison is identifiable from
pool-only results. Year 13 turnover and limited matches are material risks.
"""
from __future__ import annotations
import csv, math
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
import fixture_and_ratings as F

NAME_OVERRIDE='Melbourne High School'


def read_matches(path,require_complete=False,known=None):
    known=known or {}
    rows=[];unresolved=[];seen=set();pool_results=0
    with open(path,encoding='utf-8-sig',newline='') as fi:
        reader=csv.DictReader(fi)
        need={'game','light_score','dark_score','light_team','dark_team'}
        if not need.issubset(set(reader.fieldnames or [])):
            raise ValueError('Results CSV requires game,light_score,dark_score,light_team,dark_team')
        for line,r in enumerate(reader,2):
            if not r.get('game'):continue
            g=int(r['game'])
            if not 1<=g<=80:raise ValueError(f'Game {g} outside fixture range 1..80')
            if g in seen:raise ValueError(f'Duplicate game {g} on line {line}')
            seen.add(g)
            a=str(r.get('light_score') or '').strip()
            b=str(r.get('dark_score') or '').strip()
            if not a and not b:continue
            if not a or not b:raise ValueError(f'Game {g} has an incomplete score')
            ls,ds=int(a),int(b)
            if min(ls,ds)<0:raise ValueError(f'Game {g} has negative scores')
            fixture=F.M[g-1]
            if g<=40:
                light,dark=fixture['a'],fixture['b']
                if r.get('light_team') and r['light_team'].strip()!=light:
                    raise ValueError(f'G{g}: incorrect pool light caps')
                if r.get('dark_team') and r['dark_team'].strip()!=dark:
                    raise ValueError(f'G{g}: incorrect pool dark caps')
                pool_results+=1
            else:
                pairing=known.get(g) or known.get(str(g)) or {}
                light=pairing.get('light') or str(r.get('light_team') or '').strip()
                dark=pairing.get('dark') or str(r.get('dark_team') or '').strip()
                if not light or not dark:
                    unresolved.append(g)
                    continue
                if r.get('light_team') and r['light_team'].strip()!=light:
                    raise ValueError(f'G{g}: light cap identity disagrees with established bracket')
                if r.get('dark_team') and r['dark_team'].strip()!=dark:
                    raise ValueError(f'G{g}: dark cap identity disagrees with established bracket')
                if light not in F.IDX or dark not in F.IDX or light==dark:
                    raise ValueError(f'G{g}: invalid published team identities')
            rows.append({'game':g,'pool':fixture['stage'][-1] if g<=40 else '',
                'phase':'Pool' if g<=40 else 'Playoff','stage':fixture['stage'],
                'light':light,'dark':dark,'light_score':ls,'dark_score':ds,
                'perth_date':fixture['date'],'perth_time':fixture['perth'],'venue':fixture['venue']})
    rows.sort(key=lambda m:m['game'])
    if require_complete and pool_results!=40:
        raise ValueError(f'Only {pool_results} of 40 pool results are recorded')
    return rows,unresolved


def poisson_fit(rows,prior_strength=1,cap=18):
    """Capped-observation two-way Poisson attack/defence fit, ridge-anchored
    to tournament pre-ratings; both pool and playoff matches enter equally.
    Raw descriptive goals remain uncapped.
    """
    n=len(F.NAMES);idx=F.IDX
    mu=np.log(max(1.0,np.mean([v for r in rows for v in (r['light_score'],r['dark_score'])])))
    prior_lat=np.array([F.T[i][2] for i in range(n)],float)
    prior_sd=np.array([F.T[i][3] for i in range(n)],float)
    a0=.135*prior_lat;d0=.135*prior_lat
    sd=(.255+.105*prior_sd)/np.sqrt(prior_strength)
    precision=1/sd**2
    attackers=[];defenders=[];goals=[]
    for r in rows:
        i,j=idx[r['light']],idx[r['dark']]
        attackers.extend([i,j]);defenders.extend([j,i]);goals.extend([min(cap,r['light_score']),min(cap,r['dark_score'])])
    i=np.array(attackers,int);j=np.array(defenders,int);y=np.array(goals,float)
    def loss_grad(par):
        atk=par[:n];defence=par[n:]
        eta=np.clip(mu+atk[i]-defence[j],-5,7)
        ex=np.exp(eta)
        residual=ex-y
        da=atk-a0;dd=defence-d0
        loss=float(np.sum(ex-y*eta)+.5*np.sum(precision*(da*da+dd*dd)))
        ga=np.bincount(i,weights=residual,minlength=n)+precision*da
        gd=-np.bincount(j,weights=residual,minlength=n)+precision*dd
        return loss,np.r_[ga,gd]
    opt=minimize(loss_grad,np.r_[a0,d0],method='L-BFGS-B',jac=True,options={'maxiter':1000,'ftol':1e-11})
    if not opt.success and np.linalg.norm(opt.jac)>1e-4:
        raise RuntimeError(f'Attack/defence model failed: {opt.message}')
    atk=opt.x[:n];defence=opt.x[n:]
    base_a=np.mean(atk);base_d=np.mean(defence)
    benchmark_gf=np.exp(mu+atk-base_d)
    benchmark_ga=np.exp(mu+base_a-defence)
    return {nm:{'attack_log':float(atk[idx[nm]]),
                'defence_log':float(defence[idx[nm]]),
                'adjusted_gf':float(benchmark_gf[idx[nm]]),
                'adjusted_ga':float(benchmark_ga[idx[nm]]),
                'adj_net':float(benchmark_gf[idx[nm]]-benchmark_ga[idx[nm]]),
                'attack_index':float(100*np.exp(atk[idx[nm]]-base_a)),
                'defence_index':float(100*np.exp(defence[idx[nm]]-base_d))} for nm in F.NAMES}


def build_statistics(path,full_only=False,known=None,official=None):
    rows,unresolved=read_matches(path,require_complete=full_only,known=known)
    teams={nm:{'school':nm,'group':next((g for g in 'ABCD' if nm in F.G[g]),''),
       'played':0,'wins':0,'draws':0,'losses':0,'gf':0,'ga':0,
       'pool_played':0,'pool_wins':0,'pool_draws':0,'pool_losses':0,'pool_gf':0,'pool_ga':0,
       'playoff_played':0,'playoff_wins':0,'playoff_draws':0,'playoff_losses':0,'playoff_gf':0,'playoff_ga':0,
       'margins':[],'opponents':[],'result_games':[]} for nm in F.NAMES}
    pool_rows=[r for r in rows if r['phase']=='Pool']
    post_rows=[r for r in rows if r['phase']=='Playoff']
    for r in rows:
        for nm,opp,gf,ga in [(r['light'],r['dark'],r['light_score'],r['dark_score']),
                              (r['dark'],r['light'],r['dark_score'],r['light_score'])]:
            v=teams[nm];prefix='pool_' if r['phase']=='Pool' else 'playoff_'
            for key in ('played','gf','ga'):
                inc=1 if key=='played' else gf if key=='gf' else ga
                v[key]+=inc;v[prefix+key]+=inc
            suffix='wins' if gf>ga else 'draws' if gf==ga else 'losses'
            v[suffix]+=1;v[prefix+suffix]+=1
            v['margins'].append(gf-ga);v['opponents'].append(opp);v['result_games'].append(r['game'])
    if rows:
        fit=poisson_fit(rows)
        weaker=poisson_fit(rows,prior_strength=.5)
        stronger=poisson_fit(rows,prior_strength=2.0)
    else:
        null={'adjusted_gf':None,'adjusted_ga':None,'adj_net':None,'attack_index':None,'defence_index':None}
        fit={nm:dict(null) for nm in F.NAMES};weaker={};stronger={}
    out=[]
    for nm in F.NAMES:
        t=teams[nm];played=t['played'];gf=t['gf'];ga=t['ga'];m=t['margins']
        t.update(points=3*t['wins']+2*t['draws']+t['losses'],
          pool_points=3*t['pool_wins']+2*t['pool_draws']+t['pool_losses'],
          pool_gd=t['pool_gf']-t['pool_ga'],
          goal_difference=gf-ga,
          gf_per_game=gf/played if played else None,
          ga_per_game=ga/played if played else None,
          gd_per_game=(gf-ga)/played if played else None,
          goal_share=gf/(gf+ga) if gf+ga else None,
          win_pct=(t['wins']+.5*t['draws'])/played if played else None,
          consistency_sd=float(np.std(m)) if m else None,
          capped_margin_per_game=float(np.mean(np.clip(m,-10,10))) if played else None,
          scored_10_plus=sum((r['light_score'] if r['light']==nm else r['dark_score'])>=10
                              for r in rows if nm in (r['light'],r['dark'])),
          is_melbourne=nm==NAME_OVERRIDE,
          eligibility=('User-reported: classified fifth in Group C' if nm==NAME_OVERRIDE else 'No override'),
          **fit[nm])
        t['prior_mu']=float(F.T[F.IDX[nm]][2]);t['prior_sd']=float(F.T[F.IDX[nm]][3])
        t['adjusted_sensitivity_range']=[min(weaker[nm]['adj_net'],stronger[nm]['adj_net']),
                                         max(weaker[nm]['adj_net'],stronger[nm]['adj_net'])] if rows else None
        # Repeated opponents count for every actual match (including crossovers).
        t['strength_of_schedule']=float(np.mean([fit[opp]['adj_net'] for opp in t['opponents']])) if played else None
        out.append(t)
    # Pool standings MUST NOT change after playoff results.
    for g in 'ABCD':
        gt=[t for t in out if t['group']==g]
        ranked=sorted(gt,key=lambda t:(-t['pool_points'],-t['pool_gd'],-t['pool_gf'],t['school']))
        for k,t in enumerate(ranked,1):t['sporting_position']=k
        classified=[t for t in ranked if not t['is_melbourne']]+[t for t in ranked if t['is_melbourne']]
        for k,t in enumerate(classified,1):t['classified_position']=k
        for rank,school in (official or {}).get(g,{}).items():
            for t in gt:
                if t['school']==school:t['classified_position']=rank
    for k,t in enumerate(sorted(out,key=lambda t:(t['adj_net'] if t['adj_net'] is not None else -999),reverse=True),1):
        t['adjusted_rank']=k
    for k,t in enumerate(sorted(out,key=lambda t:(t['gd_per_game'] if t['gd_per_game'] is not None else -999),reverse=True),1):
        t['raw_gd_rank']=k
    return {
       'method':'All published pool and playoff scores with known teams. Regularised two-way Poisson attack/defence, capped goal observations 18, pre-tournament priors; SOS = mean current adjusted rating of opponents.',
       'asof':max((r['perth_date'] for r in rows),default=None),
       'game_count':len(rows),'pool_game_count':len(pool_rows),'playoff_game_count':len(post_rows),
       'unresolved_game_count':len(unresolved),'unresolved_games':unresolved,
       'goal_total':sum(r['light_score']+r['dark_score'] for r in rows),
       'pool_games_expected':40,'team_count':len(out),
       'administrative_override':{'school':NAME_OVERRIDE,'group':'C','classification':5,'basis':'User-reported; reason unverified'},
       'all_pool_matches_complete':len(pool_rows)==40,
       'teams':out,'matches':rows
    }

if __name__=='__main__':
    import sys
    path=Path(sys.argv[1]) if len(sys.argv)>1 else Path('results.csv')
    st=build_statistics(path)
    print('Total scored fixtures',st['game_count'],'Pool',st['pool_game_count'],
          'Playoff',st['playoff_game_count'],'Unresolved',st['unresolved_games'])
    for t in sorted(st['teams'],key=lambda x:x['adjusted_rank']):
        print('%2d %-32s %2d matches adj %+6.2f SOS %+6.2f'%(
              t['adjusted_rank'],t['school']+('*' if t['is_melbourne'] else ''),
              t['played'],t['adj_net'] or 0,t['strength_of_schedule'] or 0))
