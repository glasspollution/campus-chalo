import {startJourney,radar} from './journey.js';
import {mountMap} from './map.js';
import {showSchedule} from './schedule.js';

const app=document.querySelector('#app'), toastBox=document.querySelector('#toast');
const escape=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function icon(name,size=22){
  const id=name.split('-').map(x=>x[0].toUpperCase()+x.slice(1)).join('');
  const lib=window.lucide;
  if(!lib?.icons?.[id])return '';
  const svg=lib.createElement(lib.icons[id]);
  svg.setAttribute('width',size);svg.setAttribute('height',size);svg.setAttribute('aria-hidden','true');
  return svg.outerHTML;
}
const clock=t=>t?new Date(t*1000).toLocaleTimeString('en-IN',{timeZone:'Asia/Kolkata',hour:'2-digit',minute:'2-digit',hour12:false}):'—';
const date=t=>new Date(t*1000).toLocaleDateString('en-IN',{timeZone:'Asia/Kolkata',day:'numeric',month:'short'});
const stop=s=>({PNBE_A:'Patna Junction',PAT_A:'Patna Airport',COMMON:'Central pickup'}[s]||s);
const logo='<img width="36" height="36" src="/web/art/mark.svg" alt="">Campus Chalo';
let user=sessionStorage.getItem('cc-user')||'student1', mode='replay',schedule,profile,plan,view,epoch=0,slide=0,cleanup,toastTimer;
const accounts={student1:'Student 1',student2:'Student 2',aarav:'Aarav',meera:'Meera',kabir:'Kabir',isha:'Isha',coordinator:'Coordinator'};
const accountName=()=>profile?.alias||accounts[user]||'My account';
function toast(message){toastBox.hidden=false;toastBox.textContent=message;clearTimeout(toastTimer);toastTimer=setTimeout(()=>toastBox.hidden=true,3500)}
function ask(title,message){
 const d=document.querySelector('#confirm');d.querySelector('h2').textContent=title;d.querySelector('p').textContent=message;
 d.returnValue='no';d.showModal();return new Promise(resolve=>d.onclose=()=>resolve(d.returnValue==='yes'));
}
const hosted=document.documentElement.dataset.replay==='hosted';
let pending=Promise.resolve();
function api(path,method='GET',data){
 const headers={};const auth=mode==='replay'?'replay-'+user:sessionStorage.getItem('cc-session');
 if(auth)headers.Authorization='Bearer '+auth;
 if(method!=='GET'){headers['Content-Type']='application/json';headers['Idempotency-Key']=crypto.randomUUID()}
 const run=()=>request(path,method,data,headers);
 if(!hosted)return run();
 const task=pending.then(run);
 pending=task.catch(()=>{});
 return task;
}
async function request(path,method,data,headers){
 const response=hosted?await fetch('/api',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({path,method,headers,data,snapshot:sessionStorage.getItem('cc-replay')})}):
   await fetch(path,{method,headers,body:data===undefined?undefined:JSON.stringify(data),cache:'no-store'});
 const body=await response.json();
 if(hosted&&response.ok)sessionStorage.setItem('cc-replay',body.snapshot);
 const result=hosted?body.result:body;
 if(!response.ok)throw Object.assign(new Error(result.error||'Could not update your trip.'),{status:response.status});
 if(result.sourceMode==='replay'&&result.now){
   const replayTime=clock(result.now);
   if(parent!==self)parent.postMessage({replayTime},location.origin);
   const badge=app.querySelector('.badge');
   if(badge&&schedule?.now!==result.now)badge.innerHTML=icon('rotate-ccw',14)+' Replay · '+replayTime;
   if(schedule)schedule.now=result.now;
 }
 if(path==='/me/profile'&&method==='POST')profile.alias=result.alias;
 return result;
}
function ctx(){return {user:profile?.role==='coordinator'?'coordinator':user,mode,alias:profile?.alias||'',verified:profile?.verified,
 schedule,now:schedule.now,go,refresh,api,toast,icon,escape,view}}
const slides=[
 ['Back to campus,','together.','Tell us when you’ll reach Patna by train or flight. We’ll help plan the rest of your ride.','train','A train crossing a bridge into the city','train/bro'],
 ['Catch the','right bus.','We’ll check the campus timetable against your arrival and the time you need to reach the stop.','bus','A campus bus at a city stop','city-bus/bro'],
 ['Share a ride,','your way.','If you miss the bus, find classmates nearby. Choose a pickup and agree before sharing your location.','carpool','Classmates arranging a shared cab at a pickup point','carpool/amico']
];
function welcome(){
 const [title,accent,desc,art,alt,reference]=slides[slide];
 app.innerHTML=`<main class="welcome s${slide}">
 <header class="intro-nav"><div class="brand">${logo}</div><button data-go="home" class="skip">Skip ${icon('chevron-right',16)}</button></header>
 <div class="welcome-scene"><img draggable="false" class="intro-art" alt="${alt}" src="/web/art/${art}.svg"></div>
 <section class="intro-body"><div class="intro-inner">
 <div class="steps">${slides.map((s,i)=>`<button aria-label="Show intro ${i+1}" aria-current="${i===slide?'step':'false'}" data-slide="${i}"><i></i></button>`).join('')}</div>
 <div class="intro-text" aria-live="polite"><h1>${title}<em>${accent}</em></h1><p>${desc}</p></div>
 <div class="advance">${slide?'<button aria-label="Previous" class="previous" data-slide="'+(slide-1)+'">'+icon('arrow-left',22)+'</button>':''}
 <button class="next" data-next><span>${slide===2?'Get started':'Continue'}</span>${icon('arrow-right',22)}</button></div>
 <button class="intro-schedule" data-go="schedule">${icon('calendar-days',17)}View bus schedule</button>
 <a class="credit" target="_blank" rel="noopener" href="https://storyset.com/illustration/${reference}">Illustration by Storyset</a>
 </div></section></main>`;
 let start;
 const scene=app.querySelector('.welcome-scene');
 scene.ontouchstart=ev=>start=ev.touches[0].clientX;
 scene.ontouchend=ev=>{const delta=ev.changedTouches[0].clientX-start;if(delta < -65)next();if(delta>65&&slide){slide--;welcome()}};
}
function next(){if(slide===2)go('home');else{slide++;welcome()}}
document.addEventListener('keydown',event=>{
 if(view!=='welcome'||event.altKey||event.ctrlKey||event.metaKey)return;
 if(event.key==='ArrowRight')next();
 if(event.key==='ArrowLeft'&&slide){slide--;welcome()}
});
function shell(){
 const coordinator=profile?.role==='coordinator';
 const items=coordinator?[['schedule','calendar-days','Schedule'],['profile','user-round','Account']]:
 [['home','house','My trip'],['map','map','Map'],['schedule','calendar-days','Schedule'],['profile','user-round','Account']];
 app.innerHTML=`<div class="shell view-${view}">
 <header class="topbar"><button class="brand" data-go="welcome">${logo}</button>
 <div class="top-actions"><button class="badge" data-go="profile">${mode==='replay'?icon('rotate-ccw',14)+' Replay · '+clock(schedule.now):'Live'}</button>
 <button class="avatar" aria-label="Account" data-go="profile">${escape(accountName().slice(0,1).toUpperCase())}</button></div></header>
 <main id="content"></main><nav class="dock" aria-label="App navigation">${items.map(([id,symbol,title])=>`<button data-go="${id}" ${(view==='edit'?'home':view)===id?'aria-current="page"':''}>${icon(symbol,21)}${title}</button>`).join('')}</nav></div>`;
 return document.querySelector('#content');
}
async function go(target){
 const turn=++epoch;
 cleanup?.();cleanup=null;view=target;
 window.scrollTo(0,0);
 if(view==='welcome'){slide=0;welcome();return}
 try{
   const fresh=await api('/schedule');
   if(turn!==epoch)return;schedule=fresh;mode=fresh.sourceMode;
   if(mode==='live'&&!sessionStorage.getItem('cc-session')&&target!=='schedule'){login();return}
   const actor=mode==='live'&&!sessionStorage.getItem('cc-session')?{}:await api('/me/profile');
   if(turn!==epoch)return;profile=actor;
   if(profile.role==='coordinator'&&target!=='profile')view='schedule';
   if(view==='schedule'){showSchedule(shell(),ctx());return}
   const trip=profile.role==='coordinator'?null:await api('/me/plan');
   if(turn!==epoch)return;plan=trip;
   renderView();
 }catch(err){
   if(turn!==epoch)return;
   if(err.status===401&&mode==='live'){sessionStorage.removeItem('cc-session');login();return}
   app.innerHTML='<main class="notice"><h1>Couldn’t load your trip</h1><p>'+escape(err.message)+'</p><button class="primary" data-go="'+target+'">Try again</button></main>';
 }
}
function login(){
 app.innerHTML=`<main class="notice"><div class="brand">${logo}</div><h1>Campus sign in</h1>
 <p>Enter the session token provided by your campus coordinator.</p>
 <form id="sign"><input autocomplete="off" type="password" aria-label="Session token" required><button class="primary">Sign in</button></form>
 ${schedule.localGuest?'<button class="soft" id="guest">Try live arrivals as a guest</button><p>Guest trips are private to this session. Campus verification is required for cab matching.</p>':''}
 <button data-go="schedule">View public timetable</button></main>`;
 app.querySelector('form').onsubmit=ev=>{ev.preventDefault();sessionStorage.setItem('cc-session',ev.target.querySelector('input').value.trim());go('home')};
 app.querySelector('#guest')?.addEventListener('click',async()=>{try{
  const result=await api('/local/guest','POST',{});sessionStorage.setItem('cc-session',result.token);go('home')
 }catch(e){toast(e.message)}});
}
function renderView(){
 const root=shell();
 if(view==='profile')return account(root);
 if(view==='map')return mapPlan(root,true);
 if(view==='edit'||!plan?.id){root.className='journey';startJourney(root,ctx(),plan);return}
 if(plan.state==='waiting'){
   root.className='journey';radar(root,ctx(),plan);
   root.querySelector('.cj-sheet p')?.insertAdjacentHTML('afterend','<div class="until">'+escape(plan.reason)+' Checking until '+clock(plan.latest)+' IST.</div>');
   return;
 }
 mapPlan(root,false);
}
function account(root){
 root.className='account';
 root.innerHTML=`<section class="account-title"><span class="big-avatar">${icon(profile.role==='coordinator'?'calendar-days':'user-round',34)}</span>
 <div><h1>${escape(accountName())}</h1><p>${mode==='replay'?'Replay account · Fictional data':profile.verified?'Verified campus member':'Unverified account'}</p></div></section>
 ${plan?.id?`<section><h2>Your journey</h2><p>${escape(stop(plan.stop))} · ${date(plan.eta)}, ${clock(plan.eta)} IST</p>
 <div class="action-row">${!['agreed','disrupted'].includes(plan.state)?'<button class="soft" data-go="edit">Edit arrival</button>':''}<button class="warning" data-action="end">End trip</button></div></section>`:''}
 ${mode==='replay'?`<section><h2>Switch replay account</h2><p>Try another student’s view or manage the bus schedule.</p><div class="person-grid">
 ${Object.entries(accounts).map(([key,name])=>`<button data-user="${key}" class="${user===key?'selected':''}">${icon(key==='coordinator'?'calendar-days':'user-round',18)}${name}${user===key?icon('check',16):''}</button>`).join('')}</div></section>
 ${user==='coordinator'?`<section><h2>Replay clock</h2><p>Advance to 07:40 IST to simulate the fog delay. This affects all replay accounts.</p>
 <form id="advance"><input type="time" aria-label="Replay time" required min="${clock(schedule.now)}" value="${clock(schedule.now)<'07:40'?'07:40':clock(schedule.now)}"><button class="primary">Advance</button></form></section>`:''}`:'<section><button data-action="logout">Sign out</button></section>'}
 <button class="soft" data-go="welcome">${icon('sparkles',18)} View introduction</button>`;
 const form=root.querySelector('#advance');
 if(form)form.onsubmit=async ev=>{ev.preventDefault();const turn=epoch;try{await api('/admin/replay/clock','POST',{time:form.querySelector('input').value});if(turn===epoch){toast('Replay time updated');go('profile')}}catch(e){toast(e.message)}};
}
function mapPlan(root,expanded){
 root.className='route-view'+(expanded?' expanded':'');
 root.innerHTML='<div class="map-host"></div><section id="ride" aria-live="polite"></section>';
 cleanup=mountMap(root.querySelector('.map-host'),ctx(),plan);
 paintRide(expanded);
}
const action=(name,label,style='soft')=>`<button class="${style}" data-action="${name}">${label}</button>`;
function paintRide(expanded){
 const card=document.querySelector('#ride');if(!card)return;
 const p=plan,g=p?.group,b=p?.bus;
 const place=g?.landmark||b?.landmark||stop(p?.stop)||'Patna';
 if(expanded){card.innerHTML=`<div class="mini"><div><small>${g?'Meeting point':p?.id?'Arrival area':'Explore pickups'}</small><h2>${escape(place)}</h2></div><button class="primary" data-go="home">${p?.id?'My trip':'Plan a trip'} ${icon('arrow-up-right',18)}</button></div>`;return}
 const message={bus:p.chosen?'Bus selected':'Catch the '+clock(b?.departure)+' bus',tight:'It’s a tight connection',no_bus:'No bus in your window',uncertain:'Confirm your arrival',paused:'Matching paused',expired:'Your wait has ended',proposed:'Share a cab?',agreed:'You’re going together',disrupted:'Meeting needs review'};
 const title=message[p.state]||'Your journey';
 const hint=g?g.state==='agreed'?'Agreed group':'Cab group':b?'Campus shuttle':'Travel update';
 let details='',actions='';
 if(g){
   details=`<div class="pickup"><span>${icon('map-pin')}</span><div><b>${escape(place)}</b><small>${date(g.meet)} · ${clock(g.meet)} IST · ${g.size} riders</small></div></div>`;
   if(g.state==='proposed'){
    if(g.options.length>1)details+=`<div class="options">${g.options.map(o=>`<button class="${o.stop===g.stop?'selected':''}" data-point="${escape(o.stop)}">${escape(o.landmark)} · ${clock(o.meet)} · +${o.transfer} min</button>`).join('')}</div>`;
    details+=`<p>${g.votes} of ${g.size} accepted · Respond by ${clock(g.expires)} IST</p>`;
    actions=action('decline','Decline')+(g.accepted?'<span class="waiting">Waiting for others</span>':action('accept','Accept ride','primary'));
   }else{
    if(g.aliases)details+='<p class="peers">'+g.aliases.map(escape).join(' · ')+'</p>';
    if(b)details+='<p>A bus is also available at '+clock(b.departure)+'. Leave this group to switch.</p>';
    actions=action('leave','Leave group')+action('report','Report','warning');
   }
 }else if(b){
   details=`<div class="pickup"><span>${icon('bus-front')}</span><div><b>${escape(place)}</b><small>${date(b.departure)} · ${escape(b.run_id)} · Seats unverified</small></div></div>`;
   actions=action('skip','Skip this bus')+(p.chosen?'<button class="primary" data-go="map">Open map</button>':action('choose','Use this bus','primary'));
 }else{
   actions='<button class="soft" data-go="edit">Edit arrival</button>';
   if(p.state==='paused')actions+=action('resume','Resume search','primary');
   else if(p.state==='expired')actions+=action('end','End trip','primary');
   else if(p.state==='no_bus')actions+='<button class="primary" data-go="edit">Find classmates</button>';
   else actions+=action('refresh','Check again','primary');
 }
 const times=[['Arrival',p.eta],['Ready',p.ready],...(!g&&b?[['Board by',p.cutoff],['Departure',b.departure]]:[['Wait until',p.latest]])];
 card.innerHTML=`<div class="ride-top"><small>${icon(g?'users':b?'bus-front':'clock-3',16)} ${hint}</small><button data-go="map">${icon('expand',17)} Map</button></div>
 <h1>${title}</h1><p>${p.state==='bus'?'You have '+p.margin+' min to spare before boarding closes.':escape(p.reason)}</p>${details}
 <div class="times">${times.map(([key,t])=>`<div><small>${key}</small><b>${clock(t)}</b>${date(t)!==date(p.eta)?'<small>'+date(t)+'</small>':''}</div>`).join('')}</div>
 ${p.scheduleWarning?'<p class="alert">'+escape(p.scheduleWarning)+'</p>':''}
 <div class="action-row">${actions}</div>
 <details><summary>Journey details</summary><p>${escape(p.run.source)} · Checked ${clock(p.checked)} IST · ${p.wait} min maximum wait</p>
 ${p.history.slice().reverse().map(h=>'<p>'+clock(h.at)+' · '+escape(h.reason)+'</p>').join('')}
 ${g&&g.state!=='proposed'?'':'<button class="soft" data-go="edit">Edit arrival</button>'}</details>`;
}
async function refresh(){
 const turn=epoch;
 if(!plan?.id||!['home','map'].includes(view)||document.hidden)return;
 try{
  const updated=await api('/me/plan');
  if(turn!==epoch)return;
  const previous=plan;plan=updated;
  if(previous.version!==plan.version||previous.id!==plan.id||previous.state!==plan.state){toast('Journey updated');renderAfterUpdate();return}
  if(cleanup){cleanup.update(plan);if(JSON.stringify(previous.group)!==JSON.stringify(plan.group)||previous.eta!==plan.eta)paintRide(view==='map')}
 }catch(error){toast(error.message)}
}
function renderAfterUpdate(){cleanup?.();cleanup=null;renderView()}
async function act(key,point){
 if(key==='logout'){sessionStorage.removeItem('cc-session');return go('home')}
 const p=plan,g=p.group,trip='/trips/'+p.id;
 if(['end','leave','report'].includes(key)&&!await ask(key==='report'?'Report this group?':key==='end'?'End this trip?':'Leave this group?',key==='report'?'You’ll leave and block future matches with these members.':'Your current meeting and shared location will no longer be available.'))return;
 if(key==='end')await api(trip,'DELETE',{version:p.version});
 else if(key==='refresh')await api(trip+'/refresh','POST',{});
 else if(['skip','choose','resume'].includes(key))await api(trip+'/choice','POST',{version:p.version,action:key,run_id:p.bus?.run_id});
 else {
  const suffix=['accept','decline'].includes(key)?'vote':key;
  await api('/groups/'+g.id+'/'+suffix,'POST',{version:g.version,vote:key,stop:point});
 }
 go('home')
}
app.addEventListener('click',async ev=>{
 const el=ev.target.closest('button');if(!el)return;
 const d=el.dataset;
 if(d.go)return go(d.go);
 if(d.slide!==undefined){slide=Number(d.slide);welcome();return}
 if(d.next!==undefined)return next();
 if(d.user){user=d.user;sessionStorage.setItem('cc-user',user);plan=null;profile=null;return go(user==='coordinator'?'schedule':'home')}
 if(d.action||d.point){
  el.disabled=true;
   try{await act(d.point?'meeting':d.action,d.point)}
  catch(err){toast(err.message);if(err.status===409)go('home')}
  finally{el.disabled=false}
 }
});
document.addEventListener('visibilitychange',()=>{if(!document.hidden)refresh()});
setInterval(refresh,10000);
go('welcome');
if(parent!==self)api('/schedule').catch(()=>{ /* The introduction stays available offline. */ });

