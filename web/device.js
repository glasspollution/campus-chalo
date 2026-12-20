// Mount the same application for real phones and the desktop demonstration.
// The iframe gives its controls, maps, dialogs and fixed navigation a phone viewport.
const nativePhone = matchMedia('(max-width: 670px), (pointer: coarse) and (max-height: 550px)');
if (self !== top || nativePhone.matches) {
  if (self !== top) document.documentElement.classList.add('in-phone');
  await import('./app.js');
} else {
  document.documentElement.classList.add('showcase');
  document.body.innerHTML = `<main class="studio" aria-label="Interactive Campus Chalo mobile app">
    <div class="device">
      <div class="rim"><div class="glass">
        <div class="status" aria-hidden="true">
          <span id="device-time"></span>
          <span class="island"></span>
          <svg width="69" height="15" viewBox="0 0 69 15" fill="currentColor">
            <rect x="0" y="9" width="3.3" height="4" rx="1"/>
            <rect x="4.5" y="7" width="3.3" height="6" rx="1"/>
            <rect x="9" y="4" width="3.3" height="9" rx="1"/>
            <rect x="13.5" y="1" width="3.3" height="12" rx="1"/>
            <path d="M21 5Q29 -2 37 5L35.2 6.9Q29 1.6 22.8 6.9ZM24 8.2Q29 3.7 34 8.2L32 10.1Q29 7.7 26 10.1ZM27 11.5Q29 9.5 31 11.5L29 13.7Z"/>
            <rect x="42" y="1.6" width="23" height="11.7" rx="3.4" stroke="currentColor" fill="none" opacity=".48"/>
            <rect x="43.7" y="3.3" width="19.6" height="8.3" rx="1.8"/>
            <path d="M66.5 5.2q3 2.4 0 4.6z" opacity=".6"/>
          </svg>
        </div>
        <iframe title="Campus Chalo" src="/web/index.html" allow="geolocation 'self'"></iframe>
        <div class="gesture" aria-hidden="true"></div>
      </div></div>
    </div>
  </main>`;
  const device=document.querySelector('.device');
  const fit=()=>{
    const width=innerWidth, height=innerHeight;
    const scale=Math.min((height-36)/864,(width-32)/414,1.2);
    device.style.setProperty('--scale',scale);
  };
  const time=document.querySelector('#device-time');
  let replayTime;
  const tick=()=>time.textContent=replayTime||new Intl.DateTimeFormat('en-GB',{hour:'2-digit',minute:'2-digit'}).format(Date.now());
  tick();setInterval(tick,15000); fit();addEventListener('resize',fit);
  const frame=document.querySelector('iframe');
  window.addEventListener('message',event=>{
    if(event.source!==frame.contentWindow||event.origin!==location.origin)return;
    if(/^\d{2}:\d{2}$/.test(event.data?.replayTime)){replayTime=event.data.replayTime;tick()}
  });
  frame.addEventListener('load',()=>{
    const body=frame.contentDocument.body;
    const sync=()=>device.classList.toggle('showing-intro',!!body.querySelector('.welcome'));
    new MutationObserver(sync).observe(body.querySelector('#app'),{childList:true});
    sync();
  });
  document.addEventListener('keydown',event=>{
    if(['ArrowLeft','ArrowRight'].includes(event.key)){
      frame.contentDocument.dispatchEvent(new KeyboardEvent('keydown',{key:event.key}));
    }
  });
}
