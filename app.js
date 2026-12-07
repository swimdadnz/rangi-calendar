(function () {
  'use strict';
  const source = window.RANGI_SITE_DATA;
  const DAY = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
  const MONTH = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const categories = {confirmed: 'Confirmed', likely: 'Likely', possible: 'Possible', unlikely: 'Unlikely'};
  const root = document.getElementById('calendarGrid');
  const tzNZ = document.getElementById('tzNZ');
  const tzPerth = document.getElementById('tzPerth');
  const toggleMonth = document.getElementById('toggleMonth');
  const dialog = document.getElementById('gameDialog');
  const toast = document.getElementById('toast');
  let zone = 'perth';
  let fullMonth = false;
  let localOpponents = {};
  try { zone = localStorage.getItem('rangiTimezone') === 'nz' ? 'nz' : 'perth'; } catch (_) {}
  if (!source || !Array.isArray(source.events)) {
    root.textContent = 'Calendar data is not available. Re-run update_feed.py to regenerate site-data.js.';
    return;
  }
  document.getElementById('statConfirmed').textContent = String(source.events.filter(e => e.category === 'confirmed' && e.games.some(g => [8,20,29,38].includes(g))).length);
  document.getElementById('statPotential').textContent = String(source.events.filter(e => !e.games.some(g => [8,20,29,38].includes(g))).length);
  document.getElementById('statSim').textContent = source.simulations >= 1000 ? (Math.round(source.simulations / 1000) + 'k') : source.simulations;
  function parseDay(day) { const [y, m, d] = day.split('-').map(Number); return new Date(Date.UTC(y, m - 1, d, 12)); }
  function isoDay(d) { return [d.getUTCFullYear(), String(d.getUTCMonth() + 1).padStart(2,'0'), String(d.getUTCDate()).padStart(2,'0')].join('-'); }
  function addDays(d, n) { const x = new Date(d); x.setUTCDate(x.getUTCDate() + n); return x; }
  function niceDate(date) { const d = parseDay(date); return DAY[d.getUTCDay()] + ' ' + d.getUTCDate() + ' ' + MONTH[d.getUTCMonth()] + ' 2026'; }
  function make(tag, className, text) { const el = document.createElement(tag); if (className) el.className = className; if (text != null) el.textContent = text; return el; }
  function shownMatch(e){
    const alternatives=(e.games||[]).map(g=>localOpponents[g]).filter(Boolean);
    // An opponent displayed in the source snapshot is already published;
    // only a different locally inferred result needs a draft banner.
    const draft=alternatives.length===1 && alternatives[0].opponent!==e.opponent ? alternatives[0] : null;
    if(!draft)return {title:e.title,venue:e.venue,draft:null};
    const game=(source.fixtures||[]).find(f=>f.game===draft.game);
    return {title:'G'+draft.game+' vs '+draft.opponent,
      venue:game?game.venue:e.venue,draft};
  }
  function cellEvent(e) {
    const info=shownMatch(e);
    const card = make('button', 'event ' + e.category + (info.draft ? ' local-draft' : ''));
    card.type = 'button';
    const header = make('div', 'event-head');
    header.append(make('span', 'event-time', e[zone === 'nz' ? 'time_nz' : 'time_perth']));
    header.append(make('span', 'event-prob', e.category === 'confirmed' ? 'FIXED' : e.probability.toFixed(1) + '%'));
    card.append(header, make('div', 'event-title', info.title), make('div', 'event-venue', info.venue));
    if(info.draft)card.append(make('div','event-draft-tag','LOCAL DRAFT · not published')); 
    card.title = 'View details: ' + (info.draft ? info.title+' (local draft, not published)' : e.full_title);
    card.setAttribute('aria-label', info.title + (info.draft ? ', local draft preview not published' : '') + ', ' + (zone === 'nz' ? niceDate(e.date_nz) + ' NZDT ' + e.time_nz : niceDate(e.date_perth) + ' AWST ' + e.time_perth) + ', ' + (e.category === 'confirmed' ? 'confirmed' : e.probability.toFixed(1) + ' percent'));
    card.addEventListener('click', () => openDetails(e));
    return card;
  }
  // Final-place outcomes are derived by the Python simulator from the very
  // same 80-game paths used for calendar time-slot probabilities.
  function renderPlacings(){
    const buckets=document.getElementById('placingBuckets');
    const grid=document.getElementById('placingGrid');
    const expected=document.getElementById('placingExpected');
    if(!buckets||!grid||!expected)return;
    buckets.replaceChildren();grid.replaceChildren();
    const values=source.final_placing_probabilities;
    const groups=source.final_placing_groups;
    if(!Array.isArray(values)||values.length!==20||!groups){
      grid.append(make('p','placing-data-unavailable','Final placing data unavailable. Rebuild the published calendar to calculate this forecast.'));
      expected.textContent='—';return;
    }
    const labels=[['1-4','1st–4th','Top four'],['5-8','5th–8th','Top eight'],
                  ['9-12','9th–12th','Midfield'],['13-16','13th–16th','Classification'],
                  ['17-20','17th–20th','Fifth-place pool']];
    const pct=v=>(Number(v)||0).toFixed(1)+'%';
    expected.textContent=String(source.expected_final_placing||'—');
    for(const [code,range,title] of labels){
      const item=make('div','placing-bucket');
      item.append(make('span','placing-bucket-name',title),
                  make('strong','placing-bucket-value',pct(groups[code])),
                  make('span','placing-bucket-range',range));
      buckets.append(item);
    }
    const biggest=Math.max(5,...values.map(Number));
    const ordinal=n=>n+(n%100>=11&&n%100<=13?'th':n%10===1?'st':n%10===2?'nd':n%10===3?'rd':'th');
    for(let start=0;start<20;start+=4){
      const group=make('div','placing-rank-group');
      group.append(make('h4','placing-group-heading',`${ordinal(start+1)}–${ordinal(start+4)}`));
      for(let place=start+1;place<=start+4;place++){
        const prob=Number(values[place-1])||0;
        const row=make('div','placing-rank');
        row.setAttribute('aria-label',ordinal(place)+' place: '+pct(prob));
        row.append(make('span','placing-rank-name',ordinal(place)));
        const track=make('span','placing-rank-track');
        const fill=make('span','placing-rank-fill');
        fill.style.width=(100*prob/biggest).toFixed(2)+'%';
        track.append(fill);row.append(track);
        row.append(make('strong','placing-rank-prob',pct(prob)));
        group.append(row);
      }
      grid.append(group);
    }
  }
  function render() {
    tzNZ.classList.toggle('active', zone === 'nz');
    tzPerth.classList.toggle('active', zone === 'perth');
    tzNZ.setAttribute('aria-pressed', String(zone === 'nz'));
    tzPerth.setAttribute('aria-pressed', String(zone === 'perth'));
    const draftWarning=document.getElementById('calendarDraftWarning');
    if(draftWarning)draftWarning.hidden=!source.events.some(e=>shownMatch(e).draft);
    document.getElementById('tzNote').textContent = zone === 'nz'
      ? 'Showing Auckland (NZDT) times. Perth evening games may appear the following day in New Zealand.'
      : 'Showing Perth (AWST) times. For Auckland, add five hours; the calendar subscription adjusts automatically.';
    toggleMonth.innerHTML = fullMonth ? 'Show tournament weeks <span aria-hidden="true">&#8593;</span>' : 'Show full month <span aria-hidden="true">&#8595;</span>';
    toggleMonth.setAttribute('aria-expanded', String(fullMonth));
    const byDay = new Map();
    for (const e of source.events) {
      const d = zone === 'nz' ? e.date_nz : e.date_perth;
      if (!byDay.has(d)) byDay.set(d, []);
      byDay.get(d).push(e);
    }
    for (const events of byDay.values()) events.sort((a,b) => (zone === 'nz' ? a.time_nz.localeCompare(b.time_nz) : a.time_perth.localeCompare(b.time_perth)));
    root.replaceChildren();
    const start = parseDay('2026-11-30');
    const count = fullMonth ? 35 : 14;
    for (let i=0; i<count; i++) {
      const d = addDays(start, i), key = isoDay(d), events = byDay.get(key) || [];
      const cell = make('article','day ' + (events.length ? 'active' : 'no-events') + (d.getUTCMonth() !== 11 ? ' outside' : '') + (!events.length ? ' empty' : ''));
      const top = make('div','day-top');
      const dayLeft = make('span','day-date',String(d.getUTCDate()));
      const dateLabel = make('span','day-month',MONTH[d.getUTCMonth()].toUpperCase());
      const left = make('div',''); left.append(dayLeft, make('span','day-month','  ' + DAY[d.getUTCDay()]));
      top.append(left,dateLabel);
      if (events.length) top.append(make('span','day-count',events.length + (events.length === 1 ? ' game' : ' slots')));
      cell.append(top);
      if (events.length) { const entries = make('div','events'); for (const e of events) entries.append(cellEvent(e)); cell.append(entries); }
      else if (d.getUTCMonth() === 11 && i<14) cell.append(make('span','day-empty-label','No Rangi games'));
      root.append(cell);
    }
  }
  function openDetails(e) {
    document.getElementById('gameType').textContent = categories[e.category] + (e.played ? ' / result recorded' : ' / ' + e.probability.toFixed(1) + '%');
    const info=shownMatch(e);
    document.getElementById('gameTitle').textContent = info.title;
    const dl = document.getElementById('gameDetails'); dl.replaceChildren();
    const lines = [
      ['Stage',e.stage], ['Perth',niceDate(e.date_perth) + ' / ' + e.time_perth + ' AWST'],
      ['New Zealand',niceDate(e.date_nz) + ' / ' + e.time_nz + ' NZDT'],
      ['Venue',info.venue], ['Game number(s)',e.games.map(g=>'G'+g).join(' or ')],
      ['Match chance',e.category === 'confirmed' ? 'Confirmed at this time' : e.probability.toFixed(1) + '% across all paths']
    ];
    if(info.draft){
      lines.push(['Opponent source','LOCAL DRAFT from scores on this phone; not yet published. Public probabilities may be outdated.']);
      lines.push(['Light / dark caps',info.draft.light+' (light) vs '+info.draft.dark+' (dark)']);
    }else if(e.matchup && e.matchup.opponent){
      lines.push(['Opponent','vs '+e.matchup.opponent+' (published results and organiser placings, where supplied)']);
      lines.push(['Light / dark caps',e.matchup.light+' (light) vs '+e.matchup.dark+' (dark)']);
    }
    for (const [label,value] of lines) {const row=make('div','detail-row');row.append(make('dt','',label),make('dd','',value));dl.append(row);}
    if (typeof dialog.showModal === 'function') dialog.showModal();
    else dialog.setAttribute('open','');
  }
  tzNZ.addEventListener('click',() => { zone='nz';try { localStorage.setItem('rangiTimezone',zone); } catch (_) {} render(); window.dispatchEvent(new CustomEvent('rangi:timezone-change',{detail:{zone}})); });
  tzPerth.addEventListener('click',() => { zone='perth';try { localStorage.setItem('rangiTimezone',zone); } catch (_) {} render(); window.dispatchEvent(new CustomEvent('rangi:timezone-change',{detail:{zone}})); });
  toggleMonth.addEventListener('click',() => {fullMonth=!fullMonth;render();});
  for (const id of ['closeDialog','dismissDialog']) document.getElementById(id).addEventListener('click',()=>dialog.close());
  dialog.addEventListener('click', e => {if(e.target===dialog)dialog.close();});
  const url = new URL('rangi.ics', document.baseURI);
  document.getElementById('feedUrl').textContent = (location.protocol === 'file:' ? 'Deploy to GitHub Pages to activate the public feed: ' : '') + url.href;
  if (location.protocol !== 'file:') {
    const appleUrl = url.href.replace(/^https?:/,'webcal:');
    document.getElementById('appleSubscribe').href=appleUrl;
    document.getElementById('heroSubscribe').href=appleUrl;
  }
  let timer;
  function message(text) {toast.textContent=text;toast.classList.add('show');clearTimeout(timer);timer=setTimeout(()=>toast.classList.remove('show'),2600);}
  document.getElementById('copyUrl').addEventListener('click',async()=>{
    try {await navigator.clipboard.writeText(url.href);message('Subscription URL copied');}
    catch (_) {const input=document.createElement('input');input.value=url.href;document.body.append(input);input.select();
      try {document.execCommand('copy');message('Subscription URL copied');} catch (_) {message('Select and copy the URL shown above.');} input.remove();}
  });
  window.addEventListener('rangi:local-matchups',event => {
    localOpponents=(event.detail && event.detail.byGame)||{};
    render();
  });
  window.addEventListener('rangi:published-data',event => {
    if(!event.detail || !Array.isArray(event.detail.events))return;
    Object.assign(source,event.detail);
    document.getElementById('statConfirmed').textContent=String(source.events.filter(e=>e.category==='confirmed' && e.games.some(g=>[8,20,29,38].includes(g))).length);
    document.getElementById('statPotential').textContent=String(source.events.filter(e=>!e.games.some(g=>[8,20,29,38].includes(g))).length);
    document.getElementById('statSim').textContent=source.simulations>=1000 ? Math.round(source.simulations/1000)+'k' : source.simulations;
    render();
    renderPlacings();
  });
  render();
  renderPlacings();
})();
