import {Breath} from './meadow-sound';
import {type Ink,type Field,clamp} from './meadow-grass';
import {dot,glow} from './meadow-light';
import {Openings} from './meadow-mist';

export type Voice={sound:'hum'|'whistle'|'duck'|'reed';until?:string;summer?:number};
export type Calendar={from:number;through:number;voices:Voice[]};
export type Note=Voice['sound']|'wide'|'even'|'quick'|'stone'|'baby'|'reel'|'wood'|'own'|'wind';
type Event={note:Note;time:number;x:number;y:number;short:boolean;far:boolean};
export const lastYear=(v:Voice)=>v.until?Number(v.until.slice(0,4)):Infinity;
export const sounds=(v:Voice,year:number)=>year>=(v.summer??-Infinity)&&year<=lastYear(v);
const pace:Record<Note,number[]>={
 hum:[0,238,440,714],whistle:[0,238],duck:[0,155,350],reed:[0,358],
 wide:[0,390],even:[0],quick:[0],stone:[0,188],baby:[0,326],
 reel:[0,66,137,214,296,386],wood:[0],own:[0],wind:[0]
};

export class Chorus extends Breath{
 private notes:Event[]=[];
 private openings=new Openings();
 private lastChild=-Infinity;
 private catchUp=0;
 private childBeat=0;
 private next:number[]=[];
 private struck=0;
 clear(){this.notes=[];this.lastChild=-Infinity;this.catchUp=0;this.childBeat=0;this.next=[];this.struck=0}
 mark(note:Note,time:number,x:number,y:number,short=false,far=false){
  if(far)this.notes=this.notes.filter(e=>!e.far||e.note!==note);
  this.notes.push({note,time,x,y,short,far});
  const play=(f:number,end:number,vol:number,d:number,air=false,delay=0)=>{
   super.play(f,end,vol,d,air,Math.max(0,(time-performance.now())/1000)+delay,x*1.6-.8);
  };
  for(const [j,m] of pace[note].entries()){
   if(short&&j)break;
   const at=m/1000;
   switch(note){
    case 'hum':{
     const hz=[196,220,165,147][j];
     play(hz,hz*.982,short?.046:.083,short?.24:.74,false,at);break;
    }
    case 'whistle':play(j?1720:1180,j?1490:1710,.039,short?.19:.375,false,at);break;
    case 'duck':play(j===1?408:334,129,.16,.122,false,at);play(4160,750,.29,.098,true,at);break;
    case 'reed':play(1310,447,j?.34:.24,.63,true,at);play(j?392:293,290,.086,.74,false,at);break;
    case 'quick':play(3380,717,.16,.48,true);break;
    case 'wide':play(j?555:1480,310,j?.22:.32,j?.67:1.04,true,at);break;
    case 'even':play(2290,802,.23,.79,true);break;
    case 'stone':play(j?1890:1640,1560,.062,.64,false,at);break;
    case 'reel':play(j%2?175:132,72,.084,.144,false,at);play(2120,733,.144,.139,true,at);break;
    case 'baby':{
     for(let k=1;k<=4;k++)play(k*(j?550:386),k*(j?395:623),.097/k,.83,false,at);
     play(1420,860,.14,.53,true,at);break;
    }
    case 'wood':play(256,71,.2,.17);play(1820,220,.41,.245,true);break;
    case 'own':play(220,219,.098,.91);break;
    case 'wind':play(920,276,.38,1.53,true);break;
   }
  }
 }
 brothers(now:number){
  for(const [i,n] of (['wide','even','quick'] as const).entries()){
   const t=now+[150,424,695][i];
   if(t<(this.next[i]||0))continue;
   this.next[i]=t+[2300,2000,1700][i]*.81;
   this.mark(n,t,[.21,.77,.91][i],[.54,.59,.65][i]);
   if(i===2&&++this.struck%7===0)this.mark('stone',t+420,.87,.61);
  }
 }
 together(calendar:Calendar,year:number,now:number){
  const step=year-calendar.from+1;
  if(step===2){
   for(let j=0;j<7;j++)this.play(3400-j*196,1210,.09,1.05,true,j*.213,Math.sin(j)*.52);
  }
  // Two dry rasps, and a long interval before the next bird replies.
  if(step===5||step===16||step===27){
   const side=step===16?.71:-.64;
   for(const at of [.4,.72,1.38,1.7])for(let i=0;i<8;i++)
    this.play(1920-i*51,3050,.114,.046,true,at+i*.019,side);
  }
  for(const [i,v] of calendar.voices.entries()){
   if(!sounds(v,year))continue;
   const isChild=!!v.summer;
   if(isChild){
    // Let the last echo die out. A hurried hand outruns the new voice.
    // Its last, late reply still lands when the player stops.
    const lag=now-this.lastChild;
    this.lastChild=now;
    if(lag<2390){
     this.catchUp=now+1430;
     continue;
    }
    this.catchUp=0;
    this.childBeat=now+(v.summer===year?978:777+Math.sin(year)*169);
    this.mark('reed',this.childBeat,.84,.563);
   }else{
    const echo=year===lastYear(v);
    this.mark(v.sound,now+(echo?0:152+i*210),.145+i*.237,.417,echo,true);
   }
  }
 }
 sunrise(t:number){
  for(const [i,hz] of [147,220,294,370,440,587].entries()){
   this.play(hz,hz*.995,.064,3,false,i*.29);
   this.mark('wind',t+290*i,.17+i*.14,.55);
  }
 }
 draw(c:Ink,f:Field,now:number,looking=false){
  const {w,h,still}=f;
  if(this.catchUp&&now>=this.catchUp){
   this.catchUp=0;this.childBeat=now;
   this.mark('reed',now,.84,.563);
  }
  if(this.childBeat&&now>this.childBeat&&now-this.childBeat<1210){
   const t=(now-this.childBeat)/1210;
   const a=w*(.94-(still?.086:.171*t)),b=h*(.563-.032*Math.sin(t*3.14));
   c.save();c.globalAlpha=Math.min(1,Math.sin(t*3.14)*2);
   c.translate(a,b);c.rotate(.06-.24*t);const k=Math.min(w,h)*.00158;c.scale(k,k);
   c.strokeStyle='#ffce7e';c.lineWidth=3.5;
   c.beginPath();c.moveTo(23,83);c.lineTo(0,0);c.quadraticCurveTo(-42,-4,-83,23);c.stroke();
   c.restore();
  }
  this.notes=this.notes.filter(e=>now-e.time<1750);
  for(const {note,time,x,y,short,far} of this.notes){
   const duck=note==='duck',tiny=note==='reed';
   if(far){
    if(looking)continue;
    if(!short)this.openings.draw(c,f,x,now-time);
    if(!duck)continue;
   }
   for(const [i,b] of pace[note].entries()){
    if(short&&i)break;
    const t=(now-time-b)/(short?338:tiny?906:703);
    if(t<0||t>=1)continue;
    const r=Math.min(w,h*.86)*(far?.57:1),col=tiny?'#ffd282':duck?'#ffab40':'#fffad1';
    const a=x*w+(duck||tiny?(i-1)*r*.055:i*4);
    const v=y*h+i*(duck?-2:6);
    c.save();c.globalAlpha=clamp(1.38-t*1.38);
    if(duck||tiny||note==='stone'){
     if(f.quality<3||tiny)glow(c,a,v,r*.036,col+'ae');
     dot(c,a,v,r*.013,col,r*.006);
     if(duck)dot(c,a-3,v-6,r*.0045,'#fff2c3');
    }
    const size=note==='wide'?.22:note==='even'?.16:tiny||duck?.068:.12;
    c.lineWidth=r*.0032;c.strokeStyle=col;
    c.beginPath();c.ellipse(a,v,(.11+(still?.6:t))*r*size,(.09+(still?.5:t))*r*.017,-.09,.24,2.95);c.stroke();
    c.restore();
   }
  }
  return !!this.notes.length||!!this.catchUp;
 }
}
