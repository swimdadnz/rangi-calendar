#!/usr/bin/env python3
"""Recompute Rangitoto probabilistic subscribed iCalendar from exact 2026 fixture.

Usage: python update_feed.py [--runs 300000] [--results results.csv]
CSV columns: game,light_score,dark_score,light_team,dark_team
Team columns optional for pool games. For a reported Rangitoto knockout result,
use Rangitoto College in the correct light_team/dark_team field to condition on
Rangitoto being in that exact bracket fixture.

WARNING: independent judgement model, not validated predictive probabilities.
"""
import argparse,csv,json,math,sys,re
from collections import defaultdict
from datetime import datetime,timedelta,timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
from scipy.optimize import minimize
import fixture_and_ratings as F
import team_stats as PoolStats

DIR=Path(__file__).parent.resolve()
NZ=ZoneInfo('Pacific/Auckland'); PERTH=ZoneInfo('Australia/Perth')
NAMES=F.NAMES; IDX=F.IDX; G=F.G; TEAMS=F.T; M=F.M; R=IDX['Rangitoto College']
BANDS={'CONFIRMED':('\U0001f535','#123A70','#123A70'),'LIKELY':('\U0001f7e2','#23855B','#23855B'),'POSSIBLE':('\U0001f7e0','#E28B34','#E28B34'),'UNLIKELY':('\U0001f534','#C44558','#C44558')}

def load_results(file):
    out={}
    with open(file,newline='',encoding='utf-8-sig') as f:
        reader=csv.DictReader(f)
        if reader.fieldnames is not None:
            required={'game','light_score','dark_score'}
            if not required.issubset(set(reader.fieldnames)):
                raise ValueError('Results CSV must have game,light_score,dark_score columns. To reset ALL results, use a header-only CSV.')
        # Empty file and header-only file are authoritative empty snapshots;
        # there is no merge with previous runs. Prefer header-only for safety.
        for line,row in enumerate(reader,2):
            if not row or not any(str(x or '').strip() for x in row.values()):continue
            try:
                game=int(row['game']);assert 1<=game<=80 and game not in out
                a=str(row['light_score'] or '').strip();b=str(row['dark_score'] or '').strip()
                # An individually blanked game is omitted, deleting its old
                # published score. A half-filled score is still an error.
                if a=='' and b=='': continue
                if a=='' or b=='': raise ValueError('Both scores required, or leave both blank to delete the game')
                ls=int(a);ds=int(b);assert ls>=0 and ds>=0
            except (ValueError,TypeError,AssertionError) as e:raise ValueError(f'Results CSV line {line}: invalid game or scores/duplicate: {e}') from e
            row={k:(v or '').strip() for k,v in row.items()}
            left=row.get('light_team','');right=row.get('dark_team','')
            if left and left not in IDX:raise ValueError(f'Line {line}: unknown left team: {left}')
            if right and right not in IDX:raise ValueError(f'Line {line}: unknown right team: {right}')
            if left and right and left==right:raise ValueError(f'Line {line}: both teams equal')
            fm=M[game-1]
            if game<=40:
                if left and left!=fm['a']:raise ValueError(f'Line {line}: light team should be {fm["a"]}')
                if right and right!=fm['b']:raise ValueError(f'Line {line}: dark team should be {fm["b"]}')
            if game in list(range(43,59))+list(range(63,81)) and ls==ds:
                raise ValueError(f'Line {line}: top-16 / classification matches require a decisive winner (including shoot-out)')
            out[game]={'left':ls,'right':ds,'left_team':left,'right_team':right}
    return out

def load_official_ranks(file):
    """Optional organiser-confirmed pool positions. One rank or complete 1..5 per group."""
    if not Path(file).exists():return {}
    out=defaultdict(dict)
    with open(file,newline='',encoding='utf-8-sig') as f:
        for line,row in enumerate(csv.DictReader(f),2):
            if not row or not any((x or '').strip() for x in row.values()):continue
            try:
                group=row['group'].strip().upper();rank=int(row['rank']);team=row['team'].strip()
                assert group in G and 1<=rank<=5 and team in G[group]
                assert rank not in out[group] and team not in out[group].values()
                if group=='C' and team=='Melbourne High School' and rank!=5:
                    raise ValueError('Melbourne High School is administratively fifth in Group C; an organiser correction needs a rules update')
            except (AssertionError,KeyError,ValueError,AttributeError) as e:
                raise ValueError(f'Official ranking CSV line {line}: unknown team, bad rank or duplicate') from e
            out[group][rank]=team
    return dict(out)

def posterior(result, official=None):
    """Regularised Bradley-Terry update using reported group outcomes only.
    Score margin lightly increases evidence weight (capped) but is primarily
    used to calculate exact standings and tiebreaks.
    """
    mu=np.array([x[2] for x in TEAMS],dtype=float)
    sd=np.array([x[3] for x in TEAMS],dtype=float)
    obs=[]
    known=infer_known_matchups(result,official)
    for game,r in result.items():
        if game<=40:
            m=M[game-1];i=IDX[m['a']];j=IDX[m['b']]
        else:
            # All *verified* scored crossover matches provide evidence about
            # team quality, even if the CSV omitted names and the published
            # bracket inferred them from earlier scored games and official ranks.
            known_game=known.get(game,{})
            light=r['left_team'] or known_game.get('light','')
            dark=r['right_team'] or known_game.get('dark','')
            if not light or not dark:continue
            i=IDX[light];j=IDX[dark]
        margin=r['left']-r['right']; y=1.0 if margin>0 else 0.0 if margin<0 else .5
        wt=min(1.7,1.0+max(0,abs(margin)-1)*.10)
        obs.append((i,j,y,wt))
    if not obs:return mu,np.diag(sd**2),{'method':'prior, no results','n_rating_results':0}
    prec=1/(sd**2)
    def loss(theta):
        err=theta-mu
        z=.5*np.sum(prec*err*err)
        grad=prec*err
        for i,j,y,wt in obs:
            diff=theta[i]-theta[j]
            # stable softplus likelihood
            z+=wt*(np.logaddexp(0,diff)-y*diff)
            p=1/(1+np.exp(-np.clip(diff,-25,25)))
            grad[i]+=wt*(p-y);grad[j]-=wt*(p-y)
        return z,grad
    o=minimize(loss,mu,jac=True,method='L-BFGS-B',options={'maxiter':500})
    if not o.success:raise ValueError('Posterior optimisation unsuccessful: '+o.message)
    th=o.x; h=np.diag(prec)
    for i,j,y,wt in obs:
        p=1/(1+np.exp(-np.clip(th[i]-th[j],-25,25)))
        a=wt*p*(1-p);h[i,i]+=a;h[j,j]+=a;h[i,j]-=a;h[j,i]-=a
    return th,np.linalg.inv(h),{'method':'Laplace approximation with regularised Bradley-Terry results update','n_rating_results':len(obs),'posterior_optimization':str(o.message)}

def logistic(x):return 1/(1+np.exp(-np.clip(x,-32,32)))

def simulate(results,n=300000,seed=20261201,official=None):
    rng=np.random.default_rng(seed); post_mu,post_cov,post_info=posterior(results,official)
    latent=rng.multivariate_normal(post_mu,post_cov,n).astype(np.float32)
    rows=np.arange(n)
    # Marks evidence that a given simulation matches all reported opponent identities.
    valid=np.ones(n,dtype=bool)
    ids={g:np.array([IDX[t] for t in G[g]],dtype=np.int16) for g in 'ABCD'}
    orders={}
    for g in 'ABCD':
        ix=ids[g]; pos={int(team):i for i,team in enumerate(ix)}
        pts=np.zeros((n,5),dtype=np.int16); gd=np.zeros((n,5),dtype=np.float32)
        for m in M[:40]:
            if m['stage']!='Group '+g:continue
            gm=m['game']; i,j=pos[IDX[m['a']]],pos[IDX[m['b']]]
            if gm in results:
                a,b=results[gm]['left'],results[gm]['right']
                dl=a-b
                pts[:,i]+=2 if dl>0 else 1 if dl==0 else 0
                pts[:,j]+=2 if dl<0 else 1 if dl==0 else 0
                gd[:,i]+=dl;gd[:,j]-=dl
            else:
                diff=latent[:,ix[i]]-latent[:,ix[j]]
                pdraw=.095*np.exp(-.75*np.abs(diff));u=rng.random(n)
                draw=u<pdraw
                wleft=(u>=pdraw)&(u<pdraw+(1-pdraw)*logistic(diff))
                wright=~(draw|wleft)
                pts[:,i]+=(2*wleft+draw).astype(np.int16)
                pts[:,j]+=(2*wright+draw).astype(np.int16)
                margin=(1+rng.poisson(.9+np.abs(diff)*.6,n))*(wleft.astype(np.int8)-wright.astype(np.int8))
                gd[:,i]+=margin;gd[:,j]-=margin
        rank_score=pts*100+gd+rng.random((n,5))*.01
        orders[g]=ix[np.argsort(-rank_score,axis=1)]
    # User-reported tournament administration: Melbourne High School cannot
    # advance and is classified fifth in Group C regardless of its scoreline.
    # This is a CLASSIFICATION adjustment, not a downgrade of its strength.
    mel=IDX['Melbourne High School']
    corder=orders['C']
    orders['C']=np.concatenate((corder[corder!=mel].reshape((n,4)),
                                np.full((n,1),mel,dtype=np.int16)),axis=1)
    # If the organiser has provided official ranks, use them to resolve
    # unpublished tie-break rules even without having all individual scores.
    # A complete 1..5 list pins the group directly; a partial list filters
    # the scenarios for which those positions are true.
    if 'C' in (official or {}) and 5 in official['C'] and official['C'][5]!='Melbourne High School':
        raise ValueError('Group C fifth-place entry contradicts Melbourne High School administrative placement; verify tournament ruling')
    for group,records in (official or {}).items():
        if len(records)==5:
            orders[group]=np.tile(np.array([IDX[records[k]] for k in range(1,6)],dtype=np.int16),(n,1))
        else:
            for rk,team in records.items():
                valid &= orders[group][:,rk-1]==IDX[team]
    ranks=np.argmax(orders['A']==R,axis=1)+1
    p1={};p2={};wins={};loses={};pool_score={}
    def validate_teams(g,left,right):
        nonlocal valid
        if g not in results:return
        r=results[g]
        if r['left_team']:valid &= left==IDX[r['left_team']]
        if r['right_team']:valid &= right==IDX[r['right_team']]
    for m in M[:40]:
        g=m['game'];p1[g]=np.full(n,IDX[m['a']],np.int16);p2[g]=np.full(n,IDX[m['b']],np.int16)
        validate_teams(g,p1[g],p2[g])
    def match(g,left,right,allow_draw=False):
        left=np.asarray(left,dtype=np.int16);right=np.asarray(right,dtype=np.int16)
        p1[g]=left;p2[g]=right;validate_teams(g,left,right)
        if g in results:
            r=results[g];delta=r['left']-r['right']
            if delta==0 and not allow_draw:raise ValueError(f'Game {g} requires a winner')
            # Each sampled bracket participant follows the reported light/dark outcome.
            wl=np.full(n,delta>0)
        else:
            diff=latent[rows,left]-latent[rows,right]
            wl=rng.random(n)<logistic(diff)
        wins[g]=np.where(wl,left,right).astype(np.int16)
        loses[g]=np.where(wl,right,left).astype(np.int16)
    fifth={g:orders[g][:,4] for g in 'ABCD'}
    fpoints=np.zeros((n,4),np.int16);fgd=np.zeros((n,4),np.float32)
    index={g:i for i,g in enumerate('ABCD')}
    pair={41:('B','C'),42:('A','D'),59:('B','D'),60:('A','C'),61:('A','B'),62:('C','D')}
    for game,(ga,gb) in pair.items():
        i,j=index[ga],index[gb];left,right=fifth[ga],fifth[gb]
        p1[game]=left;p2[game]=right;validate_teams(game,left,right)
        if game in results:
            margin=results[game]['left']-results[game]['right']
            fpoints[:,i]+=2 if margin>0 else 1 if margin==0 else 0
            fpoints[:,j]+=2 if margin<0 else 1 if margin==0 else 0
            fgd[:,i]+=margin;fgd[:,j]-=margin
        else:
            diff=latent[rows,left]-latent[rows,right]
            pd=.095*np.exp(-.75*np.abs(diff));u=rng.random(n)
            tie=u<pd;wl=(u>=pd)&(u<pd+(1-pd)*logistic(diff));wr=~(tie|wl)
            fpoints[:,i]+=(2*wl+tie).astype(np.int16)
            fpoints[:,j]+=(2*wr+tie).astype(np.int16)
            margin=(1+rng.poisson(.9+np.abs(diff)*.6,n))*(wl.astype(np.int8)-wr.astype(np.int8))
            fgd[:,i]+=margin;fgd[:,j]-=margin
    fifth_scores=fpoints*100+fgd+rng.random((n,4))*.01
    fifthteam=np.stack([fifth[g] for g in 'ABCD'],axis=1)
    f_order=np.take_along_axis(fifthteam,np.argsort(-fifth_scores,axis=1),axis=1)
    r16={43:('B',2,'D',3),44:('A',1,'C',4),45:('C',2,'B',3),46:('D',1,'A',4),47:('B',1,'D',4),48:('A',2,'C',3),49:('C',1,'B',4),50:('D',2,'A',3)}
    for gm,(gl,pl,gr,pr) in r16.items():match(gm,orders[gl][:,pl-1],orders[gr][:,pr-1])
    for g,lo,hi in [(51,44,43),(53,46,45),(55,47,48),(57,49,50)]:
        match(g,wins[lo],wins[hi]);match(g+1,loses[lo],loses[hi])
    for g,x,y,mode in [(63,56,58,'L'),(64,52,54,'L'),(65,56,58,'W'),(66,52,54,'W'),(67,55,57,'L'),(68,51,53,'L'),(69,51,53,'W'),(71,55,57,'W')]:
        what=loses if mode=='L' else wins;match(g,what[x],what[y])
    match(70,f_order[:,2],f_order[:,3]);match(73,f_order[:,0],f_order[:,1])
    match(72,loses[63],loses[64]);match(74,wins[63],wins[64])
    for g,x,y,mode in [(75,68,67,'L'),(76,66,65,'L'),(77,68,67,'W'),(78,66,65,'W'),(79,69,71,'L'),(80,69,71,'W')]:
        what=loses if mode=='L' else wins;match(g,what[x],what[y])
    # All 20 final places are uniquely defined by the ten classification games.
    # Calculate them from the SAME simulated playoff paths as the calendar
    # (not a separate draw or independent place-probability model).
    final_place=np.zeros(n,dtype=np.int16)
    final_games=((80,1,2),(79,3,4),(77,5,6),(75,7,8),(78,9,10),
                 (76,11,12),(74,13,14),(72,15,16),(73,17,18),(70,19,20))
    final_memberships=np.zeros(n,dtype=np.int8)
    for game,winner_place,loser_place in final_games:
        win_mask=wins[game]==R
        lose_mask=loses[game]==R
        assert not np.any(win_mask & lose_mask),f'G{game}: impossible dual appearance'
        final_memberships += (win_mask | lose_mask).astype(np.int8)
        final_place[win_mask]=winner_place
        final_place[lose_mask]=loser_place
    # Direct identity constraints for every reported game; all constraints honoured.
    survivors=int(valid.sum())
    if survivors<2000:raise ValueError(f'Only {survivors} of {n} samples consistent with specified participant identities; supply more upstream results, increase --runs, or check data.')
    present={g:((p1[g]==R)|(p2[g]==R))&valid for g in range(1,81)}
    assert np.all(np.sum([present[k] for k in range(1,81)],axis=0)[valid]==8)
    assert np.all(final_memberships[valid]==1),'Every survivor must have exactly one final placing'
    assert np.all((final_place[valid]>=1)&(final_place[valid]<=20))
    for game,winner_place,loser_place in final_games:
        playing=(final_place==winner_place)|(final_place==loser_place)
        assert np.array_equal(present[game][valid],playing[valid]),f'Final G{game} != placement probabilities'
    place_probs=[round(100*np.count_nonzero(valid & (final_place==r))/survivors,3)
                 for r in range(1,21)]
    brackets=((1,4),(5,8),(9,12),(13,16),(17,20))
    grouped_placing={f'{a}-{b}':round(100*np.count_nonzero(valid &
                          (final_place>=a)&(final_place<=b))/survivors,3)
                      for a,b in brackets}
    expected_place=round(float(np.mean(final_place[valid])),2)
    slot_to_games=defaultdict(list)
    for m in M[40:]:slot_to_games[(m['date'],m['perth'])].append(m['game'])
    rank_probs=[round(100*np.mean(ranks[valid]==r),2) for r in range(1,6)]
    game_prob={g:round(100*float(present[g].sum())/survivors,3) for g in present}
    slots=[]
    for (day,tm),gg in sorted(slot_to_games.items()):
        mask=np.logical_or.reduce([present[g] for g in gg]); total=int(mask.sum())
        assert total==sum(int(present[g].sum()) for g in gg),f'parallel duplicate at {day} {tm}'
        if total==0:continue
        dt=datetime.fromisoformat(day+'T'+tm).replace(tzinfo=PERTH)
        existing=[g for g in gg if int(present[g].sum())>0]
        slots.append({'perth_date':day,'perth_time':tm,'nz_date':dt.astimezone(NZ).strftime('%Y-%m-%d'),
                      'nz_time':dt.astimezone(NZ).strftime('%H:%M'),
                      'games':existing,'venues':sorted({M[g-1]['venue'] for g in existing}),
                      'probability':round(100*total/survivors,2),
                      'by_game':{str(g):round(game_prob[g],2) for g in existing},
                      'by_pool_finish':{str(i):round(100*int(np.sum(mask&(ranks==i)))/survivors,2) for i in range(1,6)}})
    return {'runs':n,'surviving_runs':survivors,'rank_probabilities':rank_probs,'game_probabilities':game_prob,
            'final_placing_probabilities':place_probs,'final_placing_groups':grouped_placing,
            'expected_final_placing':expected_place,
            'time_slots':slots,'posterior':post_info,'reported_results':len(results),'official_pool_positions':sum(len(x) for x in (official or {}).values()),'source':F.BASE,
            'observed_rangi_games':[g for g,r in results.items() if r['left_team']=='Rangitoto College' or r['right_team']=='Rangitoto College']}

# Deterministic draw resolver. Only ACTUAL published results / official ranks
# establish entrants; simulated opponents never become a fixture title.
# Pool positions inferred from complete scores are provisional until the
# tournament organiser confirms any special tie-break rules.
_KNOCKOUT_ROUTES = {
    51:(('W',44),('W',43)),52:(('L',44),('L',43)),
    53:(('W',46),('W',45)),54:(('L',46),('L',45)),
    55:(('W',47),('W',48)),56:(('L',47),('L',48)),
    57:(('W',49),('W',50)),58:(('L',49),('L',50)),
    63:(('L',56),('L',58)),64:(('L',52),('L',54)),
    65:(('W',56),('W',58)),66:(('W',52),('W',54)),
    67:(('L',55),('L',57)),68:(('L',51),('L',53)),
    69:(('W',51),('W',53)),71:(('W',55),('W',57)),
    72:(('L',63),('L',64)),74:(('W',63),('W',64)),
    75:(('L',68),('L',67)),76:(('L',66),('L',65)),
    77:(('W',68),('W',67)),78:(('W',66),('W',65)),
    79:(('L',69),('L',71)),80:(('W',69),('W',71))}


def infer_pool_positions(results, official=None):
    positions={g:{} for g in 'ABCD'}
    for group in 'ABCD':
        fixture=[f for f in M[:40] if f['stage']=='Group '+group]
        if all(f['game'] in results for f in fixture):
            stats={team:{'pts':0,'gd':0} for team in G[group]}
            for f in fixture:
                r=results[f['game']];a,b=r['left'],r['right']
                stats[f['a']]['pts']+=3 if a>b else 2 if a==b else 1
                stats[f['b']]['pts']+=3 if b>a else 2 if b==a else 1
                stats[f['a']]['gd']+=a-b;stats[f['b']]['gd']+=b-a
            ranked=sorted(stats,key=lambda t:(-stats[t]['pts'],-stats[t]['gd'],t))
            if group=='C':
                # Melbourne remains in ALL statistical summaries, but is 5th for
                # the knockout seed list under the user-reported eligibility restriction.
                ranked=[team for team in ranked if team!='Melbourne High School']+['Melbourne High School']
            for i,team in enumerate(ranked):
                # On exact points/GD ties, do not make up an organiser tie-break.
                key=(stats[team]['pts'],stats[team]['gd'])
                ties=[t for t in ranked if (stats[t]['pts'],stats[t]['gd'])==key]
                if len(ties)==1:positions[group][i+1]=team
        elif group=='C':
            positions[group][5]='Melbourne High School'
        # An organiser-confirmed position takes precedence over inferred standings.
        for rank,team in (official or {}).get(group,{}).items():
            for old_rank,old_team in list(positions[group].items()):
                if old_team==team and old_rank!=rank:del positions[group][old_rank]
            positions[group][rank]=team
    return positions


def infer_known_matchups(results, official=None):
    '''Return known light/dark cap teams for the published bracket only.

    No opponent is guessed from probabilities or team strength. Full pool
    standings (or organiser ranks) resolve R16 seeds; a later round resolves
    only after upstream winners/losers are recorded.
    '''
    ranks=infer_pool_positions(results,official)
    known={}
    def seed(value):
        m=re.fullmatch(r'([1-5])([ABCD])',value)
        return ranks[m.group(2)].get(int(m.group(1)),'') if m else ''
    def winner_or_loser(code,game):
        pair=known.get(game,{})
        a,b=pair.get('light',''),pair.get('dark','')
        if not a or not b or game not in results:return ''
        delta=results[game]['left']-results[game]['right']
        if delta==0:return ''
        return (a if delta>0 else b) if code=='W' else (b if delta>0 else a)
    for m in M:
        g=m['game'];r=results.get(g,{})
        a=m['a'] if g<=40 else seed(m['a'])
        b=m['b'] if g<=40 else seed(m['b'])
        if g in _KNOCKOUT_ROUTES:
            sides=_KNOCKOUT_ROUTES[g]
            a=winner_or_loser(*sides[0]);b=winner_or_loser(*sides[1])
        # Scored fixtures can supply explicit team IDs before upstream matches
        # are reported, but cannot silently contradict a complete bracket.
        for fld,discovered,entered in (('light',a,r.get('left_team','')),('dark',b,r.get('right_team',''))):
            if entered and discovered and entered!=discovered:
                raise ValueError(f'G{g}: entered {fld} team {entered!r} disagrees with published bracket team {discovered!r}')
        a=a or r.get('left_team','');b=b or r.get('right_team','')
        known[g]={'light':a,'dark':b}
    # Fifth-place pool placement depends on all six games being scored.
    fifth_games=(41,42,59,60,61,62)
    if all(g in results and known[g]['light'] and known[g]['dark'] for g in fifth_games):
        fifthteams=[ranks[g].get(5,'') for g in 'ABCD']
        if all(fifthteams):
            pts={t:0 for t in fifthteams};gd={t:0 for t in fifthteams}
            for g in fifth_games:
                l,d=known[g]['light'],known[g]['dark'];r=results[g];a,b=r['left'],r['right']
                pts[l]+=3 if a>b else 2 if a==b else 1
                pts[d]+=3 if b>a else 2 if b==a else 1
                gd[l]+=a-b;gd[d]+=b-a
            ordered=sorted(fifthteams,key=lambda t:(-pts[t],-gd[t],t))
            if len(set((pts[t],gd[t]) for t in ordered))==4:
                for game,lidx,ridx in [(70,2,3),(73,0,1)]:
                    known[game]={'light':ordered[lidx],'dark':ordered[ridx]}
    return known


def rangi_opponent(games, known):
    '''Name an opponent only for one unambiguous Rangitoto game.'''
    named=[]
    for g in games:
        m=known.get(g,{})
        a,b=m.get('light',''),m.get('dark','')
        if a=='Rangitoto College' and b and b!=a:
            named.append({'game':g,'opponent':b,'light':a,'dark':b})
        elif b=='Rangitoto College' and a and a!=b:
            named.append({'game':g,'opponent':a,'light':a,'dark':b})
    return named[0] if len(named)==1 else None


def icescape(s):return str(s).replace('\\','\\\\').replace(';','\\;').replace(',','\\,').replace('\n','\\n')
def fold(line):
    output=[];b=''
    for c in line:
        if len((b+c).encode('utf8'))>73:
            output.append(b);b=' '+c
        else:b+=c
    output.append(b)
    return '\r\n'.join(output)
def utc(dt):return dt.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
def rband(p):return 'UNLIKELY' if p<10 else 'POSSIBLE' if p<30 else 'LIKELY'
def save_calendar(events,filename,calname,color=None):
    now=datetime.now(timezone.utc)
    lines=['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//Rangitoto Water Polo 2026 Live Calendar//EN','CALSCALE:GREGORIAN','METHOD:PUBLISH',
           'X-WR-CALNAME:'+icescape(calname),'X-WR-TIMEZONE:Pacific/Auckland']
    if color:
        lines+=['COLOR:'+color[0],'X-APPLE-CALENDAR-COLOR:'+color[1]]
    for e in sorted(events,key=lambda z:z['start']):
        lines+=['BEGIN:VEVENT','UID:'+e['uid'],'DTSTAMP:'+utc(now),'LAST-MODIFIED:'+utc(now),'SEQUENCE:'+str(e.get('sequence',2)),
                'DTSTART:'+utc(e['start']),'DTEND:'+utc(e['start']+timedelta(minutes=e['duration'])),
                'SUMMARY:'+icescape(e['summary']),'DESCRIPTION:'+icescape(e['desc']),
                'LOCATION:'+icescape(e['venue']),'STATUS:'+e['status'],'TRANSP:OPAQUE',
                'CATEGORIES:'+e['band']+',WATERPOLO','COLOR:'+e['color'],'END:VEVENT']
    lines.append('END:VCALENDAR')
    Path(filename).write_bytes(('\r\n'.join(fold(s) for s in lines)+'\r\n').encode('utf8'))

# Keep the SAME UIDs as already-subscribed events even where their DTSTART
# changes. Earlier builds used DTSTART in the UID, so the original local time
# is preserved for those known rescheduled game pairs.
LEGACY_TIME_BY_GAME={
    **{g:'10:15' for g in (65,66)},
    **{g:'11:30' for g in (67,68)},
    **{g:'12:45' for g in (69,70)},
    **{g:'14:00' for g in (71,72)},
    **{g:'15:15' for g in (73,74)},
    **{g:'08:45' for g in (77,78)},
}

def legacy_slot_uid(day,now_time,games):
    old_times={LEGACY_TIME_BY_GAME.get(int(g),now_time) for g in games}
    if len(old_times)!=1:
        raise ValueError(f'Conflicting historical calendar times for {day} G{games}: {old_times}')
    original=next(iter(old_times))
    return '2026-rangitoto-allpath-'+day.replace('-','')+'-'+original.replace(':','')+'@rangi-waterpolo-2026'

def events_from_state(state,results,known):
    games=state['game_probabilities'];events=[]
    for g in [8,20,29,38]:
        m=M[g-1];dt=datetime.fromisoformat(m['date']+'T'+m['perth']).replace(tzinfo=PERTH)
        opp=m['b'] if m['a']=='Rangitoto College' else m['a']
        score='';prefix='CONFIRMED';r=results.get(g)
        if r:
            a,b=r['left'],r['right']; score=f' FINAL {a}–{b} (light–dark)';prefix='RESULT'
        nz_dt=dt.astimezone(NZ)
        events.append({'uid':f'2026-rangitoto-pool-g{g}@rangi-waterpolo-2026','start':dt,'duration':60,
          'summary':f'\U0001f535 RANGI {prefix} 100% | {opp}{score} | Perth {m["perth"]} / NZ {nz_dt.strftime("%H:%M")}',
          'desc':f'Pool game G{g}. Perth {dt:%a %d %b %H:%M} AWST; NZ {nz_dt:%a %d %b %H:%M} NZDT. '+(f'Recorded result {a}:{b} light-dark. ' if r else '')+'Original fixture '+F.BASE,
          'status':'CONFIRMED','venue':m['venue'],'band':'CONFIRMED','color':'#123A70'})
    for s in state['time_slots']:
        p=s['probability']; b=rband(p);sym,col,_=BANDS[b]
        dt=datetime.fromisoformat(s['perth_date']+'T'+s['perth_time']).replace(tzinfo=PERTH)
        nz_dt=dt.astimezone(NZ);gg=s['games'];reported_rangi=[g for g in gg if g in results and ('Rangitoto College' in (results[g]['left_team'],results[g]['right_team']))]
        isplayed=bool(reported_rangi)
        if isplayed:
            p=100.0;b='CONFIRMED';sym,col,_=BANDS[b]
        elif p>=99.995:
            b='CONFIRMED';sym,col,_=BANDS[b]
        matchup=rangi_opponent(gg,known)
        parts=', '.join('G'+str(g) for g in gg)
        shown=(f'G{matchup["game"]} vs {matchup["opponent"]}' if matchup else parts)
        score_txt='; '.join(f'G{g} {results[g]["left"]}-{results[g]["right"]}' for g in reported_rangi)
        status='CONFIRMED' if isplayed or p>=99.999 else 'TENTATIVE'
        txt=f'{sym} RANGI {"RESULT" if isplayed else b} {p:.1f}% | Perth {s["perth_time"]} / NZ {nz_dt.strftime("%H:%M")} | {shown}'
        if score_txt:txt+=' | '+score_txt
        desc=(f'Rangitoto is scheduled in this kickoff with model probability {p:.2f}%. Status: {"played" if isplayed else "conditional"}.\n'
          f'Perth: {dt:%a %d %b %Y %H:%M} AWST.\nNZ: {nz_dt:%a %d %b %Y %H:%M} NZDT.\n'
          f'Possible games: {parts}. Venue(s): {" / ".join(s["venues"])}.\n'
          +(f'Known matchup from published scores and official pool placings where provided: G{matchup["game"]}: {matchup["light"]} (LIGHT) vs {matchup["dark"]} (DARK).\n' if matchup else '')
          + f'Per-game probabilities: {json.dumps(s["by_game"])}.\nPool-finish probability contributions: {json.dumps(s["by_pool_finish"])}.\n'
          f'Themed colours within a single feed depend on client calendar support.\n'
          'Results supplied by operator; model estimates based on judgemental ratings. Draw '+F.BASE)
        events.append({'uid':legacy_slot_uid(s['perth_date'],s['perth_time'],gg),
            'sequence':3 if any(int(g) in LEGACY_TIME_BY_GAME for g in gg) else 2,
            'start':dt,'duration':60 if all(x in (41,42,59,60,61,62,70,73) for x in gg) else 75,
            'summary':txt,'desc':desc,'status':status,'venue':' or '.join(s['venues']),
            'band':b,'color':col})
    return events

def write_site_data(state,events,results,known,pool_stats=None,official=None):
    """Create the browser data as a standalone JS file, including for local preview.
    Keep the HTML/CSS/JS design untouched after results updates.
    """
    slots={(s['perth_date'],s['perth_time']):s for s in state['time_slots']}
    # Use the SAME organiser-priority bracket positions in both the Python
    # calendar generator and the browser's Fixtures & Results tab.
    pool_positions=infer_pool_positions(results,official)
    official_records=[{'group':group,'rank':rank,'team':team}
        for group in 'ABCD' for rank,team in sorted((official or {}).get(group,{}).items())]
    data=[]
    for e in sorted(events,key=lambda z:z['start']):
        dt=e['start'];nz=dt.astimezone(NZ)
        pool=e['uid'].startswith('2026-rangitoto-pool')
        if pool:
            g=int(e['uid'].split('-g')[1].split('@')[0]);m=M[g-1]
            opp=m['b'] if m['a']=='Rangitoto College' else m['a']
            title='vs '+opp
            detail='Group A - round robin'
            games=[g];r=results.get(g)
            if r:detail+=' | Result (light vs dark): '+str(r['left'])+'-'+str(r['right'])
        else:
            s=slots.get((dt.strftime('%Y-%m-%d'),dt.strftime('%H:%M')))
            if not s:continue
            games=s['games'];r=None
            stages=[M[g-1]['stage'] for g in games]
            # Collapse variant semifinals / quarterfinals at the same kickoff into one entry.
            if len(stages)==1:detail=stages[0]
            elif all('QF' in t for t in stages):detail='Quarterfinal / classification'
            elif all('SF' in t for t in stages):detail='Semifinal / classification'
            else:detail=' / '.join(dict.fromkeys(stages))
            title=(' / '.join('Game '+str(g) for g in games))
            matchup=rangi_opponent(games,known)
            if matchup:
                title=f'G{matchup["game"]} vs {matchup["opponent"]}'
                detail+=' | Opponent resolved from published results / official pool placings'
            if any(g in results and ('Rangitoto College' in (results[g]['left_team'],results[g]['right_team'])) for g in games):
                for g in games:
                    if g in results and ('Rangitoto College' in (results[g]['left_team'],results[g]['right_team'])):
                        r=results[g]
                        detail+=' | Result (light vs dark): '+str(r['left'])+'-'+str(r['right'])
        opponent_details=rangi_opponent(games,known) if not pool else None
        data.append({'id':e['uid'],'date_perth':dt.strftime('%Y-%m-%d'),'time_perth':dt.strftime('%H:%M'),
           'date_nz':nz.strftime('%Y-%m-%d'),'time_nz':nz.strftime('%H:%M'),
           'title':title,'stage':detail,'games':games,
           'probability':round(100 if (pool or e['status']=='CONFIRMED') else float(slots[(dt.strftime('%Y-%m-%d'),dt.strftime('%H:%M'))]['probability']),2),
           'category':e['band'].lower(),'venue':e['venue'],'confirmed':e['status']=='CONFIRMED',
           'played':bool(r),'full_title':e['summary'],
           'opponent':opponent_details['opponent'] if opponent_details else (opp if pool else ''),
           'matchup':opponent_details or {},
           'opponent_basis':'published-plus-official-ranks' if opponent_details and official else ('published-results-provisional' if opponent_details else ('scheduled-pool' if pool else ''))})
    generated=datetime.now(timezone.utc).isoformat(timespec='seconds')
    obj={'generated_utc':generated,'reported_results':state['reported_results'],
         'simulations':state['runs'],'pool_position_probabilities':state['rank_probabilities'],
         'final_placing_probabilities':state['final_placing_probabilities'],
         'final_placing_groups':state['final_placing_groups'],
         'expected_final_placing':state['expected_final_placing'],
         'events':data,
         'known_matchups':{str(g):m for g,m in known.items() if m['light'] or m['dark']},
         'fixtures':[{'game':m['game'],'perth_date':m['date'],'perth_time':m['perth'],
                      'stage':m['stage'],'light_caps':m['a'],'dark_caps':m['b'],'venue':m['venue']} for m in M],
         'teams':list(NAMES),'groups':dict(G),
         'results':[{'game':g,'light_score':r['left'],'dark_score':r['right'],
                     'light_team':r['left_team'] or (M[g-1]['a'] if g<=40 else ''),
                     'dark_team':r['right_team'] or (M[g-1]['b'] if g<=40 else '')} for g,r in sorted(results.items())],
         'official_ranks':official_records,
         'pool_positions':{group:{str(rank):team for rank,team in sorted(positions.items())}
                           for group,positions in pool_positions.items()},
         'pool_statistics':pool_stats or {},
         'administrative_notice':'Melbourne High School* is classified 5th in Group C; reason not independently verified.',
         'source_fixture':F.BASE,'timezone_note':'NZDT is 5 hours ahead of Perth AWST in December'}
    (DIR/'site-data.json').write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    # script loaded directly works on file:// preview without web server
    (DIR/'site-data.js').write_text('window.RANGI_SITE_DATA = '+json.dumps(obj,ensure_ascii=False,separators=(',',':'))+';\n',encoding='utf8')



def validate_fixture_csv():
    fixture_file=DIR/'fixtures.csv'
    with fixture_file.open(encoding='utf-8-sig',newline='') as source:
        rr=list(csv.DictReader(source))
    if len(rr)!=80:
        raise ValueError(f'fixtures.csv has {len(rr)} fixtures; 80 required')
    for m,r in zip(M,rr):
        got=(int(r['game']),r['perth_date'],r['perth_time_awst'],r['stage'],r['light_caps'],r['dark_caps'],r['pool'])
        expected=(m['game'],m['date'],m['perth'],m['stage'],m['a'],m['b'],m['venue'])
        if got!=expected:
            raise ValueError(f'Fixture G{m["game"]} mismatch between fixtures.csv and fixture_and_ratings.py: {got} != {expected}')

def main():
    p=argparse.ArgumentParser();p.add_argument('--results',default=str(DIR/'results.csv'));p.add_argument('--runs',type=int,default=300000);p.add_argument('--seed',type=int,default=20261201);p.add_argument('--official-ranks',default=str(DIR/'official_ranks.csv'))
    a=p.parse_args();validate_fixture_csv();results=load_results(a.results);official=load_official_ranks(a.official_ranks)
    st=simulate(results,a.runs,a.seed,official);known=infer_known_matchups(results,official);events=events_from_state(st,results,known)
    save_calendar(events,DIR/'rangi.ics','Rangitoto 2026 - All games conditional probability')
    for band,name in [('CONFIRMED','confirmed.ics'),('LIKELY','green.ics'),('POSSIBLE','orange.ics'),('UNLIKELY','red.ics')]:
        save_calendar([e for e in events if e['band']==band],DIR/name,f'Rangitoto 2026 - {band}',BANDS[band][1:])
    (DIR/'stats.json').write_text(json.dumps(st,indent=2)+'\n',encoding='utf8')
    # Statistics derived from published results only; never include local drafts.
    complete_stats=PoolStats.build_statistics(a.results,full_only=False,known=known,official=official)
    # Published pool classifications must agree with the official seed source.
    # Sporting positions, goal differences, ratings and match scores are unchanged.
    ranked_positions=infer_pool_positions(results,official)
    for school in complete_stats['teams']:
        assigned=next((rank for rank,team in ranked_positions[school['group']].items()
                       if team==school['school']),None)
        if assigned is not None:school['classified_position']=assigned
    stat_columns=['school','group','played','wins','draws','losses','points','gf','ga',
                  'pool_played','pool_wins','pool_draws','pool_losses','pool_gf','pool_ga','pool_points','pool_gd',
                  'playoff_played','playoff_wins','playoff_draws','playoff_losses','playoff_gf','playoff_ga',
                  'goal_difference','gf_per_game','ga_per_game','gd_per_game','goal_share',
                  'capped_margin_per_game','strength_of_schedule','attack_index','defence_index',
                  'adj_net','sporting_position','classified_position','adjusted_rank',
                  'adjusted_sensitivity_range','is_melbourne','eligibility']
    slim={'game_count':complete_stats['game_count'],
          'pool_game_count':complete_stats['pool_game_count'],
          'playoff_game_count':complete_stats['playoff_game_count'],
          'unresolved_game_count':complete_stats['unresolved_game_count'],
          'unresolved_games':complete_stats['unresolved_games'],
          'asof':complete_stats['asof'],
          'matches':complete_stats['matches'],
          'all_pool_matches_complete':complete_stats['all_pool_matches_complete'],
          'method':complete_stats['method'],
          'administrative_override':complete_stats['administrative_override'],
          'teams':[{k:t.get(k) for k in stat_columns} for t in complete_stats['teams']]}
    (DIR/'pool-stats.json').write_text(json.dumps(slim,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    write_site_data(st,events,results,known,slim,official)
    print('Simulations:',st['runs'],'surviving:',st['surviving_runs'],'matches supplied:',len(results))
    print('Pool rank:',st['rank_probabilities'],'playoff slots:',len(st['time_slots']),'events:',len(events))
    for slot in st['time_slots']:
        print(slot['perth_date'],slot['perth_time'],slot['nz_date'],slot['nz_time'],'games',slot['games'],'P',slot['probability'])
    print('Outputs:',', '.join(x.name for x in DIR.glob('*.ics')))

if __name__=='__main__':main()
