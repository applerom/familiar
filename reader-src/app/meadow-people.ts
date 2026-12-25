import {type Ink,type Field,random,clamp} from './meadow-grass';
import {wash,line,dot,shape,glow} from './meadow-light';

// The light picks out shoulders before faces. Work in hundredths of
// each figure's height, with the ground at zero and the pivot at the hip.
const skin='#b0704f',shade='#4d2e2c',fair='#e3aa85',hair='#6a4229',rim='#ffe7a2';
function haymaker(c:Ink,x:number,y:number,height:number,kind:number,sway:number){
 const rake=kind===0,broad=kind===1,young=kind===3;
 c.save();c.translate(x,y);
 c.scale(height*.01*(broad?1.09:young?.9:1),height*.01);
 c.lineCap='round';
 const cloth=wash(c,-85,-39,'#fff0c1','#e4c39f','#ac8580','#e4c69d','#907079');
 const fold='#6b46505e',wood='#633721';
 // Free foot set forward, both knees just under the shirt.
 for(const side of [-1,1]){
  c.save();c.translate(side*5,-43);c.rotate(-side*(broad?.205:young?.075:.112)+(young?.097:0));
  shape(c,'M-3 31L3 30L3 39L6 41Q6 43 -5 43L-7 41L-3 39Z',skin);
  if(!rake){
   shape(c,'M-7 0H7L6 15L7 18L5 20L6 23L4 33L-4 34L-6 32L-5 25L-7 22L-6 18Z',
    wash(c,0,34,'#4e3943','#91716a','#ac896e','#765957'));
   shape(c,'M-6 1L0 12L4 16L-2 14L5 20L-3 18L0 28L-4 33L-6 24Z',fold);
   line(c,5,21,4,31,.85,'#dfa86a');
  }
  c.restore();
 }
 if(rake){
  shape(c,'M-11 -56Q-14 -36 -21 -9Q-14 -6 -11 -8Q-4 -5 3 -8Q11 -6 18 -9L10 -53Z',
   wash(c,-55,-6,'#543748','#933f35','#5b3041','#3d2939'));
  shape(c,'M-7 -50L-15 -13L-10 -10L-6 -41L-6 -10L0 -12L-3 -44L6 -11L11 -11L2 -49Z','#c768405b');
  shape(c,'M-7 -54L11 -54Q16 -37 18 -15Q4 -12 -6 -15L-3 -33Z',wash(c,-47,-13,'#785052','#dcac82','#b18a78'));
  line(c,-5,-18,16,-19,1.3,'#903c34');
 }
 const lean=[.083,-.078,.017,.155][kind]+sway*.022;
 c.translate(0,-48);c.rotate(lean);c.translate(0,48);
 shape(c,'M-4 -90L4 -90L5 -81H-5Z',skin);
 shape(c,'M-5 -83L-4 -86L4 -85L5 -83Q14 -81 14 -77L11 -68L12 -63L10 -57L13 -54L11 -52L14 -40Q0 -37 -14 -41L-11 -53L-13 -57L-11 -60L-14 -76Q-14 -81 -5 -83Z',cloth);
 shape(c,'M-13 -77L-8 -71L-8 -75L-2 -59L-9 -65L-6 -59L4 -56L12 -60L10 -51L-10 -53L-12 -65ZM10 -77L6 -62L5 -72L3 -76Z',fold);
 shape(c,'M-7 -83L-2 -82L5 -84L11 -81L6 -80L8 -78L-8 -79L-12 -77L-10 -81Z','#ffebbb');
 if(!rake)shape(c,'M-9 -54L-4 -53L-8 -42L-3 -47L-5 -39L-14 -41ZM6 -53L12 -52L14 -40L10 -41Z',fold);
 else{
  shape(c,'M-12 -54H12L14 -36L-14 -37Z','#713743');
  shape(c,'M-6 -54L11 -54L15 -36L-5 -35Z',wash(c,-56,-35,'#825455','#c19577','#c5997e'));
  shape(c,'M-3 -53L-2 -37L4 -48L11 -35L6 -54Z','#75434b4a');
 }
 shape(c,'M-12 -56Q-2 -54 12 -56L12 -53Q0 -51 -12 -54Z','#92372a');
 line(c,-9,-55,9,-54.7,.64,'#eca85e');
 shape(c,'M-9 -55L-11 -51L-9 -43L-6 -45L-8 -51L-4 -47L-4 -51Z','#8a3627');
 // Nape and cheek turned towards the river.
 c.save();c.translate(0,-91);c.rotate([.15,-.14,.08,.23][kind]);
 shape(c,'M-6 2Q-8 -7 -1 -8Q6 -8 6 -2L8 1L6 2L5 6L1 6L-4 5Z',skin);
 if(rake){
  shape(c,'M-7 1Q-9 -9 -1 -10Q5 -10 7 -5L4 -6L5 4L-1 8L-5 8L-11 13L-10 8L-15 9L-8 5Z',
   wash(c,-10,11,'#fffada','#fff3c8','#c49888','#fff1c1'));
  shape(c,'M-7 -4L-1 6L4 3L-2 8L-7 5L-9 4Z','#997477');
 }else{
  shape(c,'M-6 4Q-10 -8 -2 -9Q6 -10 7 -5L6 -3L5 -4L4 1L2 0L1 5L-4 6Z',young?'#6a3929':shade);
  if(broad){
   shape(c,'M-14 -1Q-15 -3 -8 -4Q-7 -10 -3 -9L4 -9Q7 -9 8 -5Q15 -5 14 -3Q2 1 -14 -1Z',
    wash(c,-11,0,'#fff5b0','#d99c44','#985027','#edb459'),'#945127',.65);
   line(c,-7,-4,7,-5,1.3,'#894127');line(c,-2,-10,5,-10,.9,rim);
  }else if(!young){
   shape(c,'M-7 0Q-11 -7 -5 -9Q0 -11 8 -7L7 -5L13 -3L7 -2L4 -3L-5 0Z','#363041');
   line(c,-5,-9,4,-8,.9,'#b08562');line(c,-6,-3,6,-5,1.4,'#615052');
  }else shape(c,'M-7 -4L-9 -6L-5 -7L-6 -9L-2 -8Q3 -12 7 -7L3 -8L1 -6L-2 -7Z','#bf7440');
 }
 c.restore();

 // The weight of the tool rests on the ground, the fingers wrap the pole.
 const hand=[20,22,18,19][kind],grip=[-52,-56,-49,-59][kind];
 c.save();c.translate(hand,grip);
 const foot=[-1,7,-4,-1][kind],ground=-grip-2-(hand+foot)*Math.sin(lean);
 const pole=(y:number)=>y*foot/ground,top=rake?-58:-39;
 line(c,pole(top),top,foot,ground,2.1,wood);line(c,pole(top)+.55,top,foot+.55,ground,.66,'#efbb72');
 if(!rake)shape(c,'M0 -3C11 -6 11 5 0 3L0 1C8 3 8 -3 0 -1Z',wood);
 c.translate(foot,ground);
 if(rake){
  for(let i=-13;i<=13;i+=3.2)line(c,i,-2,i-1,4,1.42,wood);
  line(c,-15,-2,15,-2,2.6,wood);line(c,-15,-3,14,-3,.65,'#efb85f');
 }else{
  shape(c,'M0 -2Q-19 -5 -37 3Q-23 -1 0 1Z','#3c3338');
  shape(c,'M0 1Q-17 -1 -37 3Q-23 -2 0 0Z',rim);
 }
 c.restore();
 const left=young?-26:broad?-13:-16,elbow=young?-22:broad?-21:-16;
 const palm=young?-51:broad?-53:-48;
 line(c,-16,-62,elbow,-55,4.2,skin);line(c,elbow,-55,left,palm,4,skin);
 if(young){
  shape(c,'M-28 -57L-24 -57L-26 -45L-30 -45Z','#472421');
  line(c,-25,-65,-27,-54,4.1,'#76818a');line(c,-24,-65,-26,-55,1.3,'#fff6ca');
 }
 dot(c,left,palm,2.6,skin,3.2);
 line(c,left-1,palm+1,left+1,palm+2,.85,'#d08151');
 line(c,16,-63,hand,grip,4.4,skin);dot(c,hand,grip,2.9,skin,3.1);
 line(c,hand-1,grip-2,hand+1,grip-1,1,'#e6965c');
 for(const side of [-1,1]){
  c.save();c.scale(side,1);
  shape(c,'M10 -81Q17 -80 17 -71L20 -64L19 -61L20 -59L14 -57L13 -59L11 -62L12 -65L10 -69L9 -77Z',cloth);
  shape(c,'M11 -75L15 -65L18 -64L14 -63L19 -60L13 -60L10 -65Z',fold);
  line(c,11,-81,15,-78,1.1,rim);line(c,14,-58,19,-60,1.6,'#ffe4ac');
  c.restore();
 }
 c.restore();
 tuft(c,x,y,height*.54,false);
}
function tuft(c:Ink,x:number,y:number,height:number,child:boolean){
 const r=random(317),opacity=c.globalAlpha;
 c.save();c.translate(x,y);c.scale(height*.01,height*.01);
 for(const [j,color] of (child?['#23352a','#596130','#ac9e4c']:['#2b322d','#544e30','#b8994b']).entries()){
  c.fillStyle=color;c.beginPath();c.globalAlpha=.78*opacity;
  for(let i=0;i<34;i++){
   const a=r()*53-26,b=r()*6-4,d=(child?10:17)*r()*(1.6-.41*j);
   c.moveTo(a,b);c.lineTo(a+3-d*.09,b-d);c.lineTo(a+1.3,b);
  }
  c.fill();
 }
 c.restore();
}
export function behind(c:Ink,f:Field,all:boolean){
 const {w,h,time,still}=f,r=Math.min(w*1.14,h*.813);
 const sway=still?0:Math.sin(time*1.7);
 c.fillStyle=wash(c,h*.24,h*.7,'#ffc77900','#ffb4697a','#191c2700');c.fillRect(0,h*.24,w,h*.48);
 for(let i=0;i<4;i++){
  if(!all&&i!==1)continue;
  const x=w*.5+(i-1.5)*r*.195,y=h*.53+Math.sin(i*4)*r*.026;
  const height=r*[.272,.314,.273,.252][i];
  c.save();
  c.globalAlpha=all?1:.95;
  c.fillStyle='#19253275';c.beginPath();c.moveTo(x-13,y);c.lineTo(x+13,y);
  c.lineTo(x+(x-w*.65)*.63+23,y+r*.25);c.lineTo(x+(x-w*.65)*.63-23,y+r*.25);c.fill();
  haymaker(c,x,y,height,i,sway*Math.cos(i));
  c.restore();
 }
}

// The notch is a wedge of bare wood, with one lip dark and the other lit.
export function handle(c:Ink,f:Field,n:number,flash:number,final=false,nick=0){
 const {w,h}=f,y=h*(final?.69:.696),r=Math.min(w,720),size=r/400;
 c.save();c.translate(w/2,y);c.rotate(-.083);c.scale(size,size);
 const wood=wash(c,-26,29,'#442329','#ffce83','#cd8544','#97532a','#633323','#2d1f24','#151921');
 c.shadowColor='#080c11a6';c.shadowBlur=18;c.shadowOffsetY=11;
 c.fillStyle=wood;c.fillRect(-w/size,-24,2*w/size,52);
 c.shadowColor='transparent';
 const rnd=random(91);
 for(let i=0;i<53;i++){
  const x=rnd()*w/size-w/size*.63,y=rnd()*50-23;
  c.beginPath();c.moveTo(x-120,y);c.bezierCurveTo(x,y+3,x+23,y-5,x+203,y);
  c.strokeStyle=i%3?'#321c2063':'#ffdb8d50';c.lineWidth=.2+rnd();c.stroke();
 }
 for(const s of [-1,1]){
  for(let i=0;i<5;i++){
   const x=s*(157+i*6);
   line(c,x,-24,x+4,27,6.6,'#33252a');
   line(c,x+1,-22,x+5,18,3.8,'#895438');
   line(c,x+1,-21,x+1,-14,3.5,'#c68b55');
  }
 }
 const count=Math.max(n,final?9:6),gap=Math.min(36,265/count);
 for(let i=0;i<n;i++){
  c.save();c.translate((i-(count-1)*.5)*gap,0);c.scale(Math.min(gap/22,1),1);
  shape(c,'M-7 -24L6 -24L-1 14Z','#331d23');
  shape(c,'M-6 -24L-2 -24L-1 14Z','#fbd079');
  line(c,-7,-23,6,-23,2.6,'#2e2022');
  if(i===n-1&&flash>0){c.globalAlpha=flash;glow(c,0,-8,47,'#ffe899be')}
  c.restore();
 }
 if(!final||n===0||nick){
  const at=(n-(count-1)*.5)*gap;
  c.save();c.translate(at,0);
  glow(c,0,-11,32,'#fff8bc75');
  if(nick){
   const depth=nick*39-24;
   shape(c,'M-7 -24L6 -24L-1 '+depth+'Z','#321719');
   line(c,-7,-24,-1,depth,2,'#ffc177');
   glow(c,0,depth,32,'#fff0c8e8');
  }else shape(c,'M-8 -15 L0 -9 L8 -15 L0 -4Z M-8 -4 L0 2 L8 -4 L0 7Z','#fff2c2');
  c.restore();
 }
 c.restore();
}

export function town(c:Ink,w:number,h:number){
 const r=random(71),s=Math.min(w/440,h/620);
 c.save();c.translate(w*.26,h*.412);c.scale(s,s);
 for(let i=0;i<3;i++){
  const x=i*31,y=-92-i*15;
  c.fillStyle='#934831';c.fillRect(x,y,10,-y);
  c.fillStyle='#6b3b34';c.fillRect(x-2,y,14,4);
  for(let j=0;j<68;j++)dot(c,x+4-j*1.97+r()*9,y-7-j*.99+r()*14,5+j*r()*.45,'#9b49292e');
 }
 for(let i=0;i<7;i++){
  c.fillStyle='#773f31';c.fillRect(23*i-83,-39,28,40);
  c.save();c.translate(23*i-83,-39);shape(c,'M0 0L23 -14V0Z','#844332');c.restore();
 }
 c.restore();
 c.save();c.translate(w*.74,h*.417);c.scale(s,s);
 c.fillStyle='#9f4e32';c.fillRect(-64,-115,167,122);
 for(let i=0;i<23;i++)line(c,-64,-110+i*5,103,-110+i*5,1.2,'#763b30');
 shape(c,'M-64 -2V-122L-8 -171L50 -120V-2Z','#efb970');
 for(let i=0;i<24;i++)line(c,-64,-116+i*5,49,-116+i*5,1,'#da8e51');
 shape(c,'M-80 -115L-9 -182H61L114 -112L51 -111L-9 -166Z','#443a3b');
 line(c,-77,-114,-8,-175,5,'#faf3ba');line(c,-8,-175,54,-113,5,'#ffedb9');
 c.fillStyle='#824435';c.fillRect(52,-181,14,35);
 for(const [x,y] of [[-19,-135],[-50,-91],[8,-91],[-49,-46],[9,-46],[66,-91],[66,-46]]){
  c.fillStyle='#fff5ba';c.fillRect(x,y,24,30);
  c.fillStyle=x===8?'#fbda77':'#343847';c.fillRect(x+3,y+3,18,24);
  line(c,x+12,y,x+12,y+30,2,'#ffe6b4');line(c,x,y+14,x+23,y+14,2,'#ffe6b4');
 }
 c.fillStyle='#3f3437';c.fillRect(-21,-47,24,48);
 // Eaves, porch, and small panes in the shadow of the gable.
 shape(c,'M-64 -115L-9 -166L51 -117L50 -105L-11 -157L-64 -106Z','#87371c60');
 shape(c,'M-78 -48L-63 -64H48L63 -48Z','#56363a');
 shape(c,'M-65 -47H50V-37H-65Z','#4a232c83');
 line(c,-77,-48,62,-48,4,'#ffe7a4');
 for(const a of [-69,-30,10,53]){
  line(c,a,-47,a,0,3.8,'#ffecbb');line(c,a+2,-45,a+2,0,1.9,'#92543a');
 }
 for(let i=0;i<31;i++)line(c,-63+i*3,-19,-63+i*3,0,1.4,'#e4be85');
 line(c,-65,-19,47,-19,3,'#ffdf9a');
 c.restore();
 for(let i=0;i<250;i++){
  const x=r()*w,y=h*.38+12*s*r();
  dot(c,x,y,(.4+r())*s*15,'#434d3282');
 }
 for(let i=0;i<w;i+=14*s){
  c.fillStyle='#f9dd98';c.fillRect(i,h*.378,10*s,h*.046);
  line(c,i,h*.378,i,h*.423,2.4*s,'#925339');
  line(c,i,h*.378,i+8*s,h*.378,2,'#fffacc');
 }
 line(c,0,h*.396,w,h*.396,5*s,'#edc586');
}
export function stake(c:Ink,f:Field,name:string,progress:number,at=.12,bank=.52+progress*.16,scale=1){
 const {w,h}=f,size=Math.min(w/420,h/670)*(.67+.47*progress)*scale;
 c.save();c.translate(w*at,h*bank);c.rotate(-.045);c.scale(size,size);
 shape(c,'M-10 5V-117L-5 -126H10V5Z','#875333');
 line(c,-8,-122,-8,-1,3,'#f3bf70');
 if(name){
  c.fillStyle='#503128';c.fillRect(-40,-113,80,31);
  c.fillStyle='#f9da9b';c.font='bold 17px Georgia';c.textAlign='center';c.fillText(name,0,-91);
 }else line(c,-11,-103,10,-97,5,'#b74929');
 c.restore();
 if(!name||f.light==='yard')tuft(c,w*at,h*bank,112*size,false);
}

// The little ones give chase in bursts. The stick and the child's hand
// share a point even when she wobbles, while the wheel stays on the lawn.
function toy(c:Ink,x:number,y:number,turn:number,beat:number){
 c.save();c.translate(x,y);
 line(c,-x,-y,0,-13,4,'#592d23');
 line(c,-x,-1-y,0,-14,1.3,'#ec9d45');
 dot(c,0,0,34,'#22283170',4);
 const wheel=turn+beat*1.1;
 for(const side of [-1,1]){
  const swing=side*Math.cos(wheel);
  c.save();c.translate(0,-10);c.rotate(side*.83+swing*.54);
  shape(c,'M-3 -1H2L4 11L0 13L-15 13L-12 9L-4 8Z',side<0?'#693320':'#e66c1a','#72351d',1.3);
  c.restore();
 }
 c.translate(0,-Math.abs(beat)*2);c.rotate(beat*.13);
 shape(c,'M-20 -17L-23 -30Q-25 -45 -13 -47Q-1 -48 1 -37L-2 -31Q8 -29 25 -37Q21 -12 -3 -12Z','#92411c');
 shape(c,'M-23 -18L-26 -34Q-26 -47 -17 -47Q-5 -48 -3 -38L-5 -29Q8 -28 22 -36Q19 -11 -3 -12Z',
  wash(c,-48,-12,'#ffe36b','#ffbe27','#e57315'),'#873c18',1.5);
 shape(c,'M-25 -39L-38 -35L-25 -32Z M-9 -24Q0 -30 15 -29Q6 -16 -9 -24Z','#cc4716');
 line(c,-7,-24,8,-27,1.5,'#ffb139');dot(c,-19,-40,2.1,'#341d21');
 c.restore();
 c.save();c.translate(x,y-10);c.rotate(wheel);
 dot(c,0,0,9,'#692822');dot(c,0,0,6.6,'#de4917');
 line(c,-5,0,5,0,1.6,'#ffbe48');dot(c,0,0,2.2,'#ffef9f');
 c.restore();
}
export function children(c:Ink,f:Field,walk:number,beat:number){
 const {w,h,still}=f,m=Math.min(w*1.04,h*.84);
 const x=w*.5+m*(.076-.16*clamp(walk/12)),y=h*.556;
 for(let i=0;i<3;i++){
  const little=i===2,cycle=walk*(little?4.6:5.7)+i*2.7;
  const stride=still?0:Math.sin(cycle),lift=still?0:Math.abs(stride);
  const a=x+m*([-.187,-.036,.102][i]+.011*stride),b=y+i*.018*m;
  const size=m*[.205,.184,.159][i];
  dot(c,a,b,.065*m,'#25272d73',.011*m);
  c.save();c.translate(a,b);c.scale(size/100,size/100);c.lineCap='round';
  const bounce=lift*(little?3:6),lean=little?.12*stride-.025:-.18-.05*stride;
  const shorts=i?'#854937':'#354056';
  c.translate(0,-bounce);
  for(const side of [-1,1]){
   c.save();c.translate(side*6,-37);c.rotate(-side*(.14+stride*(little?.33:.72)));
   line(c,0,0,0,16,9,fair);
   c.translate(0,16);c.rotate(-.27+side*stride*.24);
   line(c,0,-1,0,16,7.3,fair);
   if(little)line(c,0,6,0,17,8,'#fff2c7');
   shape(c,'M4 13L5 20Q1 23 -11 21L-10 17L-3 14Z',hair);
   if(!little)shape(c,'M-7 -26H7L6 -3L-6 -2Z',shorts);
   c.restore();
  }
  c.translate(0,-39);c.rotate(lean);
  const linen=wash(c,-40,12,little?'#fffbd1':i?'#b4d7ce':'#fff2c6',little?'#ffde91':i?'#648c98':'#d99d70',little?'#fff2c0':'#b48160');
  shape(c,'M-6 -45H6L6 -35H-6Z',fair);
  c.save();c.translate(-1,-50);c.rotate(little?.08*stride:-.13);
  shape(c,'M-11 -4Q-7 -15 4 -11Q16 -9 11 4L6 10L-8 11L-11 5L-14 3Z',fair);
  if(little){
   shape(c,'M-12 0Q-16 -12 -3 -15Q10 -17 13 -7Q13 7 17 10L11 9L12 12L-5 10L-7 -1Z',hair);
   shape(c,'M-9 -10L-14 -15L-7 -14L-2 -17L-2 -10L-7 -11L-11 -7Z','#e84b26');
  }else{
   shape(c,'M-12 -3L-13 -9L-8 -10L-9 -14L-3 -13Q8 -17 12 -9L13 -1L10 7L-1 9L-6 3L-6 -3Z',i?'#65312a':'#362633');
   if(!i)shape(c,'M-20 0L-13 -4Q-11 -16 7 -14Q16 -12 14 -5L-11 -1Z','#3c4254','#d5854e',1);
  }
  c.restore();
  if(little){
   shape(c,'M-6 -40Q-16 -37 -11 -21L-20 12Q0 21 24 11L11 -19Q15 -37 5 -40Z',linen);
   shape(c,'M-12 -19L11 -19L11 -15L4 -16L9 -10L2 -12L-3 -10L-2 -16L-13 -16Z','#d46439');
   shape(c,'M-5 -14L-3 10L-12 12ZM9 -10L18 10L10 12Z','#bd696243');
  }else{
   shape(c,'M-6 -39Q-18 -38 -14 -26L-11 -12L-14 -6Q0 -1 14 -7L12 -14L14 -29Q15 -37 5 -39Z',linen);
   shape(c,'M-13 -9Q0 -6 15 -10L15 1L-14 2Z',shorts);
   if(!i)for(const d of [-1,1])line(c,10*d,-36,8*d,-8,3.3,shorts);
  }
  for(const d of [-1,1]){
   c.save();c.translate(10*d,-32);
   c.rotate(little?-d*.99:d*.76*stride);
   line(c,0,5,1,16,6.3,fair);
   line(c,1,16,little?0:-9,little?25:21,5.5,fair);
   dot(c,little?0:-9,little?25:21,3.3,fair);
   shape(c,'M-6 -2Q-2 -10 5 -4L6 10L-5 11Z',linen);
   line(c,-5,10,6,9,3,'#fff2c6');
   c.restore();
  }
  if(little){
   c.translate(31,-19);
   c.rotate(-lean);
   // Keep the pivot of the axle ten units above the ground.
   const ground=39+bounce-31*Math.sin(lean)+19*Math.cos(lean);
   toy(c,55,ground,walk*3.7,still?0:beat);
  }
  c.restore();
  tuft(c,a,b,size*.49,true);
 }
}
export function mower(c:Ink,f:Field,p:number){
 const {w,h}=f,s=Math.min(w/420,h/690)*(1-.32*p);
 c.save();c.translate(w*.5,h*(.806-p*.162));c.scale(s,s);
 dot(c,0,32,118,'#182a2888',20);
 for(const k of [-1,1]){
  c.fillStyle='#24282a';c.fillRect(k*97-14,-33,28,73);
  for(let i=0;i<9;i++)line(c,k*97-13,-33+((i*8+p*80)%72),k*97+13,-33+((i*8+p*80)%72),2,'#5d5948');
 }
 c.fillStyle=wash(c,-21,25,'#4e3430','#ae502a','#3e2820');c.fillRect(-83,-21,166,45);
 c.save();c.beginPath();c.rect(-83,-21,166,45);c.clip();
 for(let i=-1;i<6;i++)line(c,i*42-90+(p*336)%42,-21,i*42-125+(p*336)%42,25,5,'#e39855');
 c.restore();
 for(const k of [-1,1]){
  line(c,k*87,-6,k*22,140,12,'#273133');
  line(c,k*85,-6,k*20,140,3,'#b7ac7a');
 }
 line(c,0,125,0,h/s,23,'#734930');line(c,-6,125,-6,h/s,5,'#d9974d');
 line(c,-26,134,26,134,13,'#392b28');
 c.restore();
}
