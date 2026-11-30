"""Actual 2026 Trans-Tasman schedule and outcome simulation, 22 November 2026.
Fixture transcribed from screenshot supplied in the conversation.  All teams from the 2026 fixture ONLY.
Monte Carlo ratings are subjective, informed by independent public evidence and user judgments.
"""
from __future__ import annotations
from pathlib import Path
from datetime import datetime,timedelta,timezone,date
from zoneinfo import ZoneInfo
from collections import Counter
import json, math
import numpy as np

OUT=Path('/mnt/data'); BASE='https://docs.google.com/spreadsheets/d/e/2PACX-1vT6bqU60SIzntG7zuRC7g_xYNil6HIRr90Nxe-GQ5_OJxN0INNKj2ySzBq7fwyUry5EqA_gcdkbji44/pubhtml?gid=418658714&single=true'
# Mean latent rating = log odds against Rangitoto. Standard deviation describes squad uncertainty, including Year 13 turnover.
T=[
 ('A','Shore School',2.22,.32,'User prior: approx. 10% Rangitoto win; Newington reports close 2026 GPS title race','https://www.newington.nsw.edu.au/blog/2026/11/20/newsroom-newington-water-polo-program-and-players-continue-to-make-waves/'),
 ('A','Aquinas College',.87,.56,'WA PSA 2025-26 water polo runners-up; departing Year 13s unknown','https://www.psa.wa.edu.au/summer-sport-season-recap-2026/'),
 ('A','Kristin School',-1.05,.55,'User assessment: not strong this year; no sufficiently robust current 1sts results','USER ASSESSMENT'),
 ('A','Hale School',.36,.56,'2025-26 WA PSA water polo fourth; remaining squad unknown','https://www.hale.wa.edu.au/2026/04/01/summer-sport-success/'),
 ('A','Rangitoto College',0,.27,'Reference side, strength from user; 2026 NZ peer of Kings and CBHS','USER ASSESSMENT'),
 ('B','Newington College',2.08,.42,'November 2026 GPS title contender, 200+ water polo players and close to Shore','https://www.newington.nsw.edu.au/blog/2026/11/20/newsroom-newington-water-polo-program-and-players-continue-to-make-waves/'),
 ('B','Westlake Boys High School',-.32,.60,'User: not particularly strong in current side; however March 2026 Auckland premier third','https://www.collegesport.co.nz/newsarticle/164186?newsfeedId=2068413'),
 ('B','Christ Church Grammar School',2.06,.47,'2024 Trans-Tasman winners, undefeated 2025-26 WA PSA, hosts','https://www.ccgs.wa.edu.au/news/senior-school/top-three-finishes-in-psa-summer-sport-season'),
 ('B','Knox Grammar School',.32,.64,'CAS/NSWCIS representative players in 2026; narrow loss to Trinity 10-11','https://www.trinity.nsw.edu.au/2026/11/11/weekly-sport-wrap-up-resilience-and-determination-shine-through-a-challenging-weekend/'),
 ('B','Rosmini College',-.72,.82,'Five Year 13 players from April 2026 national squad ineligible by user instruction','https://www.rosmini.school.nz/news/2026-04-20-water-polo-nationals-2026'),
 ('C','Wesley College',.58,.60,'Third in WA PSA 2025-26 water polo','https://www.psa.wa.edu.au/summer-sport-season-recap-2026/'),
 ('C',"King's College",.12,.73,'User: similar to Rangitoto; 2026 national 5th, at least two named Year 13 contributors','https://www.kingscollege.school.nz/parent-resources/news/water-polo-national-championships'),
 ('C','The Scots College',.18,.66,'2026 GPS 18U selection includes current Year 11 and Year 10 players; squad ability uncertain','https://scots.college/making-waves-in-2026/'),
 ('C',"Tauranga Boys' College",1.08,.78,'2026 NZSS title per Rosmini April national report; graduating core unknown','https://www.rosmini.school.nz/news/2026-04-20-water-polo-nationals-2026'),
 ('C','Melbourne High School',-.35,.85,'Limited reliable recent first-team results; deliberately broad prior','NO VERIFIED FIRSTS RESULT'),
 ('D','Sacred Heart College',2.22,.37,'User prior ~10% Rangitoto win; 2026 Auckland Premier champions','https://www.collegesport.co.nz/newsarticle/164186?newsfeedId=2068413'),
 ('D','Scotch College',.12,.72,'WA PSA participant, water polo placing not independently verified','https://www.psa.wa.edu.au/summer-sport-season-recap-2026/'),
 ('D',"Christchurch Boys' High School",.18,.61,'2026 South Island runners-up; user assesses parity with Rangitoto','https://www.canterburywaterpolo.org.nz/page/redirect?id=2159743'),
 ('D','Trinity Grammar School',.38,.62,'2026 November beat Knox 11-10, beat Waverley 22-7; NSW Trinity identity','https://www.trinity.nsw.edu.au/2026/11/18/weekly-sport-wrap-up-sunny-skies-return-for-trinity-teams/'),
 ('D',"St Joseph's College",.43,.68,'Sydney Hunters Hill GPS 1sts competitive programme, detailed results not available','https://fixtures.joeys.org/'),
]
NAMES=[r[1] for r in T]; IDX={s:i for i,s in enumerate(NAMES)}; assert len(NAMES)==20 and len(set(NAMES))==20
G={g:[r[1] for r in T if r[0]==g] for g in 'ABCD'}
# Exact supplied 2026 draw. Times in Perth AWST. 'CCGS' = CCGS/MLC Aquatic Precinct, 'UWA' = UWA Aquatic Centre.
M=[]
def add(num,day,tm,stage,a,b,venue):
    assert num==len(M)+1,(num,len(M)); M.append(dict(game=num,date=f'2026-12-{day:02d}',perth=tm,stage=stage,a=a,b=b,venue=venue))
# Pool matches, 5th-6th Dec
rows=[
(1,5,'08:00','B','Newington College','Westlake Boys High School','CCGS'),(2,5,'08:00','D','Sacred Heart College','Scotch College','UWA'),
(3,5,'09:00','A','Shore School','Aquinas College','CCGS'),(4,5,'09:00','C','Wesley College',"King's College",'UWA'),
(5,5,'10:00','B','Christ Church Grammar School','Knox Grammar School','CCGS'),(6,5,'10:00','D',"Christchurch Boys' High School",'Trinity Grammar School','UWA'),
(7,5,'11:00','C','The Scots College',"Tauranga Boys' College",'CCGS'),(8,5,'11:00','A','Kristin School','Rangitoto College','UWA'),
(9,5,'12:00','B','Newington College','Rosmini College','CCGS'),(10,5,'12:00','D',"St Joseph's College",'Sacred Heart College','UWA'),
(11,5,'13:00','C','Melbourne High School','Wesley College','CCGS'),(12,5,'13:00','A','Hale School','Shore School','UWA'),
(13,5,'14:00','B','Christ Church Grammar School','Westlake Boys High School','CCGS'),(14,5,'14:00','D','Scotch College',"Christchurch Boys' High School",'UWA'),
(15,5,'15:00','C',"King's College",'The Scots College','CCGS'),(16,5,'15:00','A','Aquinas College','Kristin School','UWA'),
(17,5,'16:00','B','Knox Grammar School','Rosmini College','CCGS'),(18,5,'16:00','D','Trinity Grammar School',"St Joseph's College",'UWA'),
(19,5,'17:00','C',"Tauranga Boys' College",'Melbourne High School','CCGS'),(20,5,'17:00','A','Rangitoto College','Hale School','UWA'),
(21,6,'08:00','D',"St Joseph's College","Christchurch Boys' High School",'CCGS'),(22,6,'08:00','A','Aquinas College','Hale School','UWA'),
(23,6,'09:00','B','Rosmini College','Westlake Boys High School','CCGS'),(24,6,'09:00','C',"King's College",'Melbourne High School','UWA'),
(25,6,'10:00','D','Trinity Grammar School','Scotch College','CCGS'),(26,6,'10:00','A','Kristin School','Shore School','UWA'),
(27,6,'11:00','B','Christ Church Grammar School','Newington College','CCGS'),(28,6,'11:00','C','The Scots College','Wesley College','UWA'),
(29,6,'12:00','A','Rangitoto College','Aquinas College','CCGS'),(30,6,'12:00','D',"Christchurch Boys' High School",'Sacred Heart College','UWA'),
(31,6,'13:00','B','Westlake Boys High School','Knox Grammar School','CCGS'),(32,6,'13:00','C',"Tauranga Boys' College","King's College",'UWA'),
(33,6,'14:00','A','Hale School','Kristin School','CCGS'),(34,6,'14:00','D','Scotch College',"St Joseph's College",'UWA'),
(35,6,'15:00','B','Christ Church Grammar School','Rosmini College','CCGS'),(36,6,'15:00','C','Melbourne High School','The Scots College','UWA'),
(37,6,'16:00','D','Sacred Heart College','Trinity Grammar School','CCGS'),(38,6,'16:00','A','Shore School','Rangitoto College','UWA'),
(39,6,'17:00','B','Knox Grammar School','Newington College','CCGS'),(40,6,'17:00','C','Wesley College',"Tauranga Boys' College",'UWA')]
for k,d,tm,g,a,b,v in rows:
 assert a in G[g] and b in G[g],(k,a,b,g)
 add(k,d,tm,'Group '+g,a,b,v)
for grp in 'ABCD':
 pairs={tuple(sorted((r['a'],r['b']))) for r in M if r['stage']=='Group '+grp}
 assert len(pairs)==10,grp
# Verified bracket from user's full uploaded screenshot.
playoffs=[
(41,7,'08:00','5th pool','5B','5C','CCGS'),(42,7,'08:00','5th pool','5A','5D','UWA'),
(43,7,'09:00','Round of 16 — 1','2B','3D','CCGS'),(44,7,'09:00','Round of 16 — 2','1A','4C','UWA'),
(45,7,'10:15','Round of 16 — 3','2C','3B','CCGS'),(46,7,'10:15','Round of 16 — 4','1D','4A','UWA'),
(47,7,'11:30','Round of 16 — 5','1B','4D','CCGS'),(48,7,'11:30','Round of 16 — 6','2A','3C','UWA'),
(49,7,'12:45','Round of 16 — 7','1C','4B','CCGS'),(50,7,'12:45','Round of 16 — 8','2D','3A','UWA'),
(51,7,'14:00','QF1 (1–8)','Winner R16-1','Winner R16-2','CCGS'),(52,7,'14:00','QF1 (9–16)','Loser R16-1','Loser R16-2','UWA'),
(53,7,'15:15','QF2 (1–8)','Winner R16-3','Winner R16-4','CCGS'),(54,7,'15:15','QF2 (9–16)','Loser R16-3','Loser R16-4','UWA'),
(55,7,'16:30','QF3 (1–8)','Winner R16-5','Winner R16-6','CCGS'),(56,7,'16:30','QF3 (9–16)','Loser R16-5','Loser R16-6','UWA'),
(57,7,'17:45','QF4 (1–8)','Winner R16-7','Winner R16-8','CCGS'),(58,7,'17:45','QF4 (9–16)','Loser R16-7','Loser R16-8','UWA'),
(59,7,'19:00','5th pool','5B','5D','CCGS'),(60,7,'19:00','5th pool','5A','5C','UWA'),
(61,8,'08:00','5th pool','5A','5B','CCGS'),(62,8,'08:00','5th pool','5C','5D','UWA'),
(63,8,'09:00','13–16 SF2','Loser 9–16 QF3','Loser 9–16 QF4','CCGS'),(64,8,'09:00','13–16 SF1','Loser 9–16 QF1','Loser 9–16 QF2','UWA'),
(65,8,'10:15','9–12 SF2','Winner 9–16 QF3','Winner 9–16 QF4','CCGS'),(66,8,'10:15','9–12 SF1','Winner 9–16 QF1','Winner 9–16 QF2','UWA'),
(67,8,'11:30','5–8 SF2','Loser QF3','Loser QF4','CCGS'),(68,8,'11:30','5–8 SF1','Loser QF1','Loser QF2','UWA'),
(69,8,'12:45','1–4 SF1','Winner QF1','Winner QF2','CCGS'),(70,8,'12:45','5th pool placement','3rd 5th pool','4th 5th pool','UWA'),
(71,8,'14:00','1–4 SF2','Winner QF3','Winner QF4','CCGS'),(72,8,'14:00','15th place','Loser 13–16 SF1','Loser 13–16 SF2','UWA'),
(73,8,'15:15','5th pool placement','1st 5th pool','2nd 5th pool','CCGS'),(74,8,'15:15','13th place','Winner 13–16 SF1','Winner 13–16 SF2','UWA'),
(75,9,'07:30','7th place','Loser 5–8 SF1','Loser 5–8 SF2','CCGS'),(76,9,'07:30','11th place','Loser 9–12 SF1','Loser 9–12 SF2','UWA'),
(77,9,'08:45','5th place','Winner 5–8 SF1','Winner 5–8 SF2','CCGS'),(78,9,'08:45','9th place','Winner 9–12 SF1','Winner 9–12 SF2','UWA'),
(79,9,'10:00','3rd place','Loser Semifinal 1','Loser Semifinal 2','CCGS'),(80,9,'11:15','1st place','Winner Semifinal 1','Winner Semifinal 2','CCGS')]
for r in playoffs:add(*r)
assert len(M)==80

def logistic(x):return 1/(1+np.exp(-np.clip(x,-35,35)))
# vectorised simulation of group ranking and the top-16 classification bracket.
def run(n=250000,seed=20261122,scenario='base',head=False):
    rng=np.random.default_rng(seed)
    mu=np.array([t[2] for t in T]); sd=np.array([t[3] for t in T]);
    if scenario=='high_turnover':sd=sd*1.5
    if scenario in ('WA_more_competitive','WA_less_competitive'):
      m=.4 if scenario=='WA_more_competitive' else -.4
      for name in ['Aquinas College','Hale School']:mu[IDX[name]]+=m
    latent=rng.normal(mu,sd,(n,len(T))).astype(np.float32)
    ids={g:np.array([IDX[x] for x in G[g]],np.int16) for g in 'ABCD'}
    order={}; ptsA={};wins_pool={}
    for g in 'ABCD':
      zz=ids[g]; pos={q:j for j,q in enumerate(zz)}
      pts=np.zeros((n,5),dtype=np.int16); score_diff=np.zeros((n,5),np.float32)
      for game in M[:40]:
        if game['stage']!='Group '+g:continue
        a=pos[IDX[game['a']]]; b=pos[IDX[game['b']]]
        d=latent[:,zz[a]]-latent[:,zz[b]]
        pdraw=.095*np.exp(-.75*np.abs(d))
        u=rng.random(n); draw=u<pdraw
        awin=(u>=pdraw)&(u<pdraw+(1-pdraw)*logistic(d))
        bwin=~(draw|awin)
        pts[:,a]+=2*awin+draw;pts[:,b]+=2*bwin+draw
        # Margin proxy, not actual goal scoring. Random GD used for points tie-breaks.
        mag=1+rng.poisson(.9+np.abs(d)*.6,n)
        delta=mag*(awin.astype(np.int8)-bwin.astype(np.int8))
        score_diff[:,a]+=delta;score_diff[:,b]-=delta
      # Official tie-break may differ; deterministic random last resort.
      tie=rng.random((n,5))
      sortscore=pts*100+score_diff+tie*.01
      order[g]=zz[np.argsort(-sortscore,axis=1)]
      if g=='A':ptsA=pts
    rangi=IDX['Rangitoto College']; rr=np.argmax(order['A']==rangi,axis=1)+1
    scenmask={2:(rr==2),3:(rr==3)}
    def matchup(a,b):
      pa=logistic(latent[np.arange(n),a]-latent[np.arange(n),b]); a_w=rng.random(n)<pa
      return np.where(a_w,a,b).astype(np.int16),np.where(a_w,b,a).astype(np.int16)
    # 1–8 round of 16 winner/loser pair in exact fixture order
    bs=[('B',2,'D',3),('A',1,'C',4),('C',2,'B',3),('D',1,'A',4),('B',1,'D',4),('A',2,'C',3),('C',1,'B',4),('D',2,'A',3)]
    w16=[];l16=[];plr16=[]
    for a,ar,b,br in bs:
      aa=order[a][:,ar-1]; bb=order[b][:,br-1]
      w,l=matchup(aa,bb);w16.append(w);l16.append(l);plr16.append((aa,bb))
    qw=[];ql=[];pw=[];pl=[]
    for i in range(4):
      w,l=matchup(w16[2*i],w16[2*i+1]);qw.append(w);ql.append(l)
      w2,l2=matchup(l16[2*i],l16[2*i+1]);pw.append(w2);pl.append(l2)
    # Tue 13-16, 9-12, 5-8, 1-4 semis in pairs 1+2 and 3+4.
    semifinals={}
    for bracket,pairs in [('13–16',pl),('9–12',pw),('5–8',ql),('1–4',qw)]:
      semifinals[bracket]=[matchup(pairs[0],pairs[1]),matchup(pairs[2],pairs[3])]
    # classifications (13/15 both on Tue), 9/11, 5/7, 3/1 on Wed
    place=np.zeros(n,dtype=np.int8)
    for category,winplace,loseplace in [('13–16',13,15),('9–12',9,11),('5–8',5,7),('1–4',1,3)]:
      a=semifinals[category]
      for offset,who in [(winplace,0),(loseplace,1)]:
        w,l=matchup(a[0][who],a[1][who]);
        place[w==rangi]=offset
        place[l==rangi]=offset+1
    # 5th pool classification 17-20, for fully specified overall ranks.
    fifth=[order[g][:,4] for g in 'ABCD']
    # Simulation of 5th-pool league is not needed for 2/3 conditioned output.
    group_pct={str(i):round(100*np.mean(rr==i),2) for i in range(1,6)}
    result=dict(n=n,seed=seed,scenario=scenario,groupA_finish_pct=group_pct,ratings=[dict(group=g,team=nm,mean=m,sd=s,evidence=e,source=u) for g,nm,m,s,e,u in T],source=BASE)
    result['all_pool_rank_pct'] = {g:{name:{str(k):round(100*float(np.mean(order[g][:,k-1]==IDX[name])),2) for k in range(1,6)} for name in G[g]} for g in 'ABCD'}
    result['head_to_head']={name:round(float(100*np.mean(logistic(latent[:,rangi]-latent[:,i]))),1) for i,name in enumerate(NAMES) if i!=rangi}
    result['conditional']={}
    for rank in (2,3):
      mask=scenmask[rank];den=int(mask.sum()); ri16=5 if rank==2 else 7; qi=2 if rank==2 else 3
      opponent=plr16[ri16][1] if rank==2 else plr16[ri16][0]  # rank 2=2A vs 3C; rank3=2D vs 3A
      oc=Counter(NAMES[x] for x in opponent[mask]); r16_win=(w16[ri16]==rangi)&mask
      r16_los=(l16[ri16]==rangi)&mask
      stage2_win=r16_win&(qw[qi]==rangi); stage2_los=r16_win&(ql[qi]==rangi)
      stage9_win=r16_los&(pw[qi]==rangi);stage9_los=r16_los&(pl[qi]==rangi)
      def pct(m):return round(100*float(np.count_nonzero(m))/den,2)
      # Tuesday stage game probabilities, conditional on rank
      slots={'G63 Tue 09:00 Perth / 14:00 NZ':pct(stage9_los),'G65 Tue 10:15 Perth / 15:15 NZ':pct(stage9_win),
      'G67 Tue 11:30 Perth / 16:30 NZ':pct(stage2_los),'G71 Tue 14:00 Perth / 19:00 NZ':pct(stage2_win)}
      # Tuesday additional final game after 13-16 SF2. 5th/9th/1st placement next day.
      t63=semifinals['13–16'][1]
      p74=stage9_los&(t63[0]==rangi);p72=stage9_los&(t63[1]==rangi)
      slots['G72 Tue 14:00 Perth / 19:00 NZ']=pct(p72)
      slots['G74 Tue 15:15 Perth / 20:15 NZ']=pct(p74)
      # Wed stage
      t67=semifinals['5–8'][1];t65=semifinals['9–12'][1];t71=semifinals['1–4'][1]
      wed={'G75 Wed 07:30 Perth / 12:30 NZ':pct(stage2_los&(t67[1]==rangi)),
           'G76 Wed 07:30 Perth / 12:30 NZ':pct(stage9_win&(t65[1]==rangi)),
           'G77 Wed 08:45 Perth / 13:45 NZ':pct(stage2_los&(t67[0]==rangi)),
           'G78 Wed 08:45 Perth / 13:45 NZ':pct(stage9_win&(t65[0]==rangi)),
           'G79 Wed 10:00 Perth / 15:00 NZ':pct(stage2_win&(t71[1]==rangi)),
           'G80 Wed 11:15 Perth / 16:15 NZ':pct(stage2_win&(t71[0]==rangi))}
      placements={str(i):pct((place==i)&mask) for i in range(1,17) if np.any(place[mask]==i)}
      result['conditional'][str(rank)]={'count':den,'opponents':[{ 'team':nm,'pct':round(100*c/den,2)} for nm,c in oc.most_common()],
      'first_game':48 if rank==2 else 50,'first_opponent_rank':'3C' if rank==2 else '2D',
      'first_win_pct':pct(r16_win),'monday_second_games':[55,56] if rank==2 else [57,58],
      'monday_second_win_bracket_pct':pct(r16_win),
      'monday_second_classification_pct':pct(r16_los),
      'tuesday_slots':slots,'wednesday_slots':wed,'placement_pct':placements,
      'top8_pct':pct(r16_win),'top4_pct':pct(stage2_win),
      'monday_second_opponents_if_first_win':[{'team':nm,'pct':round(100*c/max(int(r16_win.sum()),1),2)} for nm,c in Counter(NAMES[x] for x in w16[4 if rank==2 else 6][r16_win]).most_common()],
      'monday_second_opponents_if_first_loss':[{'team':nm,'pct':round(100*c/max(int(r16_los.sum()),1),2)} for nm,c in Counter(NAMES[x] for x in l16[4 if rank==2 else 6][r16_los]).most_common()],
      'tuesday_13_16_pct':pct(stage9_los),'wed_play_pct':pct(~stage9_los &mask)}
    return result

if __name__=='__main__':
 results=run();sens={s:run(n=90000,seed=20261123+i,scenario=s) for i,s in enumerate(['high_turnover','WA_more_competitive','WA_less_competitive'])}
 data={'baseline':results,'sensitivity':sens,'fixture':M,'generated_at':'2026-11-22'}
 (OUT/'Rangitoto_2026_Final_Draw_Model_Results.json').write_text(json.dumps(data,indent=2))
 print('Pool:',results['groupA_finish_pct'])
 for i in (2,3):
  z=results['conditional'][str(i)]
  print('Rangi',i,'first win',z['first_win_pct'],'top4',z['top4_pct'],'opponents',z['opponents'],'Tue',z['tuesday_slots'],'Wed',z['wednesday_slots'])
 print('Sensitivity:',{x:z['groupA_finish_pct'] for x,z in sens.items()})
