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
  function cellEvent(e) {
    const card = make('button', 'event ' + e.category);
    card.type = 'button';
    const header = make('div', 'event-head');
    header.append(make('span', 'event-time', e[zone === 'nz' ? 'time_nz' : 'time_perth']));
    header.append(make('span', 'event-prob', e.category === 'confirmed' ? 'FIXED' : e.probability.toFixed(1) + '%'));
    card.append(header, make('div', 'event-title', e.title), make('div', 'event-venue', e.venue));
    card.title = 'View details: ' + e.full_title;
    card.setAttribute('aria-label', e.title + ', ' + (zone === 'nz' ? niceDate(e.date_nz) + ' NZDT ' + e.time_nz : niceDate(e.date_perth) + ' AWST ' + e.time_perth) + ', ' + (e.category === 'confirmed' ? 'confirmed' : e.probability.toFixed(1) + ' percent'));
    card.addEventListener('click', () => openDetails(e));
    return card;
  }
  function render() {
    tzNZ.classList.toggle('active', zone === 'nz');
    tzPerth.classList.toggle('active', zone === 'perth');
    tzNZ.setAttribute('aria-pressed', String(zone === 'nz'));
    tzPerth.setAttribute('aria-pressed', String(zone === 'perth'));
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
    document.getElementById('gameTitle').textContent = e.title;
    const dl = document.getElementById('gameDetails'); dl.replaceChildren();
    const lines = [
      ['Stage',e.stage], ['Perth',niceDate(e.date_perth) + ' / ' + e.time_perth + ' AWST'],
      ['New Zealand',niceDate(e.date_nz) + ' / ' + e.time_nz + ' NZDT'],
      ['Venue',e.venue], ['Game number(s)',e.games.map(g=>'G'+g).join(' or ')],
      ['Match chance',e.category === 'confirmed' ? 'Confirmed at this time' : e.probability.toFixed(1) + '% across all paths']
    ];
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
  window.addEventListener('rangi:published-data',event => {
    if(!event.detail || !Array.isArray(event.detail.events))return;
    Object.assign(source,event.detail);
    document.getElementById('statConfirmed').textContent=String(source.events.filter(e=>e.category==='confirmed' && e.games.some(g=>[8,20,29,38].includes(g))).length);
    document.getElementById('statPotential').textContent=String(source.events.filter(e=>!e.games.some(g=>[8,20,29,38].includes(g))).length);
    document.getElementById('statSim').textContent=source.simulations>=1000 ? Math.round(source.simulations/1000)+'k' : source.simulations;
    render();
  });
  render();
})();
