import {Mesh,sin,cos,hypot,PI,max,min,abs,clamp,tint,mix,rng,type Vec} from './valley-mesh';
import {sites,names,roads,type Site} from './valley-game';

const river=(z:number)=>5.27-1.09*sin(z*.56)+.4*sin(z*1.12);
const bank=(x:number,z:number)=>abs(x-river(z))-1.02-.21*cos(z*1.32);
const rise=(x:number,z:number)=>.63+.29*sin(.48*x+.4)*cos(z*.51)+.14*sin(z*.93-.35*x);
function height(x:number,z:number){
 const edge=clamp((max(abs(x)*.88,abs(z))-8.4)/6);
 return min(1,max(0,(bank(x,z)+.3)*.95))*(rise(x,z)+edge*(2.5+sin(x*1.4)+cos(.92*z)))-.15;
}
export function spot(i:Site):Vec{const [x,z]=sites[i];return [x,height(x,z),z]}
// A boat runs south with the river to a landing beyond the manor.
function landing(t:number):Vec{
 const z=-3.85+t*12.44;
 return [river(z),.12,z];
}
export function road(a:Site,b:Site,t:number):Vec{
 if(a==='raft'&&b==='house'){
  if(t<.69)return landing(t/.69);
  const [u,,v]=landing(1),k=clamp((t-.69)/.31);
  const x=u+(-7-u)*k,z=v+(6-v)*k+1.6*sin(k*PI);
  return [x,max(.12,height(x,z)),z];
 }
 const [x,z]=sites[a],[u,v]=sites[b],len=hypot(u-x,v-z);
 const k=(x<u?1:-1)*sin(2*PI*t)*.34/len;
 const X=x+(u-x)*t+k*(v-z),Z=z+(v-z)*t-k*(u-x);
 return [X,max(.065,height(X,Z)),Z];
}
const wood=0x5c3122,light=0xbf7540,stone=0xb6ac92,slate=0x394659;
function cottage(m:Mesh,x:number,z:number,a:number,s:number,roof:number,wall=0xdcae72){
 m.place(x,height(x,z),z,a,s);
 m.box(0,.01,0,1.58,.44,1.15,0x776451);
 m.box(0,.62,0,1.5,.87,1.06,wall);
 for(const side of [-1,1]){
  const p=(u:number,v:number)=>m.point(u,1.61-.62*v,.72*v*side);
  m.tri(p(-.86,0),p(-.86,1),p(.86,1),roof);m.tri(p(-.86,0),p(.86,0),p(.86,1),roof);
  m.tri(m.point(.75*side,.99,.54),m.point(.75*side,1.57,0),m.point(.75*side,.99,-.54),wall);
  for(let i=1;i<=6;i++){
   const k=i/6;
   m.rod([-.88,1.61-k*.62,.72*k*side],[.88,1.61-k*.62,.72*k*side],.025,.025,tint(roof,-.23),4);
  }
  for(const u of [-.72,.72])m.box(u,.62,.535*side,.07,.92,.07,wood);
  m.box(0,.93,.542*side,1.6,.076,.065,wood);
  m.box(-.25,.49,.539*side,.33,.64,.04,wood);
  m.box(.35,.62,.54*side,.34,.37,.09,wood);
  m.box(.35,.62,.59*side,.24,.25,.014,0xffb647,2);
  m.box(.35,.62,.61*side,.04,.3,.03,wood);
  m.box(.753*side,.62,0,.026,.32,.28,wood);
  m.box(.766*side,.62,0,.028,.23,.19,0xf5b247,2);
 }
 m.box(0,1.61,0,1.83,.07,.09,tint(roof,-.33));
 m.box(-.47,1.5,-.22,.19,.61,.21,stone);m.box(-.47,1.82,-.22,.24,.09,.26,wood);
}
function town(m:Mesh){
 const beam=(a:Vec,b:Vec,r=.042,c=wood)=>m.rod(a,b,r,r,c,5);
 cottage(m,-7.72,4.32,.36,1.28,0x974229);
 cottage(m,-9.6,5.75,1,1,0xc17a36);cottage(m,-6.57,3.54,-.84,.77,0x85482d);
 cottage(m,-8.7,7.42,2.4,.72,0xaa793d);
 cottage(m,-3.68,-.33,.24,.99,slate,0xffefd0);
 m.place(-3.68,height(-3.68,-.33),-.33,.24);
 m.box(-.72,1.14,0,.67,2.18,.72,0xffebba);
 m.box(-.72,1.93,.366,.25,.36,.025,wood);
 m.box(-.72,2.22,0,.8,.16,.87,slate);
 m.rod([-.72,2.25,0],[-.72,3.54,0],.57,.013,slate,8);
 m.oval(-.72,3.51,0,.079,.095,.079,0xfad472,5,2);
 beam([-.72,3.5,0],[-.72,3.92,0],.025);beam([-.86,3.76,0],[-.58,3.76,0],.025);
 cottage(m,-10,-3.88,-.3,.89,0x99512f);
 m.place(...mill,.3);
 m.rod([0,-.3,0],[0,2.16,0],.76,.46,0xf0cd91,12);
 for(let i=0;i<4;i++)m.rod([0,i*.53+.31,0],[0,i*.53+.39,0],.73-i*.073,.73-i*.073,wood,12);
 m.rod([0,2.11,0],[0,2.9,0],.76,.065,0x903229,10);
 m.box(0,.39,.69,.34,.75,.09,wood);beam([0,2,0],[0,2,.98],.11);
 // The yard is built around the colonnade.
 cottage(m,-.83,5.32,-.32,1.54,0x883137,0xffd69a);
 for(const i of [-1,1])cottage(m,-.83+1.6*i,5.47+i*.55,-.32,1.03,0x8c3333,0xffd69a);
 m.place(-.83,height(-.83,5.32),5.32,-.32);
 for(let i=0;i<4;i++)m.rod([i*.47-1,.12,1.11],[i*.47-1,1.49,1.11],.09,.075,0xffe6bd);
 m.box(-.31,1.5,.92,1.87,.15,.93,0xffe6bd);
 m.tri(m.point(-1.25,1.57,1.44),m.point(.63,1.57,1.44),m.point(-.31,2,1.44),0xeac690);
 for(let i=0;i<3;i++)m.box(-.31,.1+i*.11,1.43-i*.18,1.84,.14,.67,stone);
 // Crossing, mooring posts, ferry, fair stalls and striped awnings.
 cottage(m,2.35,-.06,-.21,.86,0x793d2b);
 const [fx,fz]=sites.ferry;
 for(const side of [-1,1]){
  const x=river(fz)+side*1.54;
  m.place(x,.16,fz);
  for(let i=-5;i<6;i++)m.box(i*.16,0,0,.15,.14,1.05,i%2?light:0x9a5c32);
  for(const i of [-.71,.71])for(const j of [-.5,.5])beam([i,-.41,j],[i,.32,j],.057);
 }
 m.place(river(fz),.058,fz);
 for(let i=0;i<6;i++)beam([i*.14-.35,0,-.7],[i*.14-.35,0,.7],.079,light);
 beam([-1.1,.4,-.54],[1.1,.4,-.54],.018);
 cottage(m,9.87,-.57,-.8,1.14,0x903b28);
 cottage(m,8.17,-.37,.17,.9,0x5a4951);
 for(let i=0;i<4;i++){
  const a=i*1.31+1,x=9+1.62*cos(a),z=1.87+1.44*sin(a);
  m.place(x,height(x,z),z,1.5-a);
  m.box(0,.33,0,1.15,.46,.74,light);
  for(const u of [-.54,.54])beam([u,0,0],[u,1.25,0]);
  for(let j=0;j<7;j++)for(const d of [-1,1]){
   const w=.2*j-.7,c=j%2?0xffefb9:[0xb42925,0x1b7376,0xc28617,0x922641][i];
   m.quad(m.point(w,1.41,0),m.point(w+.2,1.41,0),m.point(w+.2,1.04,.64*d),m.point(w,1.04,.64*d),c);
   m.box(w+.1,.985,.64*d,.2,.11,.025,c);
  }
 }
 cottage(m,-.65,-8.41,.2,1,0x55403a,0x86603a);
 m.place(1.38,height(1.38,-8.58),-8.58);
 m.rod([0,-.21,0],[0,1,0],1.06,.42,0x483a35,11);
 for(let i=0;i<6;i++)beam([-.88,.12+(i>2?.2:0),.64+.24*(i%3)],[.8,.12+(i>2?.2:0),.64+.24*(i%3)],.122,light);
 // Low corduroy causeway over the reed beds.
 for(let i=-6;i<=6;i++){
  const [x,z]=sites.bog,v=x+.146*i;
  m.place(v,height(v,z),z,-.24);m.box(0,.045,0,.139,.11,1.16,i%3?0x946435:light);
 }
 m.place(river(-4.6),.041,-4.6,-.24);
 for(let i=0;i<9;i++)beam([i*.16-.64,0,-1.23],[i*.16-.64,0,1.23],.083,light);
 for(const z of [-.81,.81])beam([-.69,.1,z],[.69,.1,z],.05);
 beam([-.48,0,.2],[-.48,1.56,.2],.032);
 m.tri(m.point(-.48,1.5,.2),m.point(-.48,1.28,.2),m.point(.18,1.23,.2),0xe4331f);
}
const mill:Vec=[-8.28,height(-8.28,-4.03),-4.03];
export function sails(m:Mesh,t:number){
 m.place(...mill,.3);
 for(let i=0;i<4;i++){
  const angle=i*PI/2+t*.38+.48;
  const p=(u:number,v:number):Vec=>[u*cos(angle)-v*sin(angle),u*sin(angle)+v*cos(angle)+2,1];
  m.rod(p(0,0),p(1.7,0),.05,.026,wood,5);
  for(let j=0;j<6;j++){
   const k=.48+j*.2;
   m.quad(m.point(...p(k,0)),m.point(...p(k+.19,0)),m.point(...p(k+.19,.29)),m.point(...p(k,.29)),0xffecb2);
   m.rod(p(k,0),p(k,.3),.015,.015,wood,4);
  }
 }
 m.oval(0,2,1,.15,.15,.14,wood);
}

// Separate the unrevealed trail from the public roads.
function track(m:Mesh,a:Site,b:Site,hidden:boolean){
 m.place();
 const sample=(t:number,d:number):Vec=>{
  const [x,,z]=road(a,b,t),[u,,v]=road(a,b,t+.002);
  const k=d*(1+.11*sin(t*39))/hypot(u-x,v-z);
  const X=x+(v-z)*k,Z=z-(u-x)*k;return [X,height(X,Z)+.029,Z];
 };
 for(let i=0;i<42;i++){
  const t=i/42,k=t+1/42;
  if(bank(sample(t,0)[0],sample(t,0)[2])<0)continue;
  for(let j=0;j<(hidden?1:3);j++){
   const w=hidden?.14:.268,lo=hidden?-w:[-w,-.103,.103][j],hi=hidden?w:[-.103,.103,w][j];
   m.quad(sample(t,lo),sample(t,hi),sample(k,hi),sample(k,lo),hidden?0xb49052:j===1?0xc19453:0xe1b26c,3);
  }
 }
}
export function landscape(){
 const m=new Mesh(4000000),r=rng(3114);
 const p=(x:number,z:number):Vec=>[x,height(x,z),z];
 for(let i=-68;i<68;i++)for(let j=-64;j<64;j++){
  const x=i*.34,z=j*.34,v=bank(x,z),a=p(x,z),b=p(x+.34,z),c=p(x+.34,z+.34),d=p(x,z+.34);
  const density=clamp(.52+.3*sin(1.54*x+z*.91)+.17*sin(z*2.7-x)+.18*cos(z*.92)+r()*.1);
  let co=mix(0x677336,0xb6a445,density);
  if(v<.62)co=mix(0xb78d59,co,clamp(v*1.6));
  if(a[1]>1.35)co=mix(co,0x646653,clamp((a[1]-1.35)*.59));
  m.quad(a,b,c,d,co,3);
 }
 const routePoints=[...roads, ['raft','house'] as [Site,Site]].flatMap(([a,b])=>Array.from({length:34},(_,i)=>road(a,b,i/34)));
 const clear=(x:number,z:number)=>names.some(k=>(sites[k][0]-x)**2+(sites[k][1]-z)**2<3.86)
  ||routePoints.some(([a,,b])=>(a-x)**2+(b-z)**2<.46)
  ||[[-7,4.6,2.4],[-8.3,-4.7,1.3],[0,-8.5,2],[-.7,5.5,2.6],[9,.4,2.4],[-4.5,-.35,1.6],[1.98,0,1.1]]
    .some(([a,b,k])=>(a-x)**2+(b-z)**2<k*k);
 // Terraces of cut grain with furrows, stooks and split rail fences.
 const fields=[[-7.6,1.38,4,3.33],[-10.82,-.6,2,4.76],[.11,-2.62,3.93,2.68],[9.6,6.12,3.71,3.1],[-2.8,-4.37,1.84,2.03]];
 for(const [x,z,w,d] of fields){
  const fp=(a:number,b:number):Vec=>[a,height(a,b)+.044,b];
  for(let i=0;i<29;i++){
   const u=x-w/2+w*i/29,t=w/30,base=tint(i%5?0xc18328:0x9d672a,r()*.31);
   for(let j=0;j<20;j++){
    const v=z-d/2+d*j/20,k=v+d/20;
    m.quad(fp(u,v),fp(u+t,v),fp(u+t,k),fp(u,k),base,3);
   }
  }
  for(let i=0;i<4;i++){
   const u=x+(r()-.5)*w,v=z+(r()-.5)*d;
   m.place(...p(u,v));m.rod([0,0,0],[0,.54,0],.26,.085,0xffbc49);
   m.rod([0,.31,0],[0,.37,0],.175,.17,0x89532a);
  }
  m.place();
  for(let i=0;i<7;i++){
   const u=x-w/2+w*i/7,v=z+d/2,a=fp(u,v),b=fp(u+w/7,v);
   m.rod(a,[u,a[1]+.38,v],.034,.03,wood,4);
   m.rod([u,a[1]+.24,v],[b[0],b[1]+.24,v],.026,.026,light,4);
  }
 }
 for(let i=0;i<8;i++)track(m,...roads[i],false);
 const [lx,,lz]=landing(1);
 m.place(lx-1.29,.2,lz);
 for(let i=0;i<10;i++)m.box(i*.16-.83,0,0,.149,.12,.87,i%2?wood:light);
 const crowns=[0xde6d18,0xed9b22,0xa33619,0xc65815,0xf5b831,0xa79d20,0x8c3621,0xe68815];
 for(let i=0;i<3900;i++){
  const x=r()*37-18.5,z=r()*33-16.5,y=height(x,z);
  if(y<.08||clear(x,z)||fields.some(([a,b,w,d])=>abs(a-x)<w/2+.1&&abs(b-z)<d/2+.12))continue;
  const edge=max(abs(x),abs(z)),pine=sin(.64*x+z*.53)+cos(.52*z-x*.32)+r()*.97<.44;
  const s=.45+r()*.77;
  if(edge<10&&sin(x*1.9+z)+cos(x-z*1.32)+r()*.95<.46)continue;
  m.place(x,y-.05,z,r()*6,s);
  if(i%9===0||y>1.47&&i%3===0){
   const f=y>1.36?1.38:.44;
   m.oval(0,0,0,f,f*(.49+r()),f*.78,tint(0x686966,r()*.31),6);
  }else if(pine){
   const base=tint(r()>.3?0x225341:0x36592d,r()*.19);
   m.rod([0,0,0],[0,.92,0],.081,.04,wood,4);
   for(let j=0;j<3;j++)m.rod([0,.3+j*.44,0],[0,1.47+j*.33,0],.62-j*.12,0,tint(base,.069*j),8);
  }else{
   const col=crowns[Math.floor(r()*crowns.length)];
   m.rod([0,-.08,0],[0,1.42,0],.1,.042,wood,5);
   const count=edge<12?4:2;
   for(let k=0;k<count;k++){
    const u=k?.34*cos(k*2.1):0,v=k?.32*sin(k*2.1):0;
    m.oval(u,k?1.19+r()*.25:1.75,v,.49,k?.53:.67,.49,tint(col,k?r()*.39-.27:.19),5);
   }
  }
 }
 m.place();
 for(let i=0;i<8600;i++){
  const x=r()*29-14.5,z=r()*24-12,y=height(x,z);
  if(y<0)continue;
  const v=bank(x,z);
  if(v<.44&&i%4===0)m.oval(x,y,z,.16,.12,.17,stone,4);
  else{
   const h=v<.52?.24:.042+.084*r(),c=[0xd8bc59,0x807d29,0x6a6b27,0xd78f21][i%4];
   m.tri([x-.056,y,z],[x+.017,y+h,z-.028],[x+.06,y,z],c);
  }
 }
 town(m);
 return m.pack();
}
export function stream(m:Mesh){
 m.place();
 for(let i=-70;i<70;i++){
  const p=(t:number,k:number):Vec=>[river(t)+k*(1.025+.21*cos(t*1.32)),.009,t];
  const z=i*.31;
  for(const [u,v,c] of [[-1.36,-.87,0x589993],[-.87,.87,0x1d7081],[.87,1.36,0x64aca2]])
   m.quad(p(z,u),p(z,v),p(z+.31,v),p(z+.31,u),c,1);
 }
}
export function paths(m:Mesh){
 for(let i=8;i<roads.length;i++)track(m,...roads[i],true);
}
