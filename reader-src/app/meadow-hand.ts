import {clamp,random,type Field,type Ink} from './meadow-grass';
import {wash,line,dot,shape,glow} from './meadow-light';

const rand=random(92);
const spray=Array.from({length:172},()=>[rand(),rand(),rand(),rand()]);
// Droplets detach where the edge crossed, then finish their own flight,
// even when the hand pauses midway through a stroke.
export class Dew {
 private last=0;
 private born=new Float64Array(spray.length).fill(-10);
 draw(c:Ink,f:Field,p:number){
  const {w,h,time,quality}=f;
  if(f.still)return;
  const m=Math.min(w*1.35,h),s=Math.min(w/395,h/633);
  c.save();c.globalCompositeOperation='lighter';
  for(let i=0;i<spray.length*f.dew*[1,1,.65,.25,.16][quality];i++){
   const [start,a,b,k]=spray[i];
   if(this.last<start&&start<=p)this.born[i]=time;
   const t=(time-this.born[i]+.022*k)/(.4+a*.47);
   if(t<0||t>1)continue;
   const x=w*(.88-.772*start)-m*t*(.03+(b-.26)*.46)-s*32;
   const y=h*(.707-.109*Math.sin(Math.PI*start))+m*t*(.7*t-.24-.49*a);
   c.globalAlpha=(1-t)*(.53+.45*k);
   if(i%6===0)line(c,x,y,x-12*s,y+(1.4*t-a*.49-.24)*18*s,1.9*s,'#99923e');
   else dot(c,x,y,s*(.55+1.67*k),'#ffdf95');
  }
  this.last=p;c.restore();
 }
}

// A few stems close enough to break up the two edges of the swath.
const ears=new Path2D('M0 5 Q-7 -10 -2 -40 Q6 -13 0 5');
const strands=new Path2D('M0 2L-2 -47 M0 0L-6 -18 M0 -6L4 -24 M0 -12L-6 -30 M0 -18L4 -36 M0 -24L-6 -42');
const flowers=Array.from({length:28},()=>[rand(),rand(),rand()]);
export function verge(c:Ink,f:Field){
 const {w,h,time,still,walk,light}=f,m=Math.min(w*1.48,h);
 if(light==='yard'||f.quality===4)return;
 c.save();
 for(let i=0;i<flowers.length*[1,1,.7,.5][f.quality];i++){
  const [a,b,k]=flowers[i],d=(a+walk*.146)%1,side=i%2?1:-1;
  const x=w*(.5+side*(.29+.22*d+.22*b)),y=h*(.607+.63*d);
  const height=(.09+.21*d)*m*(.4+k);
  const lean=(still?0:.07*Math.sin(time*1.8+a*17))-.29*side;
  const top=x+height*lean,tip=y-height;
  if(tip-56>h||Math.max(top,x)<-15||Math.min(top,x)>w+15)continue;
  c.globalAlpha=clamp(d*6)*clamp((1-d)*11);
  const stalk=light==='fog'?'#415950':'#575931';
  c.strokeStyle=stalk;c.lineWidth=.8+d*1.9;c.beginPath();c.moveTo(x,y);
  c.quadraticCurveTo(x,y-height*.8,top,tip);c.stroke();
  c.save();c.translate(top,tip);c.rotate(lean*1.7);
  const s=(.37+d)*m/770;
  c.scale(s,s);
  if(i%7===1&&light==='rose'){
   shape(c,'M-3 3 Q-17 -5 -12 -13 Q-7 -16 -4 -9 Q7 -18 13 -11 Q9 1 1 4Z','#d4522b');
   shape(c,'M-8 -9 Q3 -12 7 -5 L1 4 Q-4 4 -8 -9','#942e26');
  }else{
   c.fillStyle='#c1a669';c.fill(ears);
   c.strokeStyle='#ffec9d';c.lineWidth=1;c.stroke(strands);
  }
  c.restore();
 }
 c.restore();
}
// Keep the grain, bindings and bevel as three small paintings. They
// move rigidly with the hand. Only the length in projection varies.
function piece(x:number,y:number,w:number,h:number,paint:(c:Ink)=>void){
 const el=document.createElement('canvas');
 el.width=2*w;el.height=2*h;
 const g=el.getContext('2d',{willReadFrequently:true})!;
 g.setTransform(2,0,0,2,-2*x,-2*y);paint(g);
 return (c:Ink,height=h)=>c.drawImage(el,x,y,w,height);
}
export function scythe(){
 const shaft=piece(-13,0,26,480,c=>{
  const len=480;
  const wood=c.createLinearGradient(-7,0,9,0);
  ['#482933','#f5b569','#ac6937','#653731','#261b26'].forEach((a,i)=>wood.addColorStop(i/4,a));
  shape(c,'M-5 0L-12 '+len+'H12L5 0Z',wood);
  for(let i=0;i<4;i++)line(c,-5+i*2,30,-11+i*5,len,.8,'#482b2564');
 });
 const grip=piece(-12,-25,84,50,c=>{
  shape(c,'M5 -17Q24 -22 45 -15C73 -7 67 22 43 21L5 14V6L42 11C56 13 56 -2 43 -5Q26 -10 5 -8Z',
   wash(c,-19,20,'#ffe095','#995330','#4d2922','#d18245','#5d3026'),'#462222',1.8);
  for(let j=-1;j<2;j++)for(let k=0;k<2;k++)line(c,-10,k*23+j*4-12,11,k*23+j*4-14,3,j?'#3b2425':'#c68957');
 });
 const steel=piece(-169,-14,178,65,c=>{
  // Dark convex rib out over the field, bright hollow edge on our side.
  shape(c,'M6 9L-8 9Q-82 10 -164 47Q-112 -10 -10 -11L6 -7Z',
   wash(c,-12,32,'#252537','#686476','#edc692','#978581','#4b4754'),'#302431',1.6);
  shape(c,'M-164 47Q-112 -10 -10 -11L-3 -8Q-103 -4 -164 47','#333343');
  shape(c,'M-164 47Q-76 4 -7 4L-1 9Q-82 10 -164 47','#fff7cc');
  line(c,-7,-9,-2,-1,3,'#55433d');dot(c,1,1,2.1,'#e1b06b');
 });

 // Project the circular path onto the ground. Measure the pass along the
 // blade, so the point stays ahead of the heel even on a narrow screen.
 return function blade(c:Ink,f:Field,p:number,home:number){
  const {w,h}=f,s=Math.min(w/395,h/633),length=164*s;
  const radius=.418*w-.36*length,angle=.91*(1-2*p);
  const x=w*.5+length*.43+radius*Math.sin(angle)/.79;
  const y=h*(.68+.216*(1-Math.cos(angle))+.134*home);
  if(p>.01&&home<.85){
   c.save();c.globalAlpha=(1-home)*.84;c.lineCap='round';
   for(let n=0;n<(f.quality>=3?1:3);n++){
    c.beginPath();
    for(let j=0;j<=30;j+=3){
     const a=angle+1.82*Math.min(p,j*(.006+n*.003));
     c.lineTo(w*.5+length*.43+radius*Math.sin(a)/.79,h*(.68+.216*(1-Math.cos(a))+.134*home)+n*5);
    }
    c.strokeStyle=['#fffac9','#fed58c86','#ffefb44b'][n];c.lineWidth=(n+1)*1.5*s;c.stroke();
   }
   c.restore();
  }
  c.save();c.translate(x,y);c.scale(s,s);
  // A straight snath runs back to the mower's hip. A bent sapling loop
  // projects to the right of it, with both ends bound to the shaft.
  c.save();c.rotate(Math.atan2(x-.49*w,h*1.17-y));
  const len=Math.hypot(x-.49*w,h*1.17-y)/s;
  shaft(c,len);
  for(let i=0;i<4;i++)line(c,-7,8+i*4,7,9+i*4,3,i===0?'#e19445':'#39262c');
  c.translate(0,len*.38);
  grip(c);
  c.restore();
  c.rotate(.17*angle-.1*home);
  steel(c);
  if(p>0&&home<1&&f.quality<4){
   c.globalCompositeOperation='lighter';
   glow(c,-26-98*p,7+21*p,42,'#ffb04472');
  }
  c.restore();
 }
}
