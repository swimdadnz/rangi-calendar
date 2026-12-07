/* Unofficial mobile results entry. No authentication, network writes or API tokens.
   Results are drafts in localStorage until the operator commits results.csv on GitHub. */
(function () {
  'use strict';
  const data = window.RANGI_SITE_DATA || {};
  const fixtures = (data.fixtures || []).slice().sort((a,b) => a.game-b.game);
  const teams = (data.teams || []).slice().sort((a,b) => a.localeCompare(b));
  const groups = data.groups || {};
  const list = document.getElementById('resultsList');
  const tabCalendar = document.getElementById('tabCalendar');
  const tabResults = document.getElementById('tabResults');
  const tabStats = document.getElementById('tabStats');
  const panelCalendar = document.getElementById('panelCalendar');
  const panelResults = document.getElementById('panelResults');
  const panelStats = document.getElementById('panelStats');
  const DRAFT_KEY = 'rangi-waterpolo-results-draft-v1';
  const RESET_KEY = 'rangi-waterpolo-reset-pending-v1';
  const BLANK_CSV = 'game,light_score,dark_score,light_team,dark_team\r\n';
  let pendingReset = null;
  try {
    const savedReset = JSON.parse(localStorage.getItem(RESET_KEY) || 'null');
    if (savedReset && savedReset.originVersion && savedReset.requestedAt) pendingReset=savedReset;
  } catch (_) { /* Storage may not be available */ }

  const published = new Map();
  const edits = {};
  // Approvals are deliberately session-only. Each new correction must be reviewed.
  const approvals = new Map();
  let onlineChecked = false;
  let onlineVersion = data.generated_utc;
  let syncInFlight = false;
  let zone = 'perth';
  let filter = 'all';
  let query = '';
  let staleDraft = false;
  try { zone = localStorage.getItem('rangiTimezone') === 'nz' ? 'nz' : 'perth'; } catch (_) {}
  if (!list || fixtures.length !== 80 || teams.length !== 20) {
    if (list) list.textContent = 'Fixture data unavailable. Run update_feed.py to regenerate site-data.js.';
    return;
  }
  const byId = new Map(fixtures.map(f => [f.game, f]));
  const official = new Map((data.results || []).map(r => [Number(r.game), cleanRecord(r)]));
  for (const [game,r] of official.entries()) published.set(game,r);
  try {
    const stored = JSON.parse(localStorage.getItem(DRAFT_KEY) || 'null');
    if (stored && stored.entries && typeof stored.entries === 'object') {
      for (const [k,v] of Object.entries(stored.entries)) {
        const game = Number(k);
        if (!byId.has(game)) continue;
        const rec = cleanRecord(v);
        if (!sameGameRecord(game, rec, published.get(game) || emptyRecord())) edits[game]=rec;
      }
      staleDraft = !!Object.keys(edits).length && stored.sourceVersion !== data.generated_utc;
    }
  } catch (_) { /* private browsing and disabled storage are fine */ }
  function cleanRecord(r) {
    r = r || {};
    return {
      light_score: String(r.light_score == null ? '' : r.light_score).trim(),
      dark_score: String(r.dark_score == null ? '' : r.dark_score).trim(),
      light_team: String(r.light_team || '').trim(),
      dark_team: String(r.dark_team || '').trim()
    };
  }
  function emptyRecord(){ return {light_score:'',dark_score:'',light_team:'',dark_team:''}; }
  function sameRecord(a,b) {return ['light_score','dark_score','light_team','dark_team'].every(x=>a[x]===b[x]);}
  function sameGameRecord(game,a,b) {return game<=40 ? a.light_score===b.light_score && a.dark_score===b.dark_score : sameRecord(a,b);}
  // A full reset is a deliberate phone-side preview until the empty CSV is
  // committed to GitHub and deployed. Do not show old published scores as local.
  function current(game) {return pendingReset ? emptyRecord() : edits[game] || published.get(game) || emptyRecord();}
  function clearedScore(r) {return r.light_score==='' && r.dark_score==='';}
  function validCorrection(r){return complete(r) || clearedScore(r);}
  function saveReset(){
    try {
      if(pendingReset)localStorage.setItem(RESET_KEY,JSON.stringify(pendingReset));
      else localStorage.removeItem(RESET_KEY);
    }catch (_) {}
  }
  function validScore(v){return /^(0|[1-9][0-9]?)$/.test(v);}
  function complete(r){return validScore(r.light_score) && validScore(r.dark_score);}
  function isDraft(game){return Object.prototype.hasOwnProperty.call(edits,game);}
  function saveDrafts(){
    try {localStorage.setItem(DRAFT_KEY,JSON.stringify({sourceVersion:onlineVersion,entries:edits}));}catch (_) {}
  }
  function hasPublishedScore(game) {
    return complete(published.get(game) || emptyRecord());
  }
  function isCorrection(game) {
    return isDraft(game) && hasPublishedScore(game) &&
      !sameGameRecord(game,edits[game],published.get(game));
  }
  function approvedCorrection(game) {
    const approved = approvals.get(game);
    return !!approved && isCorrection(game) &&
      sameGameRecord(game,approved.local,edits[game]) &&
      sameGameRecord(game,approved.online,published.get(game));
  }
  function editGame(game,field,value){
    if (pendingReset) return; // editing resumes after reset is confirmed or cancelled
    const rec={...current(game),[field]:String(value).trim()};
    approvals.delete(game);
    if (sameGameRecord(game,rec,published.get(game) || emptyRecord())) delete edits[game];
    else edits[game]=rec;
    saveDrafts();
    refreshTeams();
    updateSummary();
    broadcastLocalMatchups();
  }
  function node(tag,cls,text){const n=document.createElement(tag);if(cls)n.className=cls;if(text!=null)n.textContent=text;return n;}
  function fmt(f){
    const stamp=new Date(f.perth_date+'T'+f.perth_time+':00+08:00');
    const tz=zone==='nz'?'Pacific/Auckland':'Australia/Perth';
    const parts=new Intl.DateTimeFormat('en-GB',{timeZone:tz,year:'numeric',month:'2-digit',day:'2-digit',weekday:'short',hour:'2-digit',minute:'2-digit',hour12:false}).formatToParts(stamp);
    const x=Object.fromEntries(parts.map(v=>[v.type,v.value]));
    return {dateKey:x.year+'-'+x.month+'-'+x.day,day:x.weekday+' '+Number(x.day)+' '+new Intl.DateTimeFormat('en-GB',{timeZone:tz,month:'long'}).format(stamp)+' '+x.year,
      time:x.hour+':'+x.minute};
  }
  function makeStanding(teamList,games,scoreFor=current) {
    if (!teamList || !games.length || !games.every(g => complete(scoreFor(g.game) || emptyRecord()))) return null;
    const st = new Map(teamList.map(t=>[t,{team:t,points:0,gf:0,ga:0}]));
    for (const f of games) {
      const r=scoreFor(f.game);
      const a=Number(r.light_score),b=Number(r.dark_score);
      const left=st.get(f.light_caps),right=st.get(f.dark_caps);
      if (!left || !right)return null;
      left.gf+=a;left.ga+=b;right.gf+=b;right.ga+=a;
      left.points+=a>b?3:a===b?2:1;right.points+=b>a?3:a===b?2:1;
    }
    const ordered=[...st.values()].sort((a,b)=>b.points-a.points || (b.gf-b.ga)-(a.gf-a.ga) || b.gf-a.gf || a.team.localeCompare(b.team));
    // The public generator also declines to infer a rank on exact points/GD
    // ties. Do not show an apparently known matchup from a guessed tie-break.
    // Melbourne High School is administratively classified fifth in Group C.
    // Preserve the match results and sporting form; only adjust knockout seeding.
    if(teamList.includes('Melbourne High School')){
      const candidate=ordered.find(t=>t.team==='Melbourne High School');
      if(candidate){ordered.splice(ordered.indexOf(candidate),1);ordered.push(candidate);}
    }
    return ordered.map(x=>ordered.filter(y=>y.points===x.points && (y.gf-y.ga)===(x.gf-x.ga)).length===1 ? x.team : '');
  }
  const route = {
    51:[['W',44],['W',43]],52:[['L',44],['L',43]],53:[['W',46],['W',45]],54:[['L',46],['L',45]],
    55:[['W',47],['W',48]],56:[['L',47],['L',48]],57:[['W',49],['W',50]],58:[['L',49],['L',50]],
    63:[['L',56],['L',58]],64:[['L',52],['L',54]],65:[['W',56],['W',58]],66:[['W',52],['W',54]],
    67:[['L',55],['L',57]],68:[['L',51],['L',53]],69:[['W',51],['W',53]],71:[['W',55],['W',57]],
    72:[['L',64],['L',63]],74:[['W',64],['W',63]],75:[['L',68],['L',67]],76:[['L',66],['L',65]],
    77:[['W',68],['W',67]],78:[['W',66],['W',65]],79:[['L',69],['L',71]],80:[['W',69],['W',71]]
  };
  // Official classifications in site-data are generated from the same
  // official_ranks.csv used for the public calendar and subscription feed.
  // In a fully published pool, use the published bracket, not old phone drafts.
  // In an incomplete pool, local drafts can preview unconfirmed positions;
  // explicit organiser positions still take precedence over that preview.
  function officialPositions(group){
    const records=data.official_ranks || [];
    const out={};
    if(Array.isArray(records)){
      for(const row of records){
        if(row && row.group===group && /^[1-5]$/.test(String(row.rank)) &&
           (groups[group]||[]).includes(row.team))out[Number(row.rank)]=row.team;
      }
    }else if(records && typeof records==='object'){
      const src=records[group]||{};
      for(const [rank,team] of Object.entries(src)){
        if(/^[1-5]$/.test(rank) && (groups[group]||[]).includes(team))out[Number(rank)]=team;
      }
    }
    return out;
  }
  function rankedPool(group){
    const groupGames=fixtures.filter(f=>f.stage==='Group '+group);
    const publishedComplete=groupGames.length===10 &&
      groupGames.every(f=>complete(published.get(f.game)||emptyRecord()));
    // Once the GitHub deployment contains the complete pool, use those
    // published positions until a new result is actually published.
    const scoreFor=publishedComplete
      ? (game=>published.get(game)||emptyRecord()) : current;
    const result=makeStanding(groups[group],groupGames,scoreFor);
    const ranked=result ? result.slice() : ['','','','',''];
    if(publishedComplete){
      // Source-of-truth positions from the Python resolver also reflect
      // organiser overrides, including administrative classification changes.
      const known=(data.pool_positions||{})[group]||{};
      for(let rank=1;rank<=5;rank++){
        if(Object.prototype.hasOwnProperty.call(known,String(rank))){
          ranked[rank-1]=known[String(rank)];
        }
      }
    }
    // Explicit organiser ranks always override any scoring-based position.
    // Remove the team from a displaced rank rather than showing it twice.
    const priority=officialPositions(group);
    for(const [pos,team] of Object.entries(priority)){
      for(let i=0;i<ranked.length;i++)if(ranked[i]===team)ranked[i]='';
      ranked[Number(pos)-1]=team;
    }
    return ranked;
  }
  function resolveAll(){
    const ranks={};
    for (const group of 'ABCD') ranks[group]=rankedPool(group);
    const slots = {};
    function seed(v) {
      const m=/^([1-5])([ABCD])$/.exec(v);
      return m && ranks[m[2]] ? ranks[m[2]][Number(m[1])-1] : '';
    }
    function resultTeam(game,side){
      const f=byId.get(game);if(!f)return '';
      const match=slots[game];
      if (!match || !complete(current(game)))return '';
      const r=current(game),diff=Number(r.light_score)-Number(r.dark_score);
      if (diff===0)return '';
      return side==='W'?(diff>0?match.light:match.dark):(diff<0?match.light:match.dark);
    }
    for(const f of fixtures){
      const g=f.game,rec=current(g);
      let left=g<=40?f.light_caps:seed(f.light_caps);
      let right=g<=40?f.dark_caps:seed(f.dark_caps);
      if(route[g]){
        left=resultTeam(route[g][0][1],route[g][0][0]);
        right=resultTeam(route[g][1][1],route[g][1][0]);
      }
      // Scores with explicitly selected playoff schools may fill unknown
      // slots, but cannot replace an already-known organiser bracket seed.
      if(g>40){
        if(rec.light_team && !left)left=rec.light_team;
        if(rec.dark_team && !right)right=rec.dark_team;
      }
      slots[g]={light:left,dark:right,placeholderLight:f.light_caps,placeholderDark:f.dark_caps};
    }
    const fifth=[41,42,59,60,61,62].map(id=>byId.get(id));
    if(fifth.every(f=>complete(current(f.game)) && slots[f.game].light && slots[f.game].dark)){
      const fifthTeams='ABCD'.map(group=>ranks[group] ? ranks[group][4] : '').filter(Boolean);
      if(fifthTeams.length===4){
        const mapped=fifth.map(f=>({...f,light_caps:slots[f.game].light,dark_caps:slots[f.game].dark}));
        const order=makeStanding(fifthTeams,mapped);
        if(order){
          for(const [id,li,ri] of [[70,2,3],[73,0,1]]){
            const rec=current(id);slots[id]={...slots[id],light:rec.light_team||order[li],dark:rec.dark_team||order[ri]};
          }
        }
      }
    }
    return {slots,ranks};
  }
  // The wall calendar can preview inferred opponents from unsent phone scores,
  // but that preview is always marked LOCAL DRAFT. Published probabilities are
  // never recomputed in the browser; GitHub remains the public source of truth.
  function broadcastLocalMatchups(){
    const byGame={};
    if(!pendingReset && Object.keys(edits).length){
      const slots=resolveAll().slots;
      for(const fixture of fixtures){
        if(fixture.game<=40)continue;
        const m=slots[fixture.game]||{};
        if(m.light==='Rangitoto College' && m.dark && m.dark!=='Rangitoto College'){
          byGame[fixture.game]={game:fixture.game,opponent:m.dark,light:m.light,dark:m.dark};
        }else if(m.dark==='Rangitoto College' && m.light && m.light!=='Rangitoto College'){
          byGame[fixture.game]={game:fixture.game,opponent:m.light,light:m.light,dark:m.dark};
        }
      }
    }
    window.dispatchEvent(new CustomEvent('rangi:local-matchups',{detail:{byGame}}));
  }
  let resolved=resolveAll();
  function getFixtureStatus(game){
    if(pendingReset)return ['reset','Blank on this phone - online reset pending'];
    const rec=current(game);
    if(isCorrection(game)) return approvedCorrection(game)
      ? ['reviewed',clearedScore(rec)?'Removal approved for export':'Correction approved for export']
      : ['conflict',clearedScore(rec)?'Remove published score - review':'Published score differs - review'];
    if(isDraft(game)) return complete(rec)
      ? ['draft',onlineChecked?'Awaiting publication':'Local draft - not yet online']
      : ['draft','Incomplete local draft'];
    if(complete(rec)) return ['published',onlineChecked?'Confirmed online':'Published result'];
    return ['missing','Awaiting result'];
  }
  function describeScore(rec,game){
    if(clearedScore(rec))return 'BLANK (remove result)';
    const score=rec.light_score+' - '+rec.dark_score;
    if(game<=40)return score+' (light - dark)';
    return score+' ('+(rec.light_team||'light team unknown')+' / '+(rec.dark_team||'dark team unknown')+')';
  }
  function updateReview(card,game){
    const el=card.querySelector('.fixture-reconcile');
    if(!el)return;
    el.replaceChildren();
    if(!isCorrection(game))return;
    const local=edits[game],online=published.get(game);
    el.append(node('p','reconcile-compare','Online: '+describeScore(online,game)+'  |  This phone: '+describeScore(local,game)));
    if(approvedCorrection(game)){
      el.append(node('p','reconcile-help','You approved this correction for export. The public calendar still shows the online score until you commit and deployment finishes.'));
    }else{
      el.append(node('p','reconcile-help','These scores differ. Review the two versions before exporting. Fields remain editable.'));
    }
    const actions=node('div','reconcile-actions');
    const useOnline=node('button','reconcile-use','Use online score');
    useOnline.type='button';useOnline.dataset.resolve='online';useOnline.dataset.game=String(game);
    const keepLocal=node('button','reconcile-keep',clearedScore(local)?'Approve removal':'Keep my correction');
    keepLocal.type='button';keepLocal.dataset.resolve='local';keepLocal.dataset.game=String(game);
    actions.append(useOnline,keepLocal);el.append(actions);
  }
  function updateSummary(){
    const recorded=fixtures.filter(f=>complete(current(f.game))).length;
    const draft=Object.keys(edits).length;
    const conflict=fixtures.filter(f=>isCorrection(f.game)&&!approvedCorrection(f.game)).length;
    const pending=fixtures.filter(f=>isDraft(f.game)&&!hasPublishedScore(f.game)).length;
    const confirmed=pendingReset?0:fixtures.filter(f=>complete(published.get(f.game)||emptyRecord())&&!isDraft(f.game)).length;
    const box=document.getElementById('resultsSummary');
    box.replaceChildren();
    const fragments=[['Results shown',recorded+' / 80'],['Confirmed online',String(confirmed)],['Local changes',String(draft)],['Needs review',String(conflict)]];
    for(const [name,val] of fragments){const el=node('div','result-count');el.append(node('strong','',val),node('span','',name));box.append(el);}
    if(pendingReset){box.append(node('p','reset-pending-warning','ALL-SCORES RESET PENDING: This phone shows blanks, but the public calendar may still have old scores. Commit the downloaded blank results.csv to GitHub, wait for Actions deployment, then tap Check & sync online scores.'));}
    if(staleDraft&&draft&&!pendingReset) {box.append(node('p','draft-warning','This phone has local edits from an earlier publication. Select Check & sync online scores before exporting.'));}
    if(onlineChecked&&pending){box.append(node('p','pending-note',pending+' local game(s) are not yet confirmed online. The public calendar does not reflect these scores. If you just committed to GitHub, allow deployment to finish and check again.'));}
    if(conflict) {box.append(node('p','conflict-note',conflict+' score conflict(s) need a choice before export. To review them quickly, choose Needs review in the filter.'));}
    document.getElementById('discardDraft').disabled=draft===0 || !!pendingReset;
    document.getElementById('cancelReset').hidden=!pendingReset;
    for(const el of list.querySelectorAll('.fixture-card')){
      const game=Number(el.dataset.game),state=getFixtureStatus(game);
      el.classList.toggle('has-draft',isDraft(game));
      el.classList.toggle('has-conflict',isCorrection(game)&&!approvedCorrection(game));
      const status=el.querySelector('.fixture-status');status.className='fixture-status '+state[0];status.textContent=state[1];
      updateReview(el,game);
    }
  }
  function scoreInput(game,field,value,side){
    const box=node('div','score-control');
    const label=node('label','score-label',side+' score');
    const inp=node('input','score-input');
    inp.type='number';inp.min='0';inp.max='99';inp.step='1';inp.inputMode='numeric';inp.pattern='[0-9]*';
    inp.placeholder='-';inp.dataset.game=String(game);inp.dataset.field=field;inp.value=value;inp.disabled=!!pendingReset;
    inp.setAttribute('aria-label','Game '+game+' '+side+' cap final score');
    label.append(inp);box.append(label);return box;
  }
  function sideBlock(f,side,match,rec){
    const left=side==='light',field=left?'light_team':'dark_team';
    const literal=left?f.light_caps:f.dark_caps;
    const actual=left?match.light:match.dark;
    const box=node('div','fixture-side '+(left?'light':'dark'));
    box.append(node('span','caps-label '+(left?'caps-light':'caps-dark'),left?'LIGHT CAPS':'DARK CAPS'));
    const label=node('div','fixture-team-label',actual || literal);
    label.dataset.side=side;label.dataset.game=String(f.game);box.append(label);
    if(f.game>40){
      const hint=node('span','fixture-placeholder',actual?'Draw: '+literal+' | Suggested: '+actual:'Draw: '+literal+' | Actual school not yet known');
      hint.dataset.side=side;hint.dataset.game=String(f.game);box.append(hint);
      const select=node('select','fixture-team-select');select.dataset.game=String(f.game);select.dataset.field=field;
      select.setAttribute('aria-label','Game '+f.game+' '+side+' cap school');
      const empty=node('option','','Select actual school');empty.value='';select.append(empty);
      for(const team of teams){const opt=node('option','',team);opt.value=team;select.append(opt);}
      select.value=rec[field]||'';select.disabled=!!pendingReset;
      box.append(select);
    }
    box.append(scoreInput(f.game,left?'light_score':'dark_score',left?rec.light_score:rec.dark_score,side));
    return box;
  }
  function card(f,match){
    const rec=current(f.game),el=node('article','fixture-card');el.dataset.game=String(f.game);
    const head=node('div','fixture-head');
    const meta=node('div','fixture-meta');
    meta.append(node('strong','fixture-no','G'+f.game),node('span','fixture-stage',f.stage));
    const clock=fmt(f);const dat=node('div','fixture-clock',clock.time+' '+(zone==='nz'?'NZDT':'AWST')+'  /  '+f.venue);
    head.append(meta,dat);el.append(head);
    const sides=node('div','fixture-sides');sides.append(sideBlock(f,'light',match,rec),node('span','fixture-score-separator','-'),sideBlock(f,'dark',match,rec));
    el.append(sides);
    const foot=node('div','fixture-foot');const state=getFixtureStatus(f.game);
    foot.append(node('span','fixture-status '+state[0],state[1]));
    if(f.game>40)foot.append(node('span','fixture-foot-hint','Confirm both schools for playoff results'));
    if (!pendingReset && (rec.light_score!==''||rec.dark_score!=='')){
      const clear=node('button','fixture-clear-score','Clear this game score');
      clear.type='button';clear.dataset.clearGame=String(f.game);
      foot.append(clear);
    }
    el.append(foot,node('div','fixture-reconcile'));
    return el;
  }
  function visible(f,match){
    const rec=current(f.game),isRangi=f.game<=40?(f.light_caps==='Rangitoto College'||f.dark_caps==='Rangitoto College'):
      (match.light==='Rangitoto College'||match.dark==='Rangitoto College'||
       (data.events||[]).some(e=>(e.games||[]).includes(f.game)));
    if(filter==='rangi'&&!isRangi)return false;
    if(filter==='pool'&&f.game>40)return false;
    if(filter==='finals'&&f.game<=40)return false;
    if(filter==='scored'&&!complete(rec))return false;
    if(filter==='unscored'&&complete(rec))return false;
    if(filter==='review'&&(!isCorrection(f.game)||approvedCorrection(f.game)))return false;
    if(!query)return true;
    const text=['g'+f.game,'game '+f.game,f.stage,f.venue,f.light_caps,f.dark_caps,match.light,match.dark].join(' ').toLowerCase();
    return text.includes(query);
  }
  function renderList(){
    resolved=resolveAll();list.replaceChildren();let count=0,lastDay='',holder=null;
    for(const f of fixtures){
      const match=resolved.slots[f.game];if(!visible(f,match))continue;
      const date=fmt(f);count++;
      if(date.dateKey!==lastDay){
        const sec=node('section','fixture-day-group');
        sec.append(node('h3','fixture-day-label',date.day));
        holder=node('div','fixture-day-cards');sec.append(holder);list.append(sec);lastDay=date.dateKey;
      }
      holder.append(card(f,match));
    }
    if(!count)list.append(node('p','results-empty','No games match these filters.'));
    document.getElementById('resultsShowing').textContent=count+' of 80 fixtures';
    const nz=document.getElementById('resultsTZnz'),perth=document.getElementById('resultsTZperth');
    nz.classList.toggle('active',zone==='nz');perth.classList.toggle('active',zone==='perth');
    nz.setAttribute('aria-pressed',String(zone==='nz'));perth.setAttribute('aria-pressed',String(zone==='perth'));
    updateSummary();
    broadcastLocalMatchups();
  }
  function refreshTeams(){
    resolved=resolveAll();
    for(const el of list.querySelectorAll('.fixture-card')){
      const id=Number(el.dataset.game);if(id<=40)continue;
      const f=byId.get(id),rec=current(id),m=resolved.slots[id];
      for(const side of ['light','dark']){
        const actual=m[side],literal=side==='light'?f.light_caps:f.dark_caps;
        const label=el.querySelector('.fixture-team-label[data-side="'+side+'"]');
        const hint=el.querySelector('.fixture-placeholder[data-side="'+side+'"]');
        const select=el.querySelector('.fixture-team-select[data-field="'+side+'_team"]');
        label.textContent=actual||literal;
        hint.textContent=actual?'Draw: '+literal+' | Suggested: '+actual:'Draw: '+literal+' | Actual school not yet known';
        if(document.activeElement!==select)select.value=rec[side+'_team']||'';
      }
    }
  }
  list.addEventListener('click',function(ev){
    const clearButton=ev.target.closest('button[data-clear-game]');
    if(clearButton){
      if(pendingReset)return;
      const game=Number(clearButton.dataset.clearGame);
      if(hasPublishedScore(game) && !window.confirm('Clear the published score for Game '+game+' on this phone? You must then approve the removal and commit a new results.csv for it to disappear online.'))return;
      if(!hasPublishedScore(game) && !window.confirm('Clear the local score for Game '+game+'?'))return;
      approvals.delete(game);
      if(hasPublishedScore(game)) edits[game]=emptyRecord();
      else delete edits[game];
      saveDrafts();renderList();
      feedback(hasPublishedScore(game)?'Game '+game+' marked for removal. Review and tap Approve removal, then download and commit results.csv.':'Local score cleared for Game '+game+'.');
      return;
    }
    const button=ev.target.closest('button[data-resolve]');
    if(!button)return;
    const game=Number(button.dataset.game);
    if(!isCorrection(game))return;
    if(button.dataset.resolve==='online'){
      if(!window.confirm('Use the currently published score for Game '+game+' and discard the local correction?'))return;
      delete edits[game];approvals.delete(game);saveDrafts();renderList();
      feedback('Game '+game+' now matches the published score. You can still edit it later.');
    }else{
      if(!validCorrection(edits[game])){feedback('Enter both scores, or clear BOTH scores to remove Game '+game+'.',true);return;}
      const removing=clearedScore(edits[game]);
      if(!window.confirm(removing
        ? 'Approve REMOVING the published score for Game '+game+'? Its row will be omitted from the next CSV. The public calendar changes only AFTER you commit to GitHub and deployment succeeds.'
        : 'Approve replacing the online score for Game '+game+' with the score on this phone in the next CSV export? The public calendar changes only AFTER you commit to GitHub and deployment succeeds.'))return;
      approvals.set(game,{local:{...edits[game]},online:{...published.get(game)}});
      if(filter==='review')renderList();else updateSummary();
      feedback('Game '+game+' '+(clearedScore(edits[game])?'removal':'correction')+' approved for export. Any further edit requires fresh approval.');
    }
  });
  list.addEventListener('input',function(ev){
    const el=ev.target;if(!el.matches('input[data-field]'))return;
    editGame(Number(el.dataset.game),el.dataset.field,el.value);
  });
  list.addEventListener('change',function(ev){
    const el=ev.target;if(!el.matches('[data-field]'))return;
    if(el.matches('select[data-field]'))editGame(Number(el.dataset.game),el.dataset.field,el.value);
    refreshTeams();updateSummary();broadcastLocalMatchups();
  });
  document.getElementById('resultsFilter').addEventListener('change',ev=>{filter=ev.target.value;renderList();});
  document.getElementById('resultsSearch').addEventListener('input',ev=>{query=ev.target.value.trim().toLowerCase();renderList();});
  function applyZone(v){
    zone=v;
    try{localStorage.setItem('rangiTimezone',zone);}catch(_){}
    renderList();
  }
  document.getElementById('resultsTZnz').addEventListener('click',()=>{applyZone('nz');window.dispatchEvent(new CustomEvent('rangi:results-zone',{detail:{zone}}));});
  document.getElementById('resultsTZperth').addEventListener('click',()=>{applyZone('perth');window.dispatchEvent(new CustomEvent('rangi:results-zone',{detail:{zone}}));});
  window.addEventListener('rangi:timezone-change',ev=>{zone=ev.detail.zone;renderList();});
  function csvField(v){const s=String(v);return /[",\r\n]/.test(s)?'"'+s.replace(/"/g,'""')+'"':s;}
  function produceCSV(){
    if(pendingReset)throw new Error('A full reset is pending. Commit the blank results.csv or cancel the pending reset before exporting new scores.');
    const needsReview=fixtures.filter(f=>isCorrection(f.game)&&!approvedCorrection(f.game)).map(f=>'G'+f.game);
    if(needsReview.length)throw new Error('Export paused: '+needsReview.join(', ')+' have different online and local scores. Use "Needs review" to choose the published score or explicitly approve your correction.');
    resolved=resolveAll();
    const rows=[BLANK_CSV.trim().split(',')];
    const errors=[];
    for(const f of fixtures){
      const rec=current(f.game),hasAny=rec.light_score!==''||rec.dark_score!=='';
      // The CSV is an authoritative snapshot, not a patch: omitted rows DELETE
      // old results. An approved two-blank correction must therefore be omitted.
      if(!hasAny)continue;
      if(!complete(rec)){errors.push('Game '+f.game+': enter both scores as whole numbers between 0 and 99.');continue;}
      const match=resolved.slots[f.game];
      if(f.game>40){
        if(!rec.light_team||!rec.dark_team){errors.push('Game '+f.game+': explicitly select both actual schools (light and dark caps), even if the draw suggests them.');continue;}
        if(rec.light_team===rec.dark_team){errors.push('Game '+f.game+': both cap sides have the same school.');continue;}
        if((match.light && rec.light_team!==match.light)||(match.dark && rec.dark_team!==match.dark)){
          errors.push('Game '+f.game+': selected schools conflict with the published/official bracket ('+
            (match.light||'?')+' vs '+(match.dark||'?')+'). Update official_ranks.csv or correct the selection before exporting.');
          continue;
        }
        if(![41,42,59,60,61,62].includes(f.game)&&rec.light_score===rec.dark_score){
          errors.push('Game '+f.game+': the knockout needs a winner. Enter the official decisive score.');continue;
        }
      }
      rows.push([f.game,rec.light_score,rec.dark_score, f.game<=40?f.light_caps:rec.light_team, f.game<=40?f.dark_caps:rec.dark_team]);
    }
    if(errors.length)throw new Error(errors.join('\n'));
    return {csv:rows.map(r=>r.map(csvField).join(',')).join('\r\n')+'\r\n',count:rows.length-1};
  }
  function feedback(s,error){
    const note=document.getElementById('resultsFeedback')||node('div','results-feedback');
    note.id='resultsFeedback';note.classList.toggle('error',!!error);note.textContent=s;
    document.querySelector('.results-actionbar').after(note);
    if(error)note.scrollIntoView({behavior:'smooth',block:'center'});
  }
  function showOnlineStatus(message,isError){
    const e=document.getElementById('onlineSyncMessage');
    e.textContent=message;e.classList.toggle('error',!!isError);
  }
  function validateOnlineData(latest){
    if(!latest || !Array.isArray(latest.fixtures) || latest.fixtures.length!==80 || !Array.isArray(latest.results)){
      throw new Error('The published calendar data is incomplete; please retry after deployment.');
    }
    if(!latest.generated_utc)throw new Error('The online calendar is missing its publication identifier.');
    for(const f of latest.fixtures){
      const known=byId.get(Number(f.game));
      if(!known || known.light_caps!==f.light_caps || known.dark_caps!==f.dark_caps || known.perth_date!==f.perth_date){
        throw new Error('The published fixture list differs from this website. Refresh the page before editing.');
      }
    }
    const latestResults=new Map();
    for(const r of latest.results){
      const g=Number(r.game),rec=cleanRecord(r);
      if(!byId.has(g)||latestResults.has(g)||!complete(rec))throw new Error('Online results failed validation for game '+r.game+'.');
      if(g<=40){
        const f=byId.get(g);
        if(rec.light_team && rec.light_team!==f.light_caps)throw new Error('Online light team mismatch for game '+g+'.');
        if(rec.dark_team && rec.dark_team!==f.dark_caps)throw new Error('Online dark team mismatch for game '+g+'.');
      }else if((rec.light_team && !teams.includes(rec.light_team))||(rec.dark_team && !teams.includes(rec.dark_team))){
        throw new Error('Online playoff team mismatch for game '+g+'.');
      }
      latestResults.set(g,rec);
    }
    return latestResults;
  }
  async function checkOnlineScores(){
    if(syncInFlight)throw new Error('Online check is already underway. Please try again.');
    syncInFlight=true;
    const button=document.getElementById('syncResults');button.disabled=true;
    button.textContent='Checking online scores...';
    showOnlineStatus('Checking the deployed calendar for the latest confirmed results...',false);
    try{
      const url=new URL('site-data.json',document.baseURI);
      url.searchParams.set('sync',String(Date.now()));
      const response=await fetch(url,{cache:'no-store',headers:{'Accept':'application/json'}});
      if(!response.ok)throw new Error('HTTP '+response.status+' when checking the published calendar.');
      const latest=await response.json();const newest=validateOnlineData(latest);
      published.clear();
      for(const [g,r] of newest)published.set(g,r);
      onlineVersion=latest.generated_utc;
      // Refresh organiser placements and published matchup seeds alongside
      // scores, so Check & sync works without a full browser reload.
      Object.assign(data,latest);
      const resetCompleted=!!pendingReset && newest.size===0;
      if(resetCompleted){
        pendingReset=null;saveReset();
        for(const id of Object.keys(edits))delete edits[id];
        approvals.clear();
      }
      if(!pendingReset){
        for(const [id,record] of Object.entries(edits)){
          const g=Number(id),online=published.get(g)||emptyRecord();
          if(sameGameRecord(g,record,online)){delete edits[g];approvals.delete(g);}
          else if(!approvedCorrection(g)){approvals.delete(g);}
        }
      }
      onlineChecked=true;staleDraft=false;saveDrafts();renderList();
      // Refresh the wall calendar in this open browser tab from the same
      // deployed snapshot used for score reconciliation.
      window.dispatchEvent(new CustomEvent('rangi:published-data',{detail:latest}));
      const confirmed=fixtures.filter(f=>hasPublishedScore(f.game)&&!isDraft(f.game)).length;
      const pending=fixtures.filter(f=>isDraft(f.game)&&!hasPublishedScore(f.game)).length;
      const conflicts=fixtures.filter(f=>isCorrection(f.game)&&!approvedCorrection(f.game)).length;
      const parts=[confirmed+' confirmed online',pending+' local awaiting publication',conflicts+' needing review'];
      const message=pendingReset
        ? 'Full reset is NOT YET online: the deployed calendar still contains '+newest.size+' scores. Your phone displays blanks pending upload/deployment. Commit the downloaded blank CSV to GitHub, wait for Actions, then check again.'
        : (resetCompleted?'Full reset CONFIRMED ONLINE: all published scores are blank. ':'Online check complete: ')+parts.join('; ')+'. Published calendar updated '+onlineVersion+'.';
      showOnlineStatus(message,false);
      return {confirmed,pending,conflicts};
    }catch(err){
      showOnlineStatus('Could not verify the live calendar ('+err.message+'). Your scores are safe on this device. Retry before exporting; no file was published.',true);
      throw err;
    }finally{
      syncInFlight=false;button.disabled=false;button.textContent='Check & sync online scores';
    }
  }
  document.getElementById('syncResults').addEventListener('click',async function(){
    try{
      const state=await checkOnlineScores();
      feedback('Online scores checked. '+state.confirmed+' confirmed, '+state.pending+' awaiting publication, '+state.conflicts+' needing review. You may still edit any score.');
    }catch(err){feedback('Online check failed: '+err.message,true);}
  });
  async function verifiedCSV(){
    if(pendingReset)throw new Error('A full reset is pending. Commit blank results.csv to GitHub or cancel the pending reset first.');
    // Check immediately before every export. Never use a potentially stale
    // bundled site-data.js snapshot to decide which online scores to overwrite.
    await checkOnlineScores();
    return produceCSV();
  }
  function downloadCSV(csv){
    const blob=new Blob(['\ufeff',csv],{type:'text/csv;charset=utf-8'});
    const url=URL.createObjectURL(blob),link=node('a');
    link.href=url;link.download='results.csv';document.body.append(link);link.click();link.remove();
    setTimeout(()=>URL.revokeObjectURL(url),30000);
  }
  async function resetAll(){
    await checkOnlineScores(); // fail closed if latest public state is unavailable
    const publicCount=published.size,localCount=Object.keys(edits).length;
    const warning='RESET ALL RESULTS: this will prepare a header-only results.csv that deletes ALL '+publicCount+' currently published scores when you replace the file in GitHub. '+localCount+' local change(s) on this device will also be discarded. The public calendar will NOT reset until the GitHub commit is deployed. Continue?';
    if(!window.confirm(warning))return;
    if(!window.confirm('Final confirmation: RESET ALL TO BLANK? This is intended for test clean-up and deliberate corrections, not normal score entry.'))return;
    downloadCSV(BLANK_CSV);
    // Keep a local reset marker so old published scores do not pop back up
    // while GitHub Actions and subscribing calendars are catching up.
    pendingReset={originVersion:onlineVersion,requestedAt:new Date().toISOString()};
    saveReset();for(const id of Object.keys(edits))delete edits[id];approvals.clear();
    saveDrafts();renderList();
    const action='Downloaded a BLANK results.csv. Replace the existing file in GitHub.';
    feedback(action+' Once GitHub Actions finishes, tap Check & sync online scores. If you change your mind, use Cancel pending reset on this phone.');
  }
  document.getElementById('resetAllResults').addEventListener('click',async function(){
    try{await resetAll();}catch(err){feedback('Reset could not be prepared: '+err.message,true);}
  });
  document.getElementById('cancelReset').addEventListener('click',function(){
    if(!pendingReset)return;
    if(!window.confirm('Cancel the pending reset on THIS PHONE? This cannot undo a blank CSV already committed to GitHub. The latest published scores will be shown again.'))return;
    pendingReset=null;saveReset();renderList();
    feedback('Local reset preview cancelled. This does not change GitHub; sync again to see the latest published scores.');
  });
  document.getElementById('downloadResults').addEventListener('click',async function(){
    try{
      const {csv,count}=await verifiedCSV();
      downloadCSV(csv);
      feedback('Downloaded results.csv containing '+count+' cumulative results verified against the current deployed calendar. Commit to GitHub to publish; then Check & sync again after Actions completes.');
    }catch(e){feedback('Download stopped: '+e.message,true);}
  });
  document.getElementById('discardDraft').addEventListener('click',function(){
    if(!Object.keys(edits).length)return;
    if(!window.confirm('Discard the unsent changes saved on this device? Published results will remain.'))return;
    for(const key of Object.keys(edits))delete edits[key];approvals.clear();staleDraft=false;saveDrafts();renderList();
    feedback('Local changes discarded; showing published results again.');
  });
  function showPanel(which,updateHash){
    const result=which==='results',stats=which==='stats',cal=which==='calendar';
    panelResults.hidden=!result;panelCalendar.hidden=!cal;panelStats.hidden=!stats;
    for(const [el,active] of [[tabCalendar,cal],[tabResults,result],[tabStats,stats]]){
      el.classList.toggle('active',active);
      el.setAttribute('aria-selected',String(active));el.tabIndex=active?0:-1;
    }
    if(updateHash) { try { history.replaceState(null,'','#'+(stats?'stats':result?'results':'calendar')); } catch (_) { /* Embedded previews may not permit history updates. */ } }
    if(result)renderList();
    if(stats)window.dispatchEvent(new Event('rangi:stats-open'));
  }
  tabCalendar.addEventListener('click',()=>showPanel('calendar',true));
  tabResults.addEventListener('click',()=>showPanel('results',true));
  tabStats.addEventListener('click',()=>showPanel('stats',true));
  window.addEventListener('hashchange',()=>{
    if(location.hash==='#results')showPanel('results',false);
    else if(location.hash==='#stats')showPanel('stats',false);
    else if(location.hash==='#calendar'||location.hash==='#subscribe')showPanel('calendar',false);
  });
  window.addEventListener('rangi:results-zone',ev=>{
    const id=ev.detail.zone==='nz'?'tzNZ':'tzPerth';document.getElementById(id).click();
  });
  renderList();
  showPanel(location.hash==='#results'?'results':location.hash==='#stats'?'stats':'calendar',false);
  if (location.protocol === 'http:' || location.protocol === 'https:') {
    checkOnlineScores().catch(() => { /* No connection: retain local entries and visible warning. */ });
  }
})();
