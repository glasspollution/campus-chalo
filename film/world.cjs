/* Original layered environments. World coordinates are in a 1920 x 1080 frame. */
function draw(c,t) {
  const {sin,cos,PI}=Math, tau=PI*2
  let seed=44
  const random=()=> (seed=seed*16807%2147483647)/2147483647
  function rect(x,y,w,h,f,r=0){
    c.fillStyle=f
    if(r){c.beginPath(); c.roundRect(x,y,w,h,r); c.fill()}else c.fillRect(x,y,w,h)
  }
  function line(x,y,X,Y,color,width=2){
    c.beginPath(); c.moveTo(x,y); c.lineTo(X,Y); c.lineWidth=width; c.strokeStyle=color;c.stroke()
  }
  function shape(f,x,y,...xy){
    c.fillStyle=f;c.beginPath();c.moveTo(x,y)
    for(let i=0;i<xy.length;i+=2)c.lineTo(xy[i],xy[i+1])
    c.closePath();c.fill()
  }
  function disc(x,y,w,h,f){
    c.fillStyle=f;c.beginPath();c.ellipse(x,y,w,h,0,0,tau);c.fill()
  }
  function fade(y,Y,...colors){
    const g=c.createLinearGradient(0,y,0,Y)
    colors.forEach((f,i)=>g.addColorStop(i/(colors.length-1),f))
    return g
  }
  function glow(x,y,r,color){
    const g=c.createRadialGradient(x,y,0,x,y,r)
    g.addColorStop(0,color);g.addColorStop(1,color.slice(0,7)+'00');disc(x,y,r,r,g)
  }
  function group(x,y,k,fn){
    c.save();c.translate(x,y);c.scale(k,k);fn();c.restore()
  }
  const gold='#ffdc90',dark='#121730',white='#fffce6'
  function lamp(x,y,k){
    group(x,y,k,()=>{
      rect(-6,0,12,512,dark);rect(-13,385,26,130,dark,5)
      line(0,55,60,-5,dark,7);rect(-6,-7,96,11,dark,5)
      disc(88,5,31,17,dark)
      shape('#ffda8830',65,9,112,9,224,512,-80,512)
      glow(88,13,143,'#ffad5480');glow(88,13,48,gold)
      disc(88,13,22,6,white)
    })
  }
  function coach(loco){
    const end=loco?610:830
    rect(0,-154,end,156,dark,21)
    for(const x of [70,137,end-145,end-78]){
      disc(x,-33,33,33,dark);disc(x,-33,25,25,'#393e5a');disc(x,-33,10,10,dark)
    }
    rect(-20,-235,41,152,'#242539',9)
    rect(0,-264,end,199,fade(-264,-65,'#c6d6eb','#667094','#353562','#252540'),24)
    rect(0,-235,end,148,loco?'#ede1ca':'#6451aa',8)
    rect(0,-200,end,76,loco?'#9d4347':'#332e59')
    rect(0,-111,end,6,gold)
    rect(0,-83,end,9,'#161b35')
    if(loco){
      rect(34,-285,266,25,'#40435d',6)
      for(let i=0;i<3;i++)line(325,-268+i*5,409,-268+i*5,dark)
      line(344,-275,279,-305,dark,6);line(279,-305,352,-356,dark,5);line(311,-356,397,-356,dark,6)
      for(let i=0;i<4;i++){
        rect(44+i*85,-218,71,78,'#646379',4)
        for(let j=0;j<9;j++)rect(47+i*85,-213+8*j,65,3,dark)
      }
      rect(447,-230,68,138,'#bcb7b6',5);rect(456,-218,50,66,dark,5)
      rect(534,-224,61,72,'#2a2b41',6);rect(540,-219,49,60,gold,4)
      disc(572,-183,10,11,'#44374c');disc(571,-158,17,17,'#44374c')
      c.translate(610,0)
      shape('#1a1a30',-7,-263,107,-287,143,-217,143,-77,91,-41,-7,-45)
      shape('#d3c7ba',-7,-251,100,-272,132,-216,132,-89,-7,-61)
      shape('#9c4645',-7,-142,132,-170,132,-130,-7,-102)
      for(let i=0;i<2;i++){
        const x=i*63,y=-i*13
        shape('#242440',x+2,y-223,x+57,y-234,x+62,y-171,x+6,y-159)
        shape('#5b5d86',x+7,y-218,x+51,y-226,x+52,y-212,x+8,y-181)
        disc(x*1.55+15,y-99,11,12,white)
      }
      shape('#ffeaab20',66,-248,850,-238,850,45,58,-228)
      glow(58,-240,166,'#ffaf4b9f');glow(58,-240,57,gold);disc(58,-240,20,11,white)
      glow(70,-103,95,'#ffb3558c')
      return
    }
    for(let i=0;i<11;i++){
      const x=65+64*i
      rect(x,-208,49,70,'#221e3e',8)
      rect(x+4,-204,41,60,fade(-204,-144,i%3?white:'#dba16c','#ff993f'),5)
      if(i%4){
        disc(x+22,-168,10,12,'#51364b');disc(x+22,-148,17,8,'#51364b')
      }
      rect(x,-192,46,3,'#ca7c4b')
    }
    for(const x of [10,765]){
      rect(x,-221,50,136,'#433685',6);rect(x+10,-210,30,62,gold,8);rect(x+5,-134,5,15,white)
    }
    rect(0,-246,end,3,'#e4e4ff')
  }
  function train(s){
    rect(0,0,1920,1080,fade(0,1080,'#121a41','#576499','#abbbcf','#57698c','#151930'))
    for(let i=0;i<95;i++)disc(random()*1920,random()*323,1.1,1.1,'#f9e4ff8a')
    glow(1521,208,261,'#dedcff76');disc(1521,208,72,72,'#fff0dc')
    for(let l=0;l<3;l++){
      const color=['#7682a4','#66749a','#546385'][l]
      for(let i=-3;i<45;i++){
        const x=i*53-s*(6+l*8),y=418+76*l-85*random()+47*sin(i*.44)
        rect(x,y,75,760-y,color);rect(x+7,y-15,26,19,color)
        for(let j=0;j<3;j++)rect(x+7+j*15,y+15,7,10,random()>.48?'#ffe8b1ad':'#38476950')
      }
    }
    rect(0,260,1920,480,fade(260,732,'#b9d4ed00','#dae4ef86','#aabbdb'))
    for(let i=0;i<6;i++){
      const x=i*562-(s*109)%562;lamp(x,302+x*.05,.72)
    }
    rect(0,685,1920,395,fade(685,1080,'#5b6994','#101328'))
    c.save();c.translate(0,736);c.transform(1,.071,0,1,0,0)
    for(let i=0;i<44;i++){
      const x=i*52-(s*127)%52
      line(x,-24,x-96,59,'#181935',16)
    }
    for(const y of [-17,5,42]){
      rect(0,y,1920,12,dark);rect(0,y,1920,3,'#a0afbc')
    }
    line(0,-357,1920,-357,'#2f354b',4)
    for(let i=0;i<5;i++){
      const x=i*780-(s*127)%780
      rect(x,-481,13,431,'#30334e')
      line(x,-481,x+126,-358,'#30334e',5);line(x,-358,x+153,-358,'#30334e',6)
      c.beginPath();c.moveTo(x,-461);c.quadraticCurveTo(x+390,-323,x+780,-461);c.strokeStyle='#3b415c';c.lineWidth=3;c.stroke()
    }
    const x=180+s*269
    for(let i=0;i<4;i++)group(x-i*840,0,1,()=>coach(i===0))
    rect(0,7,1920,247,fade(7,254,'#a3afd144','#32355c65','#18192d00'))
    for(let i=0;i<14;i++){
      const X=(x+600-i*153+2200)%2200
      shape('#ffd87919',X,8,X+59,8,X+18,152,X-127,152)
    }
    c.restore()
    rect(0,450,1920,623,fade(450,1073,'#b2c8ed00','#c3d6ef11','#b4c5e941','#151631'))
    for(let i=0;i<4;i++){
      const X=440+i*1630-s*412;lamp(X,195+X*.068,1.57)
    }
    for(let i=0;i<120;i++){
      const x=(random()*2600-s*80+2600)%2600
      disc(x,random()*1020+10*s,2,2,'#ffffff55')
    }
  }
  function campus(s){
    rect(0,0,1920,1080,fade(0,650,'#9fc9e8','#fff2c8','#ffca85'))
    c.save();c.translate(960,570);c.scale(1+s*.019,1+s*.019);c.translate(-960,-570)
    for(let i=0;i<70;i++)disc(i*32,528+random()*90,90,103,'#ceac78')
    const brick='#b66450',cream='#ffe8b4',shade='#633850'
    function tower(x,y,w,n){
      rect(x,y,w,650-y,brick);rect(x-12,y-12,w+24,18,cream);rect(x,y+6,w,12,'#8c4845')
      for(let j=y+30;j<607;j+=98){
        for(let i=0;i<n;i++){
          const X=x+(i+.5)*w/n
          disc(X,j+18,19,19,cream);rect(X-19,j+18,38,45,cream)
          disc(X,j+18,13,13,shade);rect(X-13,j+18,26,45,shade)
          rect(X-2,j+5,4,58,cream)
        }
        rect(x-5,j+70,w+10,7,cream)
      }
    }
    tower(340,393,1240,20)
    for(let x of [490,1250])tower(x,310,180,3)
    tower(835,276,250,4)
    rect(877,135,166,198,brick);rect(864,130,192,15,cream)
    disc(960,135,78,68,'#684456');rect(866,133,188,15,cream)
    line(960,79,960,29,shade,4);disc(960,43,7,7,gold)
    disc(960,231,64,64,shade);disc(960,231,57,57,cream)
    for(let i=0;i<12;i++){
      const u=i*PI/6;line(960+cos(u)*44,231+sin(u)*44,960+cos(u)*50,231+sin(u)*50,shade,4)
    }
    line(960,231,934,213,shade,8);line(960,231,981,196,shade,5)
    shape(cream,797,381,960,301,1123,381)
    shape(brick,844,371,960,319,1076,371)
    rect(829,381,262,249,shade)
    for(let x of [829,862,1034,1067])rect(x,381,24,249,cream)
    rect(0,610,1920,490,'#96af72')
    shape('#fff1bf',849,607,1071,607,1880,1080,40,1080)
    shape(fade(600,1050,'#f8c98c','#81667a'),863,607,1057,607,1810,1080,110,1080)
    for(let i=0;i<6;i++){
      const x=100+i*94
      line(960-x,634+i*68,960+x,634+i*68,'#55386420',7+i*3)
    }
    for(const d of [-1,1]){
      for(let j=1;j<=5;j++){
        const k=.27*Math.pow(1.56,j-1)
        group(960+d*595*k,570+200*k,k,()=>{
          const trunk='#463343'
          rect(-25,-540,50,540,trunk,17)
          for(let i=-1;i<=1;i++)line(0,-205,i*165,-505,trunk,20)
          for(let i=0;i<33;i++){
            const x=random()*435-218,y=-680+random()*269
            disc(x,y,109,120,['#406052','#477353','#618653','#87a147'][i%4])
            disc(x-d*49,y-49,59,62,'#ffd55861')
          }
          disc(-d*42,-13,116,46,'#395d48');disc(d*86,-18,98,57,'#6e8c45')
          for(let i=0;i<11;i++)disc(random()*214-102,-random()*47,7,7,i%2?gold:'#ff9a69')
        })
      }
    }
    glow(1242,289,600,'#ffd674ba');glow(1242,289,214,'#fff2bd')
    const k=.48+1.14*Math.exp(-s*.42)
    group(960-83*k,547+265*k,k,()=>{
      disc(0,0,233,31,'#381f4244')
      for(const x of [-168,114])rect(x,-101,54,108,'#25223b',13)
      rect(-183,-161,366,139,fade(-161,-22,'#fffef3','#ffeed3','#c3977b'),45)
      shape('#fff8df',-156,-152,-109,-231,109,-231,156,-152)
      rect(-115,-237,230,44,'#fffcdd',21)
      rect(-41,-257,82,23,'#ffb53e',8)
      shape('#453650',-141,-153,-103,-219,103,-219,141,-153)
      shape('#74657c',-141,-153,-103,-219,34,-219,-70,-153)
      rect(-180,-77,360,12,'#f2a837')
      rect(-57,-96,114,38,'#483552',8);rect(-52,-92,104,31,gold,7)
      for(const x of [-175,92]){
        rect(x,-133,83,37,'#852746',13);rect(x+5,-127,73,14,'#ff6052',7)
      }
      rect(-159,-49,318,22,'#473143',10)
    })
    c.restore()
    for(let i=0;i<75;i++){
      const x=(random()*2100+s*37)%2100
      disc(x,random()*1070+16*sin(i+s),3,3,'#fff3bfa6')
    }
  }
  c.save()
  if(t>=155)campus(t-155)
  else train(t>=78?t-78:t)
  rect(0,867,1920,213,fade(867,1080,'#14163000','#14163099'))
  c.restore()
}
module.exports={draw}
