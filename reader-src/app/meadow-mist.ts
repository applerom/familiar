import {type Field,type Ink,random,clamp} from './meadow-grass';
import {wash,line,glow,dot,shape,willow} from './meadow-light';
import {stake} from './meadow-people';

const wave=(x:number)=>clamp(x)*clamp(2-x);
const ease=(x:number)=>clamp(x)**2*(3-2*clamp(x));
const r=random(87);
const seeds=Array.from({length:157},()=>[r(),r(),r()]);

// One small, irregular reach of the opposite bank per voice. The exposed
// stubble travels from right to left, then the fog closes over it again.
function bankFrame(c:Ink,t:number){
 c.save();c.scale(1,.54);
 glow(c,0,-12,69,'#ffecb196');c.restore();
 const bank=c.createLinearGradient(-68,0,68,0);
 ['#344f4900','#4c6356a9','#52604ad6','#415452a8','#344f4900'].forEach((col,i)=>bank.addColorStop(i/4,col));
 shape(c,'M-68 1V-6Q-33 -4 -18 -5Q0 -6 15 -4Q32 -5 68 -5V0Q23 1 2 1Q-22 -1 -68 1',bank);
 const edge=39-t*79;
 for(const [j,color] of ['#556347','#b8a45c','#ffdc86'].entries()){
  c.strokeStyle=color;c.lineWidth=j?.68:1.26;c.beginPath();
  for(let i=j;i<seeds.length;i+=3){
   const [u,v,b]=seeds[i],sx=u*83-42,sy=-3+2*b+sx*sx*.001;
   const fall=ease((sx-edge+6)*.115);
   const length=(6+14*v)*(1-.00051*sx*sx);
   c.moveTo(sx,sy);c.lineTo(sx+length*(.29-b*.27-fall*1.1),sy-length*(1-.89*fall));
   if(j===2){c.moveTo(sx,5+5*v);c.lineTo(sx+4*b,5+5*v)}
  }
  c.stroke();
 }
 if(t>0&&t<1)glow(c,edge,-5,12,'#ffec9be6');
}

// Reuse the same falling stems for every voice. Keep a small sheet only
// while this episode is mounted. No image request or full-frame readback.
export class Openings {
 private sheet?:HTMLCanvasElement;
 draw(c:Ink,f:Field,x:number,age:number){
  const a=age/1310;
  if(a<=0||a>=1)return;
  const cols=6,frames=30,width=280,height=128;
  if(!this.sheet){
   const el=this.sheet=document.createElement('canvas');
   el.width=cols*width;el.height=frames/cols*height;
   const g=el.getContext('2d',{willReadFrequently:true})!;
   for(let i=0;i<frames;i++){
    g.setTransform(2,0,0,2,(i%cols+.5)*width,(Math.floor(i/cols)+.625)*height);
    bankFrame(g,i/(frames-1));
   }
  }
  const span=Math.min(.243*f.w,.303*f.h),unit=Math.min(span/89,f.h/335);
  const i=Math.round((frames-1)*(f.still?.62:ease((a-.08)*1.58)));
  c.save();
  c.globalAlpha=ease(a*5)*ease((1-a)*3.2);
  c.drawImage(this.sheet,i%cols*width,Math.floor(i/cols)*height,width,height,
   x*f.w-span*.7,f.h*.389-unit*40,span*1.4,unit*64);
  c.restore();
 }
}

// One pass of rain, a moving bank, then the long pale stillness before
// sunrise. Weather follows the distance under the hand, not a timer.
export class Mist {
 private sky:HTMLElement;
 private trees:HTMLCanvasElement;
 private bank:HTMLCanvasElement;
 private night:HTMLCanvasElement;
 private dawn:HTMLElement;
 private rain:HTMLElement;
 private distance=-1;
 private looking=false;
 rainAt=-Infinity;
 constructor(stage:HTMLElement){
  this.sky=stage.querySelector('.mw-weather')!;
  [this.trees,this.night,this.bank]=this.sky.querySelectorAll('canvas');
  [this.dawn,this.rain]=this.sky.querySelectorAll('div');
 }
 // Rasterise the large washes once per change of size or light. Only
 // the compositor needs to move them when the mower takes a step.
 prepare(f:Field){
  this.distance=-1;
  const tree=this.trees,w=Math.min(f.w,950),h=Math.min(f.h,900);
  tree.width=416;tree.height=352;
  const g=tree.getContext('2d',{willReadFrequently:true})!,randomLeaf=random(728);
  willow(g,randomLeaf,116,323,236,'#374653','#526773a1');
  willow(g,randomLeaf,275,326,288,'#364c5a','#536878be');
  this.night.width=w;this.night.height=h;
  const sky=this.night.getContext('2d',{willReadFrequently:true})!;
  sky.fillStyle=wash(sky,0,h,'#101636e8','#132443a8','#10293877','#1e213827');
  sky.fillRect(0,0,w,h);
  for(let i=0;i<42;i++){
   const [a,b,k]=seeds[i];
   dot(sky,w*a,h*b*.28,.43+k*.63,'#f9f6dfa6');
  }
  this.bank.width=w;this.bank.height=Math.ceil(h*.3);
  const c=this.bank.getContext('2d',{willReadFrequently:true})!;
  c.translate(0,-.28*h);
  c.fillStyle=wash(c,h*.29,h*.57,'#c8d8dd00','#d3e2e7ca','#809fa900');
  c.fillRect(0,.29*h,w,.28*h);
  c.save();c.scale(w,h);
  shape(c,'M0 .395Q.32 .38 .71 .397Q.9 .404 1 .39V.435Q.75 .407 .45 .441Q.22 .43 0 .45Z',
   wash(c,.39,.45,'#607e877a','#fcf5e797','#89a6b344'));
  c.restore();
  c.fillStyle=wash(c,h*.37,h*.412,'#51676d00','#48615d87','#afc6c400');
  c.beginPath();c.moveTo(0,h*.406);
  for(let i=0;i<=156;i++)c.lineTo(w*i/156,h*(.382+.003*Math.cos(i*.21)+seeds[i][0]*.005));
  c.lineTo(w,h*.405);c.fill();
  c.fillStyle='#fffbda8a';
  for(let i=0;i<62;i++){
   const [a,b,k]=seeds[i];
   c.fillRect(w*a,h*(.397+.03*b),w*.034*k,.4+k*.67);
  }
  c.scale(1,.17);
  for(let i=0;i<4;i++)glow(c,(.09+i*.28)*w,h*(2.18+i*.19),w*.43,'#e7edf188');
 }
 draw(c:Ink,f:Field,now:number,post:string,looking:boolean){
  const {w,h,still,walk:d,quality}=f;
  const time=still?0:f.time,night=1-ease(d/27),u=(d-4)/13;
  const rain=wave((now-this.rainAt)/1080);
  if(d!==this.distance||looking!==this.looking){
   this.distance=d;this.looking=looking;
   this.night.style.opacity=String(night);
   this.dawn.style.opacity=String(ease((d-25)/17));
   this.bank.style.opacity=String(.72+.23*night);
   const trees=this.trees.style;
   trees.opacity=String(looking?0:ease(u*4)*ease(5-5*u)*.94);
   if(u>0&&u<1){
    const span=Math.min(w*.89,h*.69)*(.38+u*.88);
    trees.transform='translate('+ (w*(.39-.68*u)-span*.5)+'px,'+(.405*h-span*.927*352/416)+'px) scale('+span/416+')';
   }
  }
  if(rain||this.rain.style.opacity!=='0')this.rain.style.opacity=String(rain);
  c.save();
  if(!looking&&d>21&&d<32){
   const u=(d-21)/11,x=.75+u*.23;
   c.save();c.globalAlpha=.81*wave(u*2);
   c.beginPath();c.rect(0,0,w,h*.411);c.clip();
   stake(c,f,post,.4,x,.411+Math.min(w/420,h/670)*.55*49/h,.64);
   c.restore();line(c,x*w-w*.05,.412*h,x*w+w*.05,.412*h,1.3,'#ffeeab');
  }
  if(!looking&&d>11&&d<23){
   const u=(d-11)/12;
   c.globalAlpha=ease(u*5)*ease((1-u)*5);
   stake(c,f,'',u,.255-.245*u);
  }
  if(rain>0){
   c.globalAlpha=.85*rain;
   c.beginPath();
   for(let i=0;i<seeds.length;i+=quality>=3?3:1){
    const [a,b,k]=seeds[i],x=(a+time*.13)%1*w,y=(b+time*(.84+k*.7))%1*h;
    c.moveTo(x,y);c.lineTo(x+2+k*3,y+10+k*15);
   }
   c.lineWidth=1.2;c.strokeStyle='#ffedbe9c';c.stroke();
  }
  c.restore();
 }
}

// The grass catches the blade for one breath, then lies down on its
// own. The pocket that opens at the right is just big enough for a reply.
export function tussock(c:Ink,f:Field,remaining:number,answer:boolean,pressure:number){
 if(remaining<=0)return;
 const {w,h,still}=f;
 const extent=Math.min(w*.55,h*.48);
 const bend=1-ease(remaining/(answer?1200:610));
 c.save();c.translate(w*.805,h*.782);
 c.globalAlpha=ease(remaining/420);
 for(const [j,color] of ['#2b4947','#6c8870','#b8ba83','#fff0ad'].entries()){
  c.strokeStyle=wash(c,-extent*.54,extent*.07,color,color+'a0',color+'00');c.lineWidth=(j===0?2.45:1.55)*Math.min(w/395,1.42);c.beginPath();
  for(let i=j;i<seeds.length;i+=4){
   const [u,v,k]=seeds[i],x=(u-.5)*extent*.72,y=k*extent*.14;
   const tall=extent*(.29+v*.46)*(1-.31*Math.abs(2*u-1));
   const arc=answer?bend:0;
   const dx=(.62*(u-.5)+.19-pressure*.35+(still?0:.043*Math.sin(f.time*4+k*6))-arc*.91)*tall;
   c.moveTo(x,y);c.quadraticCurveTo(x,y-tall*.55*(1-arc),x+dx,y-tall*(1-arc*.91));
  }
  c.stroke();
 }
 c.restore();
}
