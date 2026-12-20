// Campus Chalo character rig. Coordinates are in local model space.
function kit(c){
  const grad=(g,colors)=>{colors.forEach((s,i)=>g.addColorStop(i/(colors.length-1),s));return g}
  function paint(f){c.fillStyle=f;c.fill()}
  return {
    box(x,y,w,h,r,f){c.beginPath();c.roundRect(x,y,w,h,r);paint(f)},
    oval(x,y,w,h,f,a=0){c.beginPath();c.ellipse(x,y,w,h,a,0,Math.PI*2);paint(f)},
    line(x,y,u,v,w,f){c.beginPath();c.moveTo(x,y);c.lineTo(u,v);c.strokeStyle=f;c.lineWidth=w;c.lineCap='round';c.stroke()},
    curve(x,y,u,v,a,b,w,f){c.beginPath();c.moveTo(x,y);c.quadraticCurveTo(u,v,a,b);c.strokeStyle=f;c.lineWidth=w;c.lineCap='round';c.stroke()},
    linear:(a,b,x,y,...colors)=>grad(c.createLinearGradient(a,b,x,y),colors),
    glow:(x,y,r,...colors)=>grad(c.createRadialGradient(x,y,0,x,y,r),colors)
  }
}
const {sin,cos}=Math;
const clamp=a=>Math.min(1,Math.max(0,a));
function person(c,name,x,y,h,t,pose='idle'){
  const {box,oval,line,curve,linear,glow}=kit(c);
  const a=name==='aarav',m=name==='meera',k=name==='kabir',girl=m||name==='isha';
  const [light,base,dark]=a?['#6480bd','#34487a','#162043']:m?['#e9dfff','#ad90f8','#6751b6']:k?['#97e5bb','#369379','#19485c']:['#ffbb9b','#e56671','#7f314f'];
  const walk=pose==='walk',phone=pose==='phone',wave=pose==='wave',sit=pose==='seated';
  const stride=walk?sin(t*9):0,bob=walk?4*Math.abs(stride):1.45*sin(t*3.6);
  c.save();c.translate(x,y);c.scale(h/400,h/400);c.translate(0,-400);
  const hair=linear(-40,0,42,144,'#55404b','#281e33','#140f26');
  const skin=glow(-25,67,112,k?'#e69f73':'#ffc597',k?'#b36243':'#e28d5d','#a0483f');
  const coat=linear(-60,170,50,265,light,base,dark);
  if(!sit)oval(0,396,87,10,'#190f3826');
  for(const s of [-1,1]){
    const leg=linear(0,278,0,382,'#161935','#46506b','#292844');
    const foot=s*(25+stride*29),floor=382-Math.max(0,s*cos(9*t))*Math.abs(stride)*24;
    if(sit){line(s*24,270,36+s*33,279,42,leg);line(36+s*33,279,36+s*38,380,38,leg);continue}
    line(s*23,270,foot,floor,38,leg);
    box(foot-21,floor-11,49,26,12,'#faf3df');box(foot-21,floor+9,49,6,3,'#c5bddb');
    line(foot-3,floor-6,foot+9,floor-6,4,base);
  }
  c.translate(0,-bob);
  if(girl)box(-71,39,142,180,61,hair);
  if(!girl){
    box(-89,154,112,120,28,linear(-89,160,-30,200,a?'#ffdf73':'#475470',a?'#f6ab25':'#28283d',a?'#a3491e':'#151525'));
    box(-96,201,40,54,13,a?'#ffc446':'#34334f');line(-89,212,-63,212,3,'#854031');
  }
  if(m){
    box(-104,240,8,84,3,'#61556e');box(-136,240,8,84,3,'#61556e');
    line(-133,241,-96,241,9,'#4a3752');
    for(const p of [-145,-94])oval(p,388,8,10,'#292445');
    box(-163,287,87,100,20,linear(-163,300,-73,340,'#fff9ea','#f2cfac','#b48272'));
    for(let i=0;i<4;i++)line(-148+i*17,306,-148+i*17,366,5,'#a77a654d');
    box(-107,305,19,25,5,base);
  }
  box(-53,153,106,130,34,coat);box(-47,266,94,14,6,dark);
  box(-34,228,68,29,11,'#ffffff19');line(0,189,0,262,2,'#ffffff38');
  for(const s of [-1,1]){
    curve(s*40,164,s*32,191,s*36,219,10,a?'#ed9d2d':dark);
    line(s*30,209,s*40,208,5,'#ede1cc');
    line(s*11,185,s*14,211,3,'#ffedd9');
  }
  oval(0,159,63,27,dark);oval(0,161,61,20,base);
  box(-19,128,38,43,16,'#bc6443');
  const tilt=phone||sit?.115:wave?-.08:.032*sin(2*t);
  c.save();c.translate(0,140);c.rotate(tilt);c.translate(0,-140);
  for(const s of [-1,1]){
    oval(s*61,92,14,18,'#d87f5e');oval(s*64,93,6,9,'#a94e41');
    if(girl)oval(s*64,109,5,5,'#ffe28f');
  }
  oval(0,76,70,74,hair);
  box(-62,28,124,126,54,skin);
  for(const s of [-1,1])oval(s*41,112,20,16,glow(s*41,112,20,'#ea565698','#ff505000'));
  if(girl){
    oval(-36,36,49,23,hair,-.63);oval(40,37,42,23,hair,.8);
    if(!m)oval(-42,16,27,24,hair);
    line(-53,42,-45,49,6,light);
  }else{
    oval(-17,28,58,24,hair,-.25);oval(41,35,34,21,hair,.73);
    for(let i=0;i<4;i++)oval(-46+i*23,21-5*sin(i),27,16,hair,-.44);
    curve(-53,30,-38,12,-21,14,4,'#ffffff1a');
  }
  if(a){
    curve(-69,89,-69,-3,0,5,7,'#23253a');curve(0,5,70,-1,69,89,7,'#23253a');
    for(const s of [-1,1]){
      box(s*66-12,70,24,48,11,'#171626');box(s*70-8,75,16,38,8,'#535477');
      line(s*71,87,s*71,96,4,'#ffbf4d')
    }
  }
  const blink=Math.min(1,.07+Math.abs(sin(t*1.12+name.length))*17);
  const worried=sit?clamp((t-7)*2):0;
  for(const s of [-1,1]){
    const u=s*26;
    curve(u-s*12,73-worried*7,u,66,u+s*11,72+worried*4,5,'#4a2930');
    oval(u,93,10,12*blink,'#fff1e5');
    const eye=u+(phone||sit?4:wave?2:0);
    oval(eye,93+(phone||sit?2:0),7.7,10*blink,'#26182c');
    oval(eye-2,89,3,3*blink,'#fff');
    if(k)curve(u-18,85,u,127,u+18,85,3,'#422531');
  }
  curve(-3,105,1,111,6,106,3,'#b35c42');
  curve(-13,123,1,136-worried*23,14,122,4,'#7b3236');
  c.restore();
  function arm(s,ex,ey,hx,hy){
    line(s*50,188,ex,ey,29,dark);line(s*49,185,ex,ey,26,base);
    line(ex,ey,hx,hy,25,linear(ex,ey,hx,hy,base,light));oval(hx,hy,13,15,'#ed9e6d');
    oval(hx-7*s,hy+3,8,7,'#faad76');
  }
  arm(-1,-66,222,m?-96:-63+stride*14,m?240:252);
  if(wave){
    const wx=91+sin(t*11)*15;
    arm(1,89,192,wx,141);
    for(let i=0;i<3;i++)line(wx-7+i*7,136,wx-10+i*10,121+Math.abs(i-1)*3,6,'#f1a674');
  }else if(phone||sit){
    arm(1,72,234,52,201);
    c.save();c.translate(51,180+sin(t*3)*2);c.rotate(.17);
    box(-18,-30,36,65,7,'#18182d');box(-16,-30,32,61,6,linear(-12,-30,17,20,'#dad2ff','#725cd2'));
    oval(-8,-21,5,5,'#30244b');oval(-8,-22,2,2,'#8fbef5');oval(16,18,6,11,'#eea571');c.restore();
  }else arm(1,66,222,63-stride*14,252);
  c.restore();
}

function interior(c,t){
  const {box,line,glow,linear,oval}=kit(c);
  c.save();
  box(0,0,1920,1080,0,linear(0,0,0,1080,'#121b39','#42496e','#191735'));
  box(-130,61,1340,640,85,'#0f162b');
  c.save();box(-120,81,1305,580,75,linear(0,81,0,661,'#3a548e','#accae4','#395180'));c.clip();
  for(let i=0;i<27;i++){
    const x=((i*95+t*120)%2610)-160;
    oval(x,590,183,139+80*sin(i),'#41598e77')
  }
  for(let i=0;i<9;i++){
    const x=(i*275+t*470)%2475-130;
    line(x,380,x,740,9,'#293d5d');line(x,380,x+42,380,8,'#283952');
    oval(x+42,380,111,111,glow(x+42,380,111,'#ffe097de','#ffc67500'));
    box(x+19,379,42,9,4,'#fff2bb');
  }
  line(0,81,394,661,80,'#ffffff10');line(96,81,490,661,28,'#ffffff15');c.restore();
  box(0,685,1210,18,8,'#656e89');
  box(0,840,1920,350,40,linear(0,840,0,1080,'#546087','#212444'));
  box(-90,260,437,865,96,linear(-90,300,355,300,'#262d56','#475687','#212a52'));
  box(-30,263,357,176,42,'#7988aa');line(0,454,284,454,5,'#141c39');
  oval(219,10,655,530,glow(219,10,650,'#ffc08270','#ff9e4800'));
  box(-100,0,630,29,14,'#ffdaa2');
  person(c,'aarav',478+sin(t*6)*2,1209+sin(t*8)*3,1082,t,'seated');
  box(-103,821,477,211,61,linear(0,821,0,1032,'#424c75','#151734'));
  box(674,0,1246,1080,0,linear(674,0,1520,0,'#18163100','#161731ed','#0f1027'));
  c.restore();
}

function meeting(c,t){
  const {box,line,oval,linear,glow}=kit(c);
  c.save();
  const p=clamp((t-148)/3.7),u=p*p*(3-2*p),z=1+.017*(t-148);
  c.translate(960,540);c.scale(z,z);c.translate(-960,-540);
  box(0,0,1920,1080,0,linear(0,0,0,730,'#9ea7d4','#ffca89','#fff3c5'));
  for(let i=0;i<16;i++){
    box(i*128,440+64*sin(i),120,290,3,'#975a6f30');
    oval(i*138,631,107,64+22*sin(i),'#85627550');
  }
  box(0,700,1920,380,0,linear(0,700,0,1080,'#f8cf99','#ad7782'));
  for(let i=-14;i<=14;i++)line(960+i*92,700,960+i*293,1080,2,'#71435638');
  for(let i=0;i<8;i++)line(0,700+i*i*9,1920,700+i*i*9,3,'#71435630');
  for(const x of [218,1702]){
    box(x-44,0,88,725,4,linear(x-44,0,x+44,0,'#392c45','#89606a','#52374c'));
    box(x-70,603,140,157,9,'#503048');
    line(x,355,x-290,65,41,'#443048');line(x,355,x+290,65,41,'#443048');
  }
  box(0,0,1920,119,0,'#29223a');box(0,106,1920,16,4,'#714354');
  for(const x of [420,1500]){
    line(x,107,x,238,6,'#27213c');oval(x,240,38,39,'#ffefbe');
    box(x-48,203,96,37,16,'#3e3042');
    oval(x,257,200,200,glow(x,257,200,'#ffcc738c','#ffcb6e00'));
  }
  for(const x of [797,1123])line(x,109,x,181,10,'#342640');
  box(698,169,524,142,23,'#231c34');box(705,175,510,127,18,'#ffbc4b');
  c.font='bold 86px Arial';c.textAlign='center';c.fillStyle='#251b35';c.fillText('GATE A',960,268);
  oval(1710,541,690,690,glow(1710,541,690,'#ffda91ab','#ffc17000'));
  for(const s of [-1,1]){
    const x=960+s*(760-560*u),y=828+40*u;
    oval(x-61,y,175,21,'#42244538',-.05);
    c.save();c.translate(x,y);c.scale(-s,1);
    person(c,s<0?'aarav':'meera',0,0,428+48*u,t+(s>0?.42:0),p<1?'walk':'wave');c.restore();
  }
  c.restore();
}
module.exports={person,interior,meeting};
