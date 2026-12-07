#!/usr/bin/env python3
"""Pool-stage statistical dashboard for 2026 Trans-Tasman water polo.
Data source: user supplied results.csv (40 pool games), actual 2026 draw fixtures.
Notes: Melbourne High School administrative fifth in Group C is a USER ASSERTION,
NOT a performance metric or an independently verified eligibility fact.
"""
from __future__ import annotations
import csv,json,math
from collections import defaultdict
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
import fixture_and_ratings as F

NAME_OVERRIDE='Melbourne High School'; SOURCE='User-uploaded complete pool results (5-6 December 2026)'


def read_matches(path,require_complete=False):
    rows=[];seen=set()
    with open(path,encoding='utf-8-sig',newline='') as fi:
        reader=csv.DictReader(fi)
        needed={'game','light_score','dark_score','light_team','dark_team'}
        if not needed.issubset(set(reader.fieldnames or [])):
            raise ValueError('Input CSV lacks required game/score/team columns')
        for line,row in enumerate(reader,2):
            if not row.get('game'):continue
            gm=int(row['game']);a=str(row['light_score'] or '').strip();b=str(row['dark_score'] or '').strip()
            if gm>40 or not a or not b: continue
            assert gm not in seen and 1<=gm<=40,(line,gm)
            seen.add(gm)
            fixture=F.M[gm-1]
            l=row['light_team'].strip() or fixture['a'];d=row['dark_team'].strip() or fixture['b']
            if (l,d)!=(fixture['a'],fixture['b']): raise ValueError(f'Game {gm} does not match official fixture: {(l,d)} vs {(fixture["a"],fixture["b"])}')
            sc,sd=int(a),int(b)
            if sc<0 or sd<0:raise ValueError('negative score')
            rows.append({'game':gm,'pool':fixture['stage'][-1],'light':l,'dark':d,'light_score':sc,'dark_score':sd,'perth_date':fixture['date'],'perth_time':fixture['perth'],'venue':fixture['venue']})
    rows.sort(key=lambda x:x['game'])
    if require_complete and len(rows)!=40:raise ValueError(f'Only {len(rows)} of 40 pool results are recorded')
    return rows

def poisson_fit(rows,prior_strength=1,cap=18):
    # Log attack and log defence-suppression, regularised toward pre-tournament
    # subjective team priors (which already reflect graduating Year 13 uncertainty).
    n=len(F.NAMES); idx=F.IDX
    mu=np.log(max(1.0,np.mean([v for r in rows for v in (r['light_score'],r['dark_score'])])))
    prior_lat=np.array([F.T[i][2] for i in range(n)],float)
    prior_sd=np.array([F.T[i][3] for i in range(n)],float)
    attack_prior=.135*prior_lat
    defence_prior=.135*prior_lat
    sd=(.255+.105*prior_sd)/np.sqrt(prior_strength)
    precision=1/sd**2
    i=[];j=[];y=[]
    for r in rows:
        ix=idx[r['light']];jx=idx[r['dark']]
        i.extend([ix,jx]);j.extend([jx,ix])
        y.extend([min(cap,r['light_score']),min(cap,r['dark_score'])])
    i=np.array(i,dtype=int);j=np.array(j,dtype=int);y=np.array(y,float)
    def loss_grad(par):
        atk=par[:n];df=par[n:]; eta=np.clip(mu+atk[i]-df[j],-5,7)
        ex=np.exp(eta);loss=np.sum(ex-y*eta)
        g_atk=np.bincount(i,weights=(ex-y),minlength=n)
        g_df=-np.bincount(j,weights=(ex-y),minlength=n)
        da=atk-attack_prior;dd=df-defence_prior
        loss+=.5*np.sum(precision*(da*da+dd*dd));g_atk+=precision*da;g_df+=precision*dd
        return loss,np.r_[g_atk,g_df]
    start=np.r_[attack_prior,defence_prior]
    opt=minimize(loss_grad,start,method='L-BFGS-B',jac=True,options={'maxiter':1000,'ftol':1e-11})
    if not opt.success and np.linalg.norm(opt.jac)>1e-4:raise RuntimeError(opt.message)
    a=opt.x[:n];d=opt.x[n:];base_a=np.mean(a);base_d=np.mean(d)
    gf=np.exp(mu+a-base_d);ga=np.exp(mu+base_a-d)
    rating=gf-ga
    # Attack index 100 is geometric-average output against a benchmark defence.
    # Defence index 100 is benchmark suppression. Higher is stronger on BOTH.
    attack_index=100*np.exp(a-base_a);defence_index=100*np.exp(d-base_d)
    return {name:{'attack_log':float(a[idx[name]]),'defence_log':float(d[idx[name]]),'adjusted_gf':float(gf[idx[name]]),
                  'adjusted_ga':float(ga[idx[name]]),'adj_net':float(rating[idx[name]]),
                  'attack_index':float(attack_index[idx[name]]),'defence_index':float(defence_index[idx[name]])} for name in F.NAMES}

def build_statistics(path,full_only=False):
    rows=read_matches(path,require_complete=full_only)
    teams={t:{'school':t,'group':F.G and next((g for g in 'ABCD' if t in F.G[g]),''),'played':0,
              'wins':0,'draws':0,'losses':0,'gf':0,'ga':0,'margins':[], 'opponents':[],'result_games':[]} for t in F.NAMES}
    for m in rows:
        for s,opp,gf,ga in [(m['light'],m['dark'],m['light_score'],m['dark_score']),
                             (m['dark'],m['light'],m['dark_score'],m['light_score'])]:
            v=teams[s];v['played']+=1;v['wins']+=int(gf>ga);v['draws']+=int(gf==ga);v['losses']+=int(gf<ga)
            v['gf']+=gf;v['ga']+=ga;v['margins'].append(gf-ga);v['opponents'].append(opp)
            v['result_games'].append(m['game'])
    out=[]
    fit=poisson_fit(rows) if rows else {name:{'adjusted_gf':None,'adjusted_ga':None,'adj_net':None,'attack_index':None,'defence_index':None} for name in F.NAMES}
    weaker=poisson_fit(rows,prior_strength=.5) if rows else {}
    stronger=poisson_fit(rows,prior_strength=2.0) if rows else {}
    for name in F.NAMES:
        t=teams[name];played=t['played']; GF=t['gf'];GA=t['ga'];m=t['margins']
        t.update(points=3*t['wins']+2*t['draws']+t['losses'],goal_difference=GF-GA,
                 gf_per_game=GF/played if played else None,ga_per_game=GA/played if played else None,
                 gd_per_game=(GF-GA)/played if played else None,
                 goal_share=GF/(GF+GA) if GF+GA else None,
                 win_pct=(t['wins']+.5*t['draws'])/played if played else None,
                 consistency_sd=float(np.std(m)) if m else None,
                 capped_margin_per_game=float(np.mean(np.clip(m,-10,10))) if played else None,
                 scored_10_plus=sum((r['light_score'] if r['light']==name else r['dark_score'])>=10 for r in rows if name in (r['light'],r['dark'])),
                 is_melbourne=t['school']==NAME_OVERRIDE,
                 eligibility='User-reported ineligible for progression; placed fifth in Group C' if name==NAME_OVERRIDE else 'No override',
                 **fit[name])
        t['prior_mu']=float(F.T[F.IDX[name]][2]); t['prior_sd']=float(F.T[F.IDX[name]][3])
        t['adjusted_sensitivity_range']=[min(weaker[name]['adj_net'],stronger[name]['adj_net']),max(weaker[name]['adj_net'],stronger[name]['adj_net'])] if rows else None
        if rows:t['strength_of_schedule']=float(np.mean([fit[opp]['adj_net'] for opp in t['opponents']])) if played else None
        else:t['strength_of_schedule']=None
        out.append(t)
    for g in 'ABCD':
        gt=[t for t in out if t['group']==g];ranked=sorted(gt,key=lambda x:(-x['points'],-x['goal_difference'],-x['gf'],x['school']))
        for k,t in enumerate(ranked,1):t['sporting_position']=k
        eligible=[t for t in ranked if not t['is_melbourne']]
        official=eligible+[t for t in ranked if t['is_melbourne']]
        for k,t in enumerate(official,1):t['classified_position']=k
    for k,t in enumerate(sorted(out,key=lambda t:(t['adj_net'] if t['adj_net'] is not None else -999),reverse=True),1):t['adjusted_rank']=k
    for k,t in enumerate(sorted(out,key=lambda t:(t['gd_per_game'] if t['gd_per_game'] is not None else -999),reverse=True),1):t['raw_gd_rank']=k
    return {'method':'Regularised, capped-goal Poisson attack/defence model (pre-tournament ratings anchor disconnected pools)',
            'asof':'Sunday 6 December 2026','game_count':len(rows),
            'goal_total':sum(x['light_score']+x['dark_score'] for x in rows),
            'pool_games_expected':40,'team_count':len(out),
            'administrative_override':{'school':NAME_OVERRIDE,'group':'C','classification':5,'basis':'User-supplied; reason unknown and not independently verified'},
            'all_pool_matches_complete':len(rows)==40,
            'teams':out,'matches':rows}

if __name__=='__main__':
 import sys
 input_path=Path(sys.argv[1]) if len(sys.argv)>1 else Path('results.csv')
 data=build_statistics(input_path,True)
 print('GAMES',data['game_count'],'GOALS',data['goal_total'])
 for t in sorted(data['teams'],key=lambda t:t['adjusted_rank']):
  print('%2d %s %s %4d/%-4d GDg %+5.2f adj %+6.2f SOS %+5.2f atk %5.0f df %5.0f'%(t['adjusted_rank'],t['group'],t['school']+'*' if t['is_melbourne'] else t['school'],t['gf'],t['ga'],t['gd_per_game'],t['adj_net'],t['strength_of_schedule'],t['attack_index'],t['defence_index']))
