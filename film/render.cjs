const {createCanvas,loadImage}=require('@napi-rs/canvas'),fs=require('fs'),{spawn}=require('child_process'),{once}=require('events');
const {person,interior,meeting}=require('./people.cjs'),{draw}=require('./world.cjs'),lines=require('./lines.json');
process.chdir(__dirname);
let cv=createCanvas(1920,1080),c=cv.getContext('2d'),pics={},bg=[],ink='#211834',vio='#663aea',white='#fff',t;
const clamp=x=>Math.max(0,Math.min(1,x)),ease=x=>1-(1-clamp(x))**3;
function box(x,y,w,h,r,f){c.fillStyle=f;c.beginPath();c.roundRect(x,y,w,h,r);c.fill()}
function label(s,x,y,size,color=ink,center=false,italic=false,limit=1690){
 c.font=(italic?'italic ':'bold ')+size+'px '+(italic?'Georgia':'Segoe UI');c.fillStyle=color;c.textAlign=center?'center':'left';c.fillText(s,x,y,limit)
}
function circle(x,y,r,col,w=3){c.strokeStyle=col;c.lineWidth=w;c.beginPath();c.arc(x,y,r,0,6.2832);c.stroke()}
function base(dark=false){
 if(!bg[+dark]){
 let b=createCanvas(1920,1080),a=b.getContext('2d'),g=a.createLinearGradient(0,0,1680,1000);
 g.addColorStop(0,dark?'#150f28':'#fbfaff');g.addColorStop(1,dark?'#382570':'#dbceff');a.fillStyle=g;a.fillRect(0,0,1920,1080);
 let l=a.createRadialGradient(1350,500,40,1350,500,800);l.addColorStop(0,dark?'#785ad786':'#b498ff90');l.addColorStop(1,'#9566ff00');a.fillStyle=l;a.fillRect(0,0,1920,1080);bg[+dark]=b}
 c.drawImage(bg[+dark],0,0);
 for(let j=0;j<5;j++)circle(1410,510,230+(j*127+t*21)%635,dark?'#ffffff18':'#ffffff80',2);
}
function pill(s,x,y,col=vio){c.font='bold 26px Segoe UI';box(x,y-40,c.measureText(s).width+58,60,30,col);label(s,x+29,y,26,white)}
function phone(key,x,y,h,dt){
 c.save();c.translate(x,y+8*Math.sin(t*1.4)+45*(1-ease(dt*2)));let sc=h/840;c.scale(sc,sc);
 box(-222,-393,444,852,62,'#26094c16');box(-208,-419,416,838,48,'#8d879a');box(-205,-416,410,832,46,'#121019');box(-195,-397,390,794,36,white);c.clip();
 c.drawImage(pics[key],-195,-397,390,794);
 const taps={intro:[19.5,78,273],bus:[22.5,68,273],cab:[24.5,68,273],sign:[29.5,30,170],arrival:[33.5,30,279],service:[37.5,-155,238],backup:[47.5,-152,-35],upload:[53.5,-88,258],ride:[74.5,90,268],three:[121.5,-90,268],two:[128.5,90,268],accept:[132.5,90,268]};
 if(taps[key]){
  let [at,X,Y]=taps[key],v=(t-at+.27)/.72;
  if(v>=0&&v<1){c.save();c.globalAlpha=1-v;circle(X,Y,14+v*59,vio,6);circle(X,Y,12+v*37,white,4);box(X-9,Y-9,18,18,9,'#b999ff');c.restore()}
 }
 if(key==='radar'){for(let j=0;j<3;j++)circle(0,-144,(t*70+j*60)%180,'#7a48fa80',2)}
 c.restore()
}
const cuts=[
[15,'intro','Campus Chalo','Back to campus, together.','AI-ASSISTED TRAVEL PLANNING'],
[20,'bus','Catch the bus?','Check the timing.','07:30   /   BEFORE THE DELAY'],
[23,'cab','Share a ride?','Find classmates.','BACKUP PLAN'],
[25,'sign','Meet Aarav.','Back after break.','01   /   PROFILE'],
[30,'arrival','How are you','arriving?','02   /   ARRIVAL'],
[34,'service','Patna Junction','08:10 arrival','02   /   TRAIN CONFIRMED'],
[38,'window','15 min to walk.','45 min to wait.','03   /   TIMING'],
[43,'backup','A shared cab?','Only if needed.','04   /   BACKUP'],
[48,'upload','One daily','spreadsheet.','COORDINATOR   /   IMPORT'],
[54,'schedule','Published for','everyone.','DAILY DEPARTURES'],
[58,'radar','Can he make','the bus?','TRAVEL AGENT   /   BUS FIRST'],
[63,'ride','08:10 arrival','08:25 at Gate A','PATNA JUNCTION'],
[69,'ride','08:40 cutoff','08:45 departure','15 MINUTES TO SPARE'],
[75,'selected','Bus selected.','Gate A','SEATS UNVERIFIED'],
[85,'three','08:10  →  09:20','Ready at 09:35','AGENT RECHECK   /   FOG DELAY'],
[90,'schedule','Next bus at noon.','2 h 25 min wait.','WAIT LIMIT   /   45 MIN'],
[96,'radar','Who can ride','together?','TRAVEL AGENT   /   CAB MATCHING'],
[112,'three','Three riders.','09:45 at Gate A','PROPOSAL   /   01'],
[118,'three','Kabir declines.','Plan closed.','HIS CHOICE'],
[123,'two','Aarav + Meera','Two riders.','AGENT REMATCH   /   02'],
[129,'vote','Aarav accepts.','One vote left.','01   /   02'],
[131,'accept','Meera reviews.','Her choice.','01   /   02'],
[133,'agreed','Both agree.','Gate A, 09:45.','02   /   02'],
[135,'shared','Share location','by choice.','MEETING POINT'],
[141,'map','Find each other.','Gate A','PATNA JUNCTION']
];
function product(){
 let [start,key,a,b,d]=cuts.filter(q=>q[0]<=t).pop(),dt=t-start,dark=['radar','map','shared','three'].includes(key);
 base(dark);let x=155+65*(1-ease(dt*2)),col=dark?white:ink;
 if(start===15){a='Campus Chalo';b='Back to campus, together.'}
 pill(d,x,248,dark?'#6541cd':vio);
 label(a,x,417,104,col,false,false,945);
 label(b,x,536,start===15?75:101,dark?'#d1baff':vio,false,true,933);
 if(start>=25&&start<48||start>=112&&start<141){
 let names=start<48?['aarav']:start==118?['kabir']:start===131?['meera']:start===112?['aarav','meera','kabir']:['aarav','meera'];
 names.forEach((n,i)=>person(c,n,x+125+210*i,912,329,t,start===118?'wave':'phone'))
 }else if([58,85,90,96].includes(start)){
 const list={58:['Arrival + walk','Board by 08:40','Bus at 08:45'],85:['Ready at 09:35','Missed 08:45','Check next bus'],90:['45 min limit','145 min wait','Try a cab'],96:['Opted in','Shared pickup','Times overlap']}[start];
 list.forEach((s,i)=>{let xx=x+309*i;c.save();c.globalAlpha=.25+.75*ease(dt-i*.72);box(xx,675,292,95,23,dark?'#ffffff24':white);label(s,xx+146,735,32,col,true,false,264);c.restore()})
 }else{
 let l=790*ease(dt/1.1);box(x,717,790,5,2,'#9574de61');box(x,717,l+.1,5,2,'#9878fb');
 for(let k=0;k<3;k++){let u=x+395*k;box(u-12,707,25,25,13,l>=395*k?'#8961ef':'#c2b4e7');}
 label('Arrival',x,780,30,col);label('Pickup',x+340,780,30,col);label('Campus',x+685,780,30,col);
 }
 const focus=([34,38,48,63,69,118,141].includes(start)?ease((dt-.55)/1.2)*ease((([38,43,54,69,75,123,148][[34,38,48,63,69,118,141].indexOf(start)])-t)/.75):0);
 phone(key,1430,495-focus*(start===141?0:187),887+13*Math.sin(dt*.76)+focus*520,dt);
 if(start>=141&&dt>2){let f=ease((dt-2)/1.4);c.save();c.globalAlpha=f;box(152,565,800,378,44,white);c.clip();c.drawImage(pics.map,0,656,780,369,152,565,800,378);c.restore()}
}
function match(){
 base(true);label('Who can meet at Gate A?',960,170,75,white,true);
 ['aarav','kabir','meera','isha'].forEach((s,i)=>{
 let x=372+i*392,u=t-112-i*.21;c.save();c.globalAlpha=ease(u*2)*(i===3?1-.68*ease(t-114.6):1);
 person(c,s,x,625+60*(1-ease(u*2)),410,t,'idle');
 label(['Aarav','Kabir','Meera','Isha'][i],x,693,46,white,true);
 label(['09:35','09:40','09:45','09:45'][i],x,756,44,'#e1ccff',true,true);
 label(i===3?'AIRPORT':'GATE A',x,817,25,white,true);c.restore()
 });
 if(t>113){let w=784*ease((t-113)/2);box(372,868,w+.01,7,3,'#c197ff');for(let i=0;i<=2;i++)if(w>=392*i)box(357+392*i,855,32,32,16,white)}
}
function agent(){
 base(true);pill('OPTIONAL AI STEP   /   AMAZON BEDROCK',620,160);
 label('How the agent chooses a group',960,296,82,white,true);
 label('When valid plans cover the same number of students',960,376,45,'#d9caff',true,true);
 ['Group size','Transfer time','Waiting time'].forEach((s,i)=>{
  let x=445+i*515,u=ease((t-101.35-i*.56)*1.25);
  c.save();c.globalAlpha=u;c.translate(x,560+50*(1-u));
  circle(0,0,93+6*Math.sin(t*2+i),'#ae92ff55',3);circle(0,0,79,'#a487f4',3);
  if(!i){for(let j=-1;j<2;j++){let h=j===0?-13:5;box(37*j-11,h-22,22,22,11,white);box(37*j-16,h+6,32,30,13,'#c4a7ff')}}
  if(i===1){box(-46,-4,92,8,4,'#c4a7ff');for(let j of [-1,1])box(j*44-10,-10,20,20,10,white);box(-45+75*((t*.6)%1),-10,20,20,10,vio)}
  if(i===2){circle(0,0,45,white,5);c.rotate(t*.72);box(-3,-35,6,38,3,white);box(-3,-3,30,6,3,white);c.rotate(-t*.72)}
  label(s,0,160,47,white,true);c.restore()
 });
 label('This replay uses rules. Riders always have the final say.',960,865,38,'#e5d7ff',true)
}
function fog(){
 for(let k=0;k<4;k++){
  let y=450+k*125+Math.sin(t*.73+k)*100,x=(t*135+k*624)%3080-580;
  c.save();c.translate(x,y);c.scale(1,.38);
  let g=c.createRadialGradient(0,0,0,0,0,1070);g.addColorStop(0,'#d5e4ff85');g.addColorStop(1,'#d5e4ff00');
  c.fillStyle=g;c.fillRect(-1070,-1070,2140,2140);c.restore()
 }
}
function cloud(u){
 base(true);
 pill('AWS ARCHITECTURE   /   PROPOSED DEPLOYMENT',95,98,'#6b42cc');
 label('Local replay',1610,97,32,'#dfd4ff');
 label('How a delay changes the plan',95,215,80,white);
 const nodes=[
 ['Amazon EventBridge','Schedules arrival checks',0.6],
 ['AWS Lambda','Rechecks bus and cab options',2.1],
 ['Amazon DynamoDB','Stores trips and votes',4.1],
 ['Amazon Cognito','Authenticates students',6.6],
 ['Amazon API Gateway','Routes requests to Lambda',8.1],
 ['Amazon Bedrock','Nova Micro ranks valid groups',10.4]];
 nodes.forEach(([name,role,at],i)=>{
  const x=95+590*(i%3),y=i<3?285:490,k=ease((u-at)*2.2);
  c.save();c.translate(x,y);box(0,0,545,164,31,'#ffffff13');
  if(k){c.globalAlpha=k;box(0,0,545,164,31,i===5?'#6a3bdb':'#faf8ff');c.globalAlpha=1}
  const fg=k>.45&&i!==5?ink:white;
  label(name,29,66,42,fg,false,false,490);label(role,30,119,31,fg,false,false,482);
  if(u>=at&&u<at+2.1)box(29,144,485*ease((u-at)/2)+.1,6,3,'#ffb348');
  if(i<2){label('→',568,96,36,white,true)}
  c.restore()
 });
 label('Access & monitoring',99,744,34,'#ddcaff');
 label('AWS IAM     /     AWS Secrets Manager     /     Amazon CloudWatch Logs',525,744,35,white);
 label('Deployment',99,826,34,'#ddcaff');
 label('AWS SAM     /     AWS CloudFormation     /     Amazon S3',525,826,35,white);
 const line=require('./aws-lines.json').find(([a,b])=>u>=a&&u<b);
 if(line){box(45,930,1830,100,28,'#100b20dd');label(line[2],960,994,36,white,true,false,1750)}
 const edge=Math.min(u,13-u);
 if(edge<.33)box(-2300+4400*(u<1?.5+edge/.66:.5-edge/.66),0,2220,1080,0,vio);
}
function frame(s){
 if(s>=165){t=s;cloud(t-165);return}
 t=s;c.save();c.fillStyle=ink;c.fillRect(0,0,1920,1080);
 if(t<6||t>=78&&t<85||t>=155&&t<160){
 draw(c,t);
 if(t<85)fog();
 if(t<6){pill('PATNA    /    WINTER BREAK',106,129,'#211834d9');label('When the fog rolls in',106,286,84,white,false,true)}
 if(t>=78&&t<85){box(0,0,1920,1080,0,'#11082875');label('+70 min',950,435,178,white,true,true);label('WINTER FOG   /   TRAIN DELAYED',960,533,38,white,true)}
 }else if(t<15){
 interior(c,t);[[6.4,'Train delayed by 70 min'],[8.7,'Anyone reaching Patna?'],[11.1,'Who’s sharing a cab?']].forEach(([at,msg],i)=>{
 if(t<at)return;let x=1075+75*(1-ease((t-at)*2))+i%2*85;box(x,231+154*i,650,108,44,i?white:vio);label(msg,x+40,299+154*i,42,i?ink:white)})
 }else if(t>=160){base(true);label('Campus Chalo',960,460,149,white,true);label('Back to campus, together.',960,600,84,'#decfff',true,true);label('App illustrations by Storyset     •     Map data © OpenStreetMap contributors',960,834,26,white,true)}
 else if(t>=148)meeting(c,t);else if(t>=101&&t<112)agent();else if(t>=112&&t<116)match();else product();
 if(t>=15&&t<148){box(66,38,340,53,26,'#221b37');label('REPLAY   /   FICTIONAL DATA',236,73,21,white,true)}
 const line=lines.find(([a,b])=>t>=a&&t<b);
 if(line&&t<160){let msg=line[2];c.font='bold 36px Segoe UI';let width=Math.min(1780,c.measureText(msg).width+72);box(960-width/2,963,width,80,25,'#140f23ec');label(msg,960,1015,36,white,true,false,width-55)}
 for(let at of [15,48,78,85,101,112,148,155,160])if(Math.abs(t-at)<.33){let u=(t-at+.33)/.66;box(-2300+4400*u,0,2220,1080,0,vio)}
 c.restore()
}
async function main(){
 for(let f of fs.readdirSync('assets'))if(f.endsWith('.png'))pics[f.slice(0,-4)]=await loadImage('assets/'+f);
 let [a,b]=process.argv.slice(2).map(Number);
 if(process.argv[2]==='cloud'){frame(176.4);fs.writeFileSync('build/aws.png',cv.toBuffer('image/png'));return}
 if(!b){let grid=createCanvas(1600,1575),g=grid.getContext('2d');[3,10,18,27,32,40,45,51,60,67,81,89,94,104,110,116,120,125,130,132,134,139,145,152,158,162,70,100].forEach((s,i)=>{frame(s);g.drawImage(cv,i%4*400,Math.floor(i/4)*225,400,225)});fs.writeFileSync('build/story.jpg',grid.toBuffer('image/jpeg',94));return}
 const enc=spawn('ffmpeg',['-v','error','-y','-f','rawvideo','-pix_fmt','rgba','-s','1920x1080','-r','30','-i','-','-c:v','libx264','-threads','3','-preset','veryfast','-crf','17','-pix_fmt','yuv420p','build/'+a+'.mp4'],{stdio:['pipe','inherit','inherit']});
 for(let i=a*30;i<b*30;i++){frame(i/30);if(!enc.stdin.write(cv.data()))await once(enc.stdin,'drain');if(i%300===0)console.log(i/30)}
 enc.stdin.end();process.exitCode=(await once(enc,'close'))[0]
}
main()

