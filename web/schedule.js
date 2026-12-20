const fields = ['run_id','service_date','stop_id','campus_id','departure_ist','cutoff_min','status','capacity_state','landmark'];
const stops = {PNBE_A:'Patna Junction', PAT_A:'Patna Airport'};
const dayLabel = d => new Intl.DateTimeFormat('en-IN',{weekday:'short',day:'numeric',month:'short',timeZone:'Asia/Kolkata'}).format(new Date(d+'T12:00:00+05:30'));
const stamp = t => t ? new Intl.DateTimeFormat('en-IN',{day:'numeric',month:'short',hour:'numeric',minute:'2-digit',timeZone:'Asia/Kolkata'}).format(new Date(t*1000)) : 'No update yet';
const localDay = t => new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Kolkata',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date(t*1000));
export function showSchedule(root,ctx) {
 const {escape:e,icon:i}=ctx;
 let data=ctx.schedule || {}, day='', stop='all', editing=null, preview=null, csv='', demand=null, busy=false, error='';
 function init() {
  const days=[...new Set((data.rows||[]).map(r=>r.service_date))].sort();
  if(!days.includes(day)) day=days.find(d=>d>=localDay(ctx.now))||days[0]||localDay(ctx.now);
  render();
 }
 const status = r => r.status==='cancelled' ? 'Cancelled' : r.capacity_state==='full' ? 'Full' : 'Scheduled';
 function route(r) {return `<div class="sch-route"><span class="sch-line"><b></b><b></b></span><div><strong>${e(r.landmark||stops[r.stop_id]||r.stop_id)}</strong><small>${e(stops[r.stop_id]||r.stop_id)}</small><strong>Campus</strong></div></div>`;}
 function render(){
  const rows=data.rows||[], days=[...new Set(rows.map(r=>r.service_date))].sort();
  const visible=rows.filter(r=>r.service_date===day&&(stop==='all'||r.stop_id===stop)).sort((a,b)=>a.departure-b.departure);
  root.innerHTML=`<section class="sch">
  <div class="sch-heading"><div class="sch-kicker">${i('bus',18)} CAMPUS TRANSPORT</div><h1>Bus timetable</h1><p>Plan your pickup in Patna and the journey to campus.</p></div>
  <div class="sch-panel"><div class="sch-panel-top"><div><h2>Daily departures</h2><p>All times in IST</p></div><span class="sch-pill">${i('calendar-days',15)} Timetable</span></div>
  <div class="sch-days">${days.map(d=>`<button data-day="${e(d)}" class="${d===day?'selected':''}">${e(dayLabel(d))}</button>`).join('')}</div>
  <label class="sch-filter">Pickup point<select id="sch-stop"><option value="all">All pickup points</option>${Object.entries(stops).map(([k,v])=>`<option value="${k}" ${stop===k?'selected':''}>${v}</option>`).join('')}</select></label>
  <div class="sch-list">${visible.length?visible.map(r=>`<article class="sch-row"><div class="sch-time"><strong>${e(r.departure_ist)}</strong><small>Departure</small></div>${route(r)}<div class="sch-meta"><span class="sch-status ${status(r)!=='Scheduled'?'warn':''}">${e(status(r))}</span><small>${e(r.run_id)} · ${e(String(r.cutoff_min))} min cutoff</small></div></article>`).join(''):'<p class="sch-empty">No departures for this selection.</p>'}</div>
  <div class="sch-foot">${i('clock',16)} <span>Updated ${e(stamp(data.synced_at))} IST · Seats are not guaranteed.</span></div>
  ${data.warning?`<div class="sch-alert">${e(data.warning)}</div>`:''}</div>
  ${ctx.user==='coordinator'?adminHTML():''}
  ${error?`<div class="sch-alert" role="alert">${e(error)}</div>`:''}
  </section>`;
  root.querySelectorAll('[data-day]').forEach(b=>b.onclick=()=>{day=b.dataset.day;render()});
  root.querySelector('#sch-stop').onchange=ev=>{stop=ev.target.value;render()};
  if(ctx.user==='coordinator') bindAdmin();
 }
 function adminHTML(){
  return `<div class="sch-panel sch-admin"><div class="sch-kicker">${i('settings',18)} COORDINATOR</div><h2>Manage departures</h2><p>Preview a CSV before publishing. Changes update student recommendations.</p>
  <div class="sch-actions"><a href="/fixtures/schedule.csv" download>Sample CSV</a><label class="sch-file">Choose CSV<input type="file" accept=".csv,text/csv" id="sch-file"></label></div>
  <label>CSV contents<textarea id="sch-csv" rows="5" placeholder="Paste schedule CSV here">${e(csv)}</textarea></label>
  <button id="sch-preview" class="sch-primary">Preview import</button>
  ${preview?`<div class="sch-preview"><h3>Import preview</h3><p>${preview.rows.length} departures · ${preview.affectedTrips??0} affected trips</p>
  ${preview.rows.map(r=>`<div class="sch-mini">${e(r.run_id)} · ${e(r.service_date)} · ${e(r.departure_ist)} · ${e(r.stop_id)} · ${e(r.status)}</div>`).join('')}
  ${preview.missing?.length?`<label class="sch-check"><input type="checkbox" id="sch-missing"> Approve removal of ${preview.missing.length} upcoming runs</label>`:''}
  <button id="sch-publish" class="sch-primary">Publish timetable</button></div>`:''}
  <div class="sch-actions"><button id="sch-add">Add departure</button>${ctx.mode==='live'?'<button id="sch-sync">Sync configured sheet</button>':''}<button id="sch-demand">View demand</button></div>
  ${demand?`<div class="sch-preview"><h3>Aggregate demand</h3>${Object.entries(demand.counts||{}).map(([k,v])=>`<div class="sch-mini">${e(k)} · ${e(String(v))}</div>`).join('')||'<p>No active trips.</p>'}<p>Reports: ${e(String(demand.reports))}</p></div>`:''}
  ${editing!==null?formHTML():''}
  <h3>Run controls</h3>${(data.rows||[]).map((r,n)=>`<div class="sch-control"><span>${e(r.run_id)} · ${e(r.service_date)} · ${e(r.departure_ist)}</span><button data-edit="${n}">Edit</button>${r.status!=='cancelled'? `<button data-cancel="${n}">Cancel</button>`:''}</div>`).join('')}</div>`;
 }
 function formHTML(){
  const r=editing==='new'?{run_id:'',service_date:day,stop_id:'PNBE_A',campus_id:'CAMPUS',departure_ist:'',cutoff_min:5,status:'active',capacity_state:'unknown',landmark:''}:editing;
  const options={stop_id:Object.keys(stops),status:['active','cancelled'],capacity_state:['unknown','available','full']};
  return `<form id="sch-form" class="sch-form"><h3>${editing==='new'?'Add':'Edit'} departure</h3><div class="sch-grid">${fields.filter(k=>k!=='campus_id').map(k=>`<label>${e(k.replaceAll('_',' '))}${options[k]?`<select name="${k}" ${editing!=='new'&&k==='stop_id'?'disabled':''}>${options[k].map(v=>`<option ${r[k]===v?'selected':''}>${v}</option>`).join('')}</select>`:`<input name="${k}" type="${k==='service_date'?'date':k==='departure_ist'?'time':k==='cutoff_min'?'number':'text'}" value="${e(String(r[k]??''))}" required ${editing!=='new'&&['run_id','service_date'].includes(k)?'readonly':''}>`}</label>`).join('')}</div><label>Reason<input name="reason" value="Coordinator update" maxlength="160" required></label><div class="sch-actions"><button class="sch-primary" type="submit">Save departure</button><button type="button" id="sch-close">Close</button></div></form>`;
 }
 async function action(fn){if(busy)return;busy=true;error='';try{await fn()}catch(err){error=err.message||'Request failed';if(err.status===409){try{data=await ctx.api('/schedule');preview=null}catch{}}}finally{busy=false;init()}}
 async function mutate(path,method,body){data=await ctx.api(path,method,{...body,revision:data.revision});preview=null;editing=null;ctx.toast('Timetable updated');}
 function bindAdmin(){
  const q=s=>root.querySelector(s);
  q('#sch-csv').oninput=ev=>{csv=ev.target.value;preview=null;const p=q('.sch-preview');if(p&&q('#sch-publish'))p.remove()};
  q('#sch-file').onchange=async ev=>{const file=ev.target.files[0];if(file){csv=await file.text();preview=null;render()}};
  q('#sch-preview').onclick=()=>action(async()=>{preview=await ctx.api('/admin/schedule/preview','POST',{csv})});
  if(q('#sch-publish'))q('#sch-publish').onclick=()=>{const allow=!!q('#sch-missing')?.checked;if(preview.missing?.length&&!allow){error='Approve the listed removals before publishing.';render();return}action(()=>mutate('/admin/schedule/publish','POST',{csv,allow_missing:allow}))};
  q('#sch-add').onclick=()=>{editing='new';render();q('#sch-form').scrollIntoView({block:'center'})};
  if(q('#sch-sync'))q('#sch-sync').onclick=()=>action(()=>mutate('/admin/schedule/sync','POST',{}));
  q('#sch-demand').onclick=()=>action(async()=>{demand=await ctx.api('/admin/demand')});
  root.querySelectorAll('[data-edit]').forEach(b=>b.onclick=()=>{editing=data.rows[+b.dataset.edit];render();q('#sch-form').scrollIntoView({block:'center'})});
  root.querySelectorAll('[data-cancel]').forEach(b=>b.onclick=()=>{const r=data.rows[+b.dataset.cancel];editing={...r,status:'cancelled'};render();q('#sch-form').scrollIntoView({block:'center'})});
  if(q('#sch-close'))q('#sch-close').onclick=()=>{editing=null;render()};
  if(q('#sch-form'))q('#sch-form').onsubmit=ev=>{ev.preventDefault();const f=Object.fromEntries(new FormData(ev.target));const reason=f.reason;delete f.reason;
    if(editing==='new')action(()=>mutate('/admin/runs','POST',{run:{...f,campus_id:'CAMPUS'},reason}));
    else {const r=editing;const changes={departure_ist:f.departure_ist,cutoff_min:f.cutoff_min,status:f.status,capacity_state:f.capacity_state,landmark:f.landmark};action(()=>mutate('/admin/runs/'+encodeURIComponent(r.run_id),'PATCH',{service_date:r.service_date,stop_id:r.stop_id,changes,reason}))}
  };
 }
 init();
 if(!ctx.schedule)action(async()=>{data=await ctx.api('/schedule')});
}
