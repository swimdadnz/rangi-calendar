/* Published pool + playoff statistics. Automatically rebuilt on results.csv commits.
   No network writes, scores do not depend on unpublished phone drafts. */
(function(){
 'use strict';
 const root=document.getElementById('statsRows');if(!root)return;
 const filter=document.getElementById('statsPool'),metric=document.getElementById('statsMetric');
 const sourceLabel=document.getElementById('statsSource'),summary=document.getElementById('statsSummary'),detail=document.getElementById('statsDetail');
 let source=window.RANGI_SITE_DATA||{},selected=null;
 const text=(name,kind,value)=>{const e=document.createElement(name);if(kind)e.className=kind;if(value!==undefined&&value!==null)e.textContent=String(value);return e;};
 const finite=v=>typeof v==='number'&&Number.isFinite(v);
 const num=(v,d=1)=>finite(v)?v.toFixed(d):'—';
 const signed=(v,d=1)=>finite(v)?(v>0?'+':'')+v.toFixed(d):'—';
 const order={adj_net:-1,gd_per_game:-1,gf_per_game:-1,ga_per_game:1,attack_index:-1,defence_index:-1,goal_share:-1,strength_of_schedule:-1};
 const name=t=>t.school+(t.is_melbourne?'*':'');
 const wdl=t=>`${t.wins}–${t.draws}–${t.losses}`;
 function teamRows(){
  const pool=source.pool_statistics||{};
  return (pool.teams||[]).filter(t=>t.played>0&&(filter.value==='all'||t.group===filter.value));
 }
 function selectedMetric(t){const v=t[metric.value];return finite(v)?v:(order[metric.value]<0?-Infinity:Infinity);}
 function addKeyValue(container,label,value){const div=text('div','stats-mini');div.append(text('span','stats-mini-label',label),text('strong','',value));container.append(div);}
 function showDetails(team){
  selected=team.school;detail.replaceChildren();detail.hidden=false;
  const pool=source.pool_statistics||{};
  detail.append(text('h3','',name(team)+' · Group '+team.group));
  const subtitle=text('p','',
    `Pool ${team.pool_wins??0}–${team.pool_draws??0}–${team.pool_losses??0} (classified ${team.classified_position}); `+
    `playoffs ${team.playoff_wins??0}–${team.playoff_draws??0}–${team.playoff_losses??0}. `+
    `Adjusted goal difference against an average team: ${signed(team.adj_net,2)}.`);
  detail.append(subtitle);
  const ul=text('div','stats-fixture-list');
  const observed=new Map((pool.matches||[]).map(m=>[Number(m.game),m]));
  const poolFixtures=(source.fixtures||[]).filter(f=>f.game<=40&&
      (f.light_caps===team.school||f.dark_caps===team.school));
  function addMatch(g,opponent,m,stage){
    const card=text('div','stats-fixture-item');
    const left=text('span','',`G${g} · ${opponent} · ${stage}`);
    if(m){
      const ours=m.light===team.school?Number(m.light_score):Number(m.dark_score);
      const theirs=m.light===team.school?Number(m.dark_score):Number(m.light_score);
      card.append(left,text('strong','',`${ours}–${theirs}  ${ours>theirs?'W':ours===theirs?'D':'L'}`));
    }else card.append(left,text('strong','','Awaiting result'));
    ul.append(card);
  }
  for(const f of poolFixtures){
    const opponent=f.light_caps===team.school?f.dark_caps:f.light_caps;
    addMatch(f.game,opponent,observed.get(Number(f.game)),`Group ${team.group}`);
  }
  for(const m of (pool.matches||[]).filter(x=>x.phase==='Playoff'&&
      (x.light===team.school||x.dark===team.school)).sort((a,b)=>a.game-b.game)){
    const opponent=m.light===team.school?m.dark:m.light;
    addMatch(m.game,opponent,m,m.stage||'Playoff');
  }
  detail.append(ul);
  const close=text('button','stats-close','Close match details');
  close.type='button';close.addEventListener('click',()=>{selected=null;detail.hidden=true;detail.replaceChildren();});detail.append(close);
 }
 function render(){
  const pool=source.pool_statistics||{},all=pool.teams||[];
  const count=Number(pool.game_count)||0;
  const poolCount=Number(pool.pool_game_count??count)||0;
  const playoffCount=Number(pool.playoff_game_count)||0;
  const unresolved=Number(pool.unresolved_game_count)||0;
  sourceLabel.textContent=`Published results only · ${poolCount}/40 pool matches · ${playoffCount} playoff matches included`+
    (unresolved?` · ${unresolved} reported playoff result(s) excluded until both teams are identified`:``)+
    ` · strength estimates recalculate after each published result`;
  summary.replaceChildren();
  const sc=(all.length===20?all:[]).filter(t=>t.played>0);
  addKeyValue(summary,'Pool games',`${poolCount} / 40`);
  addKeyValue(summary,'Playoff games',`${playoffCount} included`);
  addKeyValue(summary,'Teams with results',`${sc.length} / 20`);
  const attack=sc.filter(t=>finite(t.gf_per_game)).sort((a,b)=>b.gf_per_game-a.gf_per_game)[0];
  const defence=sc.filter(t=>finite(t.ga_per_game)).sort((a,b)=>a.ga_per_game-b.ga_per_game)[0];
  addKeyValue(summary,'Top attack',attack?`${attack.school.replace(' College','')} · ${num(attack.gf_per_game,1)} GF/G`:'—');
  addKeyValue(summary,'Top defence',defence?`${defence.school.replace(' College','')} · ${num(defence.ga_per_game,1)} GA/G`:'—');
  root.replaceChildren();
  const sorted=teamRows().sort((a,b)=>order[metric.value]*(selectedMetric(a)-selectedMetric(b)) || a.school.localeCompare(b.school));
  if(!sorted.length){root.append(text('p','stats-empty','No published matches are available for the selected group.'));return;}
  sorted.forEach((t,idx)=>{
   const row=text('button','stats-card'+(t.school==='Rangitoto College'?' stats-rangi':'')+(t.is_melbourne?' stats-melbourne':''));
   row.type='button';row.setAttribute('aria-label',`${name(t)}, ${wdl(t)}, view match results and statistics`);
   const rank=text('div','stats-rank',String(idx+1));
   const head=text('div','stats-name');head.append(text('strong','',name(t)),text('span','',`Group ${t.group} · ${t.classified_position}${t.classified_position===1?'st':t.classified_position===2?'nd':t.classified_position===3?'rd':'th'} classified`));
   const w=text('div','stats-field stats-wdl');w.append(text('b','',wdl(t)),text('small','','W–D–L'));
   const gf=text('div','stats-field');gf.append(text('b','',num(t.gf_per_game)),text('small','','GF/Game'));
   const ga=text('div','stats-field');ga.append(text('b','',num(t.ga_per_game)),text('small','','GA/Game'));
   const gd=text('div','stats-field');gd.append(text('b','',signed(t.gd_per_game)),text('small','','GD/Game'));
   const adjusted=text('div','stats-field stats-adjusted');adjusted.append(text('b','',signed(t.adj_net,2)),text('small','','Adjusted GD'));
   const sos=text('div','stats-field');sos.append(text('b','',signed(t.strength_of_schedule,2)),text('small','','Opp. SOS'));
   row.append(rank,head,w,gf,ga,gd,adjusted,sos);
   const highlight=metric.value==='goal_share'?`${num(t.goal_share===null?null:t.goal_share*100,1)}% goal share`:
    metric.value==='attack_index'?`${num(t.attack_index,0)} adjusted attack index`:
    metric.value==='defence_index'?`${num(t.defence_index,0)} adjusted defence index`:
    metric.value==='strength_of_schedule'?`${signed(t.strength_of_schedule,2)} opponent strength`:
    metric.value==='ga_per_game'?`${num(t.ga_per_game)} conceded / game`:
    metric.value==='gf_per_game'?`${num(t.gf_per_game)} goals / game`:
    metric.value==='gd_per_game'?`${signed(t.gd_per_game)} raw GD / game`:
    `${signed(t.adj_net,2)} adjusted GD`;
   row.title=`Ranked by ${highlight}. Tap for results.`;
   const line=text('div','stats-highlight',highlight);row.append(line);
   row.addEventListener('click',()=>{showDetails(t);detail.scrollIntoView({block:'nearest',behavior:'smooth'});});
   root.append(row);
  });
  if(selected){const t=all.find(x=>x.school===selected);if(t)showDetails(t);}
 }
 filter.addEventListener('change',()=>{selected=null;detail.hidden=true;render();});
 metric.addEventListener('change',()=>{selected=null;detail.hidden=true;render();});
 window.addEventListener('rangi:published-data',e=>{if(e.detail&&e.detail.pool_statistics){source=e.detail;render();}});
 window.addEventListener('rangi:stats-open',render);
 render();
})();
