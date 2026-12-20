const {chromium}=require('playwright'),{spawn}=require('child_process');
const server=spawn('python',['-m','backend.server','--port','8143','--db','film/build/'+Date.now()+'.db'],{windowsHide:true});
let browser,p;
server.stderr.pipe(process.stderr);
server.stdout.once('data',async()=>{
try{
 browser=await chromium.launch({channel:'chrome',headless:true});
 p=await browser.newPage({viewport:{width:390,height:794},deviceScaleFactor:2});
 p.setDefaultTimeout(4500);
 const tap=s=>p.locator(s).first().click(), wait=s=>p.locator(s).first().waitFor();
 const shot=async (n,d=590)=>{await p.waitForTimeout(d);await p.screenshot({path:'film/assets/'+n+'.png'});console.log(n)};
 await p.goto('http://127.0.0.1:8143');await wait('.next');
 for(let n of ['intro','bus','cab']){await shot(n);await tap('.next')}
 await p.fill('[name=alias]','Aarav');await shot('sign');await tap('.cj-cta');
 await tap('[data-mode=train]');await tap('text=Use replay train');await shot('arrival');await tap('.cj-cta');
 await tap('[name=candidate]');await shot('service');await tap('.cj-cta');
 await p.fill('[name=wait]','45');await shot('window');await tap('.cj-cta');
 await p.check('[name=cab]');await shot('backup');await tap('.cj-cta');await shot('radar',340);
 await wait('#ride');
 const profile=()=>tap('.dock [data-go=profile]');
 const account=async name=>{await profile();await tap('[data-user='+name+']');await wait('#ride')};
 await profile();await tap('[data-action=end]');await tap('text=Confirm');await p.waitForTimeout(650);
 if(!await p.locator('[data-user=aarav]').isVisible())await profile();
 await tap('[data-user=aarav]');await wait('#ride');await shot('ride');await tap('[data-action=choose]');await wait('text=Bus selected');await shot('selected');
 await tap('.dock [data-go=schedule]');await shot('schedule');await profile();await tap('[data-user=coordinator]');
 await p.setInputFiles('#sch-file','fixtures/schedule.csv');await tap('#sch-preview');await wait('#sch-publish');await shot('upload');await tap('#sch-publish');await p.waitForTimeout(450);
 await profile();await tap('#advance button');await wait('text=/Replay · 07:40/');
 await account('kabir');await shot('three',3900);await tap('[data-action=decline]');await p.waitForTimeout(350);
 await account('aarav');await shot('two');await tap('[data-action=accept]');await shot('vote');
 await account('meera');await shot('accept');await tap('[data-action=accept]');await wait('[data-map-action=share]:visible');await shot('agreed');
 await tap('[data-map-action=share]');await wait('text=Stop sharing');
 await account('aarav');await wait('.campus-pin.peer');await tap('[data-map-action=share]');await wait('text=Stop sharing');await shot('shared');
 await tap('.dock [data-go=map]');await shot('map',3800);
}catch(e){console.error(e);console.log(await p?.locator('body').innerText());process.exitCode=1}finally{await browser?.close();server.kill()}
})
