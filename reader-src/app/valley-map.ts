import {Mesh,sin,cos,PI,clamp,hypot,type Vec} from './valley-mesh';
import {Lens,gpu} from './valley-gl';
import {spot,road,landscape,stream,paths,sails} from './valley-land';
import {names,sites,visible,route,type Site,type Run} from './valley-game';

function traveller(m:Mesh,pos:Vec,a:number,t:number,pace:number,foot:boolean){
 const leather=0x5e2a19,coat=0x174157,red=0xc21d18,black=0x26171b;
 const [x,y,z]=pos;
 m.place(x,y+.046,z,a,1.12);
 const rod=(a:Vec,b:Vec,r:number,c:number,end=r)=>m.rod(a,b,r,end,c,6);
 const gait=t*13,dy=.044*Math.sin(gait*2)*pace;
 const Y=(foot?.55:1.04)+dy;
 const ring=(angle:number):Vec=>m.point(.77*cos(angle),.05,.77*sin(angle));
 for(let k=0;k<32;k++){
  const p=ring(k*PI/16),q=ring((k+1)*PI/16);
  m.rod([p[0]-x,p[1]-y,p[2]-z],[q[0]-x,q[1]-y,q[2]-z],.024,.024,0xffd934,4,2);
 }
 if(!foot){
  m.oval(0,.71+dy,0,.68,.335,.29,0xa34b24,10);
  rod([.34,.73,0],[.57,1.19+dy,0],.255,leather,.128);
  rod([.42,.97,0],[.46,1.31+dy,0],.12,black,.058);
  rod([.54,1.24+dy,0],[.87,1.04+dy,0],.166,0xb85d30,.102);
  rod([.82,1.08+dy,0],[.91,1.02+dy,0],.104,black,.09);
  for(const s of [-1,1]){
   rod([.56,1.28+dy,s*.08],[.52,1.48+dy,s*.103],.059,leather,0);
   m.oval(.66,1.23+dy,s*.128,.031,.033,.024,black,4);
   rod([.7,1.15+dy,s*.136],[.19,1.31+dy,s*.115],.014,black);
   for(const f of [-1,1]){
    const q=.43*f,h=sin(gait+s*f*PI/2)*pace,l=Math.max(0,cos(gait+s*f*PI/2))*pace;
    const knee:Vec=[q+h*.155-f*.044,.34+l*.085,s*.149],hoof:Vec=[q+h*.265,.1+l*.15,s*.153];
    rod([q,.69+dy,s*.15],knee,.112,leather,.065);
    rod(knee,hoof,.062,black,.043);m.oval(...hoof,.09,.078,.073,black,5);
   }
  }
  rod([-.51,.91,0],[-.76,.54,.11*sin(t*3)],.064,black,.122);
  rod([-.76,.54,.11*sin(t*3)],[-.84-.18*pace,.21,.066*sin(t*3)],.124,black,.036);
  m.box(-.07,.89+dy,0,.46,.17,.59,0x8d1a26);
 }
 rod([0,Y,0],[.033,Y+.38,0],.137,coat,.193);
 for(const s of [-1,1]){
  rod([0,Y,s*.13],[foot?.13*s*pace*sin(gait):.17,Y-.23,s*(foot?.084:.26)],.088,0x735033);
  rod([foot?.13*s*pace*sin(gait):.17,Y-.23,s*(foot?.084:.26)],[foot?.19*s*pace*sin(gait):.1,Y-.474,s*(foot?.084:.31)],.077,black);
  rod([0,Y+.34,s*.14],[.24,Y+.21,s*.15],.082,coat,.066);
 }
 m.oval(.04,Y+.54,0,.142,.186,.139,0xe7995b,8);m.oval(.01,Y+.64,0,.165,.135,.151,0x412118);
 m.oval(.01,Y+.397,0,.186,.081,.19,red);
 const cape=(u:number,v:number)=>m.point(-.08-u*(foot?.21:.65),Y+.4-.49*u+sin(t*5+u*5)*.043*u,v*(.16+.13*u));
 for(let k=0;k<6;k++)m.quad(cape(k/6,-1),cape(k/6,1),cape((k+1)/6,1),cape((k+1)/6,-1),red);
}
function skiff(m:Mesh,p:Vec,a:number,t:number){
 m.place(...p,a);
 m.oval(0,.06,0,1.34,.19,.49,0x743c1f,12);
 for(const d of [-1,1]){
  m.rod([-.88,.17,d*.32],[.88,.17,d*.32],.057,.05,0xe29d4f,5);
  m.rod([.13,.37,d*.21],[.23+.46*sin(8*t),-.08,d*.94],.036,.064,0xc78441);
  m.rod([d*.41,.16,0],[d*.41,.52,0],.16,.128,d===1?0x1e4551:0x9b2821,8);
  m.oval(d*.41,.62,0,.12,.15,.13,0xe39c69);
  m.oval(d*.41,.72,0,.14,.118,.15,d===1?0x442322:0x8b3214);
  m.rod([-1,.01,d*.41],[-1.85,.02,d*.57],.016,.031,0xd7e9bc);
 }
}
type State={run:Run;to:Site;travel?:Site;arrived:()=>void};
export function atlas(canvas:HTMLCanvasElement,tags:HTMLElement,initial:State,onPick:(id:Site)=>void,onFallback:()=>void){
 let state=initial,cam=new Lens(),scene:ReturnType<typeof gpu>;
 const still=matchMedia('(prefers-reduced-motion: reduce)').matches;
 try{if(canvas.getContext('webgl2',{alpha:false,antialias:false,stencil:true}))scene=gpu(canvas,landscape())}catch{scene=undefined}
 const layer=new Mesh(86016),water=new Mesh(80000);stream(water);
 const river=water.pack(),trail=new Mesh(64000);paths(trail);const hidden=trail.pack();
 let start=0,dirty=true,frame=0,timer=0,disposed=false,fitted=true;
 const coords=new Map<Site,number[]>();
 const redraw=()=>{dirty=true;queue()};
 function queue(){
  clearTimeout(timer);
  if(!frame&&!disposed&&!document.hidden)frame=requestAnimationFrame(draw);
 }
 function fit(){
  fitted=true;cam.x=cam.z=0;cam.angle=.13;cam.pitch=.849;
  cam.zoom=scene&&canvas.closest('.vale-world')?.querySelector('.opening')?Math.max(1.05,cam.h/cam.w*1.04):1;redraw();
 }
 function focus(id:Site){
  const [x,z]=sites[id];cam.x=x;cam.z=z;fitted=false;
  cam.zoom=Math.max(cam.zoom,Math.min(3,56/(cam.scale/cam.zoom)));redraw();
 }
 function place(){
  for(const id of names){
   const [x,y]=cam.xy(spot(id));coords.set(id,[x,y]);
   const tag=tags.querySelector<HTMLElement>('[data-site="'+id+'"]')!;
   tag.style.left=x+'px';tag.style.top=y+'px';
  }
 }
 function draw(now:number){
  frame=0;if(!cam.w||!cam.h||disposed)return;
  const {run:s,to,travel}=state;
  if(dirty)place();
  const t=still?0:now*.001,moving=!!travel;
  const row=s.at==='raft'&&travel==='house';
  const progress=travel?still||!scene?1:clamp((now-start)/(row?2080:800)):0;
  const at=s.at,p=travel?road(at,travel,progress):spot(at);
  if(scene){
   const a=travel?road(at,travel,progress+.006):undefined;
   const angle=a?Math.atan2(p[2]-a[2],a[0]-p[0]):-.32;
   if(row&&progress<.69)skiff(layer,p,angle,t);
   else traveller(layer,p,angle,t,moving?1:0,s.ending==='sea');
   sails(layer,t);
   layer.place();
   const path=route(s,to);
   for(let i=1;i<path.length&&!moving;i++){
    const n=path[i-1]==='raft'&&path[i]==='house'?31:11;
    for(let k=1;k<n;k++){
     const [x,y,z]=road(path[i-1],path[i],k/n),r=.09+.021*sin(6*t-k);
     layer.oval(x,y+.142,z,r*1.41,.039,r*1.41,0x542a0c,6);
     layer.oval(x,y+.188,z,r,.056,r,i<=s.left?0xffbf22:0xd32319,6,2);
    }
   }
   for(let i=0;i<5;i++){
    const x=(t*.91+i*.78)%32-16,z=-2+sin(t*.19)*3-i*.51,y=3.38+sin(i+2*t)*.15;
    for(const d of [-1,1])layer.tri([x,y,z],[x-.2,y,z],[x-.05,y+sin(t*5-i)*.21,z+.34*d],0x202431);
   }
   scene.paint(cam,1-s.left/s.limit,t,dirty,[river,...(s.secret?[hidden]:[]),layer.pack()]);
  }
  dirty=false;
  if(travel&&progress===1){state={...state,travel:undefined};state.arrived();return}
  if(moving)queue();
  else if(scene&&!still)timer=window.setTimeout(queue,65);
 }
 const resize=new ResizeObserver(()=>{
  cam.w=canvas.clientWidth;cam.h=canvas.clientHeight;if(fitted)fit();else redraw();
 });
 resize.observe(canvas);document.addEventListener('visibilitychange',queue);
 const fingers=new Map<number,[number,number]>();
 let moved=false;
 function zoom(factor:number,x=cam.w/2,y=cam.h/2){
  if(!scene)return;
  const old=cam.zoom;cam.zoom=clamp(cam.zoom*factor,.84,3.8);
  const k=1-cam.zoom/old;
  cam.drag((x-cam.w/2)*k,(y-cam.h/2)*k);fitted=false;redraw();
 }
 canvas.onwheel=e=>{
  e.preventDefault();zoom(Math.exp(-clamp(e.deltaY,-180,180)*.0019),e.offsetX,e.offsetY);
 };
 canvas.onpointerdown=e=>{
  if(!fingers.size)moved=false;
  fingers.set(e.pointerId,[e.clientX,e.clientY]);canvas.setPointerCapture(e.pointerId);
 };
 canvas.onpointermove=e=>{
  const p=fingers.get(e.pointerId);if(!p)return;
  const dx=e.clientX-p[0],dy=e.clientY-p[1];
  if(!moved&&hypot(dx,dy)<4)return;moved=true;
  const q=[...fingers.values()].find(a=>a!==p);
  if(scene){
   fitted=false;
   if(q)zoom(hypot(q[0]-e.clientX,q[1]-e.clientY)/Math.max(1,hypot(q[0]-p[0],q[1]-p[1])));
   else if(e.buttons===2||e.shiftKey){cam.angle-=dx*.009;cam.pitch=clamp(cam.pitch+dy*.004,.44,1.28)}
   else cam.drag(dx,dy);
   redraw();
  }
  fingers.set(e.pointerId,[e.clientX,e.clientY]);
 };
 canvas.oncontextmenu=e=>e.preventDefault();
 canvas.onpointercancel=e=>{fingers.delete(e.pointerId)};
 canvas.onpointerup=e=>{
  fingers.delete(e.pointerId);if(moved||state.travel)return;
  let dist=Math.max(28,cam.scale*2.08),best:Site|undefined;
  coords.forEach(([x,y],id)=>{
   const d=hypot(x-e.offsetX,y-e.offsetY-cam.scale*.56);
   if(visible(state.run,id)&&d<dist){dist=d;best=id}
  });
  if(best)onPick(best);
 };
 const fallback=()=>{scene=undefined;onFallback();fit()};
 if(!scene)fallback();
 canvas.addEventListener('webglcontextlost',fallback);
 return {
  update(a:State){
   const s=state.run;
   if(a.travel&&a.travel!==state.travel){
    start=performance.now();
    if(s.at==='raft'&&a.travel==='house')fit();
   }
   if(s.left/s.limit!==a.run.left/a.run.limit||s.secret!==a.run.secret)dirty=true;
   state=a;
   if(scene&&a.run.at!==s.at&&!fitted){
    const [x,y]=cam.xy(spot(a.run.at));if(x<50||x>cam.w-50||y<55||y>cam.h-70)focus(a.run.at);
   }
   queue();
  },
  rotate(d:number){cam.angle+=d*.4;fitted=false;redraw()},zoom,fit,focus,
  free(){
   disposed=true;resize.disconnect();document.removeEventListener('visibilitychange',queue);cancelAnimationFrame(frame);clearTimeout(timer);scene?.free();
   canvas.removeEventListener('webglcontextlost',fallback);
   canvas.onpointercancel=canvas.onpointerup=canvas.onpointermove=canvas.onpointerdown=canvas.oncontextmenu=canvas.onwheel=null;
  }
 };
}
