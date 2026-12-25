import {useCallback,useEffect,useRef,useState,type PointerEvent} from 'react';
import {sfx} from './play';
import type {Language} from './i18n';
import {Barn,Guide,Harvest,Meadow,Sheaf,Spindle,Spread,Tools} from './flax-art';
import {Flight,start,wind,type Point} from './flax-flight';
import {flaxWords} from './flax-words';
import './flax.css';

const clamp=(v:number,lo:number,hi:number)=>Math.max(lo,Math.min(hi,v));
const PULL=0,LAY=1,DEW=2,DRY=3,BREAK=4,SWEEP=5,SPIN=6,FLY=7;
const goal=[3,1,0,3,4,4,6,3];
const angle=({x,y}:Point)=>Math.atan2(y-197,x-247);
type Drag=Point&{id:number;index:number;last:number;rotation:number;distance:number};
const point=(e:PointerEvent<HTMLButtonElement>)=>{
 const r=e.currentTarget.getBoundingClientRect();
 return {x:(e.clientX-r.left)*400/r.width,y:(e.clientY-r.top)*320/r.height};
};
function Drops({water,side,label}:{water:number[];side:number;label:string}){
 return <span className="fx-drops">{water.map((count,i)=>
  <span key={i} className={side===i?'fx-wet':''} aria-label={label+' '+(i+1)+' · '+count}>
   {i+1}<svg aria-hidden="true" viewBox="0 0 46 20">
    {[0,1,2].map(j=><path key={j} transform={`translate(${8+15*j} 10)`} d="M0-8Q-12 8 0 8 12 8 0-8Z"
     fill={j<count?(count>3?'#fb7954':'#93e4eb'):'none'} stroke="#fff1cd" strokeWidth="1.5"/>)}
   </svg>
  </span>)}
 </span>;
}

export function Flax({role,l,finish}:{role:number;l:Language;finish:()=>void}){
 const t=flaxWords(l);
 const [race,compete]=useState(false),[seconds,tick]=useState(15);
 function sprint(){
  compete(true);tick(15);setN(0);steer(start);sfx('high');
 }
 const [stage,setStage]=useState(PULL),[n,setN]=useState(0),[picked,pick]=useState<number[]>([]);
 const done=race&&(seconds<=0||n>=9);
 useEffect(()=>{
  if(!race||done)return;
  const timer=setInterval(()=>{if(!document.hidden)tick(t=>Math.max(0,t-1))},1000);
  return ()=>clearInterval(timer);
 },[race,done]);
 const [wet,soak]=useState([1,0]),[side,face]=useState(0),[rain,setRain]=useState(()=>Math.random()<.5);
 const [aim,steer]=useState<Point>(start),[extra,reinforce]=useState(false);
 const [drag,move]=useState({index:-1,x:0,y:0,turn:0});
 const held=useRef<Drag|null>(null),scene=useRef<HTMLButtonElement>(null);
 const [reduced,reduce]=useState(()=>typeof matchMedia!=='undefined'&&matchMedia('(prefers-reduced-motion: reduce)').matches);
 useEffect(()=>{
  const media=matchMedia('(prefers-reduced-motion: reduce)');
  const update=()=>reduce(media.matches);
  media.addEventListener('change',update);
  return ()=>media.removeEventListener('change',update);
 },[]);
 const caught=useCallback(()=>setN(count=>count+1),[]);
 // Forecast is for the next morning. Turning exposes the other side first.
 // Early drying gives a usable, shorter flight. Extra twist earns another 22 units.
 const even=wet.every(w=>w>=2&&w<=3),over=wet.some(w=>w>3);
 const quality=(even?2:over?0:1)+(extra?1:0);
 const ready=stage===DEW?wet.every(w=>w>=1):stage===SPIN?n>=4:stage===FLY?n>=1:n>=goal[stage];
 const complete=stage===DEW?even||over&&ready:n>=goal[stage];
 const index=drag.index,up=clamp(-drag.y,0,84),down=clamp(drag.y/94,0,1);
 function reset(){
  held.current=null;move({index:-1,x:0,y:0,turn:0});
 }
 function advance(){
  reset();
  if(stage===FLY){finish();return}
  if(stage===SPIN)reinforce(n>=6);
  setStage(stage+1);setN(0);pick([]);sfx(stage===SPIN?'done':'pick');
  scene.current?.focus({preventScroll:true});
 }
 function morning(flip:boolean){
  const next=flip?1-side:side;
  face(next);
  soak(wet.map((w,i)=>w+(i===next?(rain?2:1):0)));
  setRain(Math.random()<.38);setN(n+1);sfx(flip?'hit':'tick');
 }
 function act(i=-1,spins=1){
  if(stage===FLY){if(!race)steer({...wind(n,quality)});return}
  if(stage===DEW&&!complete){morning(true);return}
  if(complete||stage===LAY){advance();return}
  if(stage===PULL||stage===DRY){
   const next=[0,1,2].filter(j=>!picked.includes(j)).sort((a,b)=>Math.abs(i-a)-Math.abs(i-b))[0];
   pick([...picked,next]);
  }
  const count=Math.min(goal[stage],n+spins);
  setN(count);sfx(count===goal[stage]?'high':stage===BREAK?'snap':stage===SWEEP?'pick':'hit');
 }
 function pointerDown(e:PointerEvent<HTMLButtonElement>){
  if(!e.isPrimary||e.button!==0||held.current)return;
  const p=point(e);
  const desired=stage===DRY?Math.round((p.y-181)/48):Math.round((p.x-68)/127);
  const chosen=[0,1,2].filter(j=>!picked.includes(j)).sort((a,b)=>Math.abs(desired-a)-Math.abs(desired-b))[0]??-1;
  e.currentTarget.setPointerCapture(e.pointerId);
  held.current={...p,id:e.pointerId,index:chosen,last:angle(p),rotation:0,distance:0};
  if(stage===FLY)steer(p);
 }
 function pointerMove(e:PointerEvent<HTMLButtonElement>){
  const d=held.current;
  if(!d||e.pointerId!==d.id)return;
  const p=point(e);
  if(stage===FLY){steer(p);return}
  if(complete)return;
  const x=p.x-d.x,y=p.y-d.y;
  d.distance=Math.max(d.distance,Math.hypot(x,y));
  if(stage===SPIN){
   const a=angle(p),delta=a-d.last;
   d.rotation+=Math.atan2(Math.sin(delta),Math.cos(delta));d.last=a;
  }
  move({index:d.index,x,y,turn:Math.abs(d.rotation)/Math.PI});
 }
 function pointerUp(e:PointerEvent<HTMLButtonElement>){
  const d=held.current;
  if(!d||e.pointerId!==d.id)return;
  const p=point(e);
  reset();
  if(stage===FLY){steer(p);return}
  const dx=p.x-d.x,dy=p.y-d.y;
  const tap=Math.max(d.distance,Math.hypot(dx,dy))<12;
  if(tap||stage===LAY||stage===SPIN||stage===DEW||complete||
    ((stage===PULL||stage===DRY)?dy<-22:dy>22)){
   act(d.index,stage===SPIN?Math.max(1,Math.round(Math.abs(d.rotation)/Math.PI)):1);
  }
 }
 const message=race?(done?n>=9?t.victory:t.flew:t.racing):stage===FLY?(n>=3?t.done[stage]:(quality<2?t.short:t.high)+' '+t.hint[stage]):
  stage===DEW&&over?(ready?t.weak:t.turn):stage===SPIN&&ready&&!complete?t.twist(n):complete?t.done[stage]:t.hint[stage];
 const action=complete&&stage!==FLY?t.next[stage]:t.action[stage];
 const count=race?(n+' / 9  ·  '+seconds+' '+t.sec):stage===DEW?'':stage===FLY?t.wind+' · '+n+(n<3?' / 3':''):n+' / '+goal[stage];
 return <div className="fx-game">
  <div className="fx-title">
   <h2>{t.title[stage]}</h2>
   <span aria-hidden="true">{Array.from({length:8},(_,i)=><i key={i} className={i<=stage?'fx-past':''}/>)}</span>
  </div>
  <button type="button" className="fx-scene" ref={scene} aria-label={action+' · '+message+' '+count}
   onPointerDown={pointerDown} onPointerMove={pointerMove} onPointerUp={pointerUp}
   onLostPointerCapture={e=>{if(held.current?.id===e.pointerId)reset()}}
   onClick={e=>{e.stopPropagation();if(e.detail===0)act()}}
   onKeyDown={e=>{
    if(!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown','Enter',' '].includes(e.key))return;
    e.stopPropagation();
    if(e.key===' '||e.key==='Enter')return;
    e.preventDefault();
    if(stage===FLY){
     const x=Number(e.key==='ArrowRight')-Number(e.key==='ArrowLeft'),y=Number(e.key==='ArrowDown')-Number(e.key==='ArrowUp');
     steer(p=>({x:clamp(p.x+23*x,50,350),y:clamp(p.y+23*y,117-22*quality,198)}));
    }else if(!e.repeat)act();
   }}>
   <svg viewBox="0 0 400 320" aria-hidden="true">
    {stage>=BREAK&&stage<=SPIN?<Barn/>:<Meadow weather={stage===DEW?(rain?'rain':'dew'):stage===DRY?'dry':'sun'} role={role} flight={stage===FLY}/>}
    {stage===PULL&&<Harvest picked={picked} index={index} pull={up} drift={clamp(drag.x,-34,34)}/>}
    {stage===LAY&&<>
     {[0,1,2].map(i=><g key={i} transform={`translate(84 ${236+(i-1)*(14+clamp(Math.hypot(drag.x,drag.y)*.52,0,34))}) rotate(90) scale(.5 1.56)`}><Sheaf laid/></g>)}
     {index<0&&<Guide x={200} y={230} angle={180}/>}
    </>}
    {(stage===DEW||stage===DRY)&&<Spread drying={stage===DRY} side={side} wet={wet}
     index={index} pull={up} dried={picked} turn={stage===DEW?clamp(Math.abs(drag.x)/112,0,1):0}/>}
    {(stage===BREAK||stage===SWEEP)&&<Tools scutch={stage===SWEEP} n={n} travel={down}/>}
    {stage===SPIN&&<Spindle turns={Math.min(6,n+drag.turn)}/>}
    {stage===FLY&&<Flight aim={aim} quality={quality} role={role} n={n} catchWind={caught} reduced={reduced} racing={race} stopped={done}/>}
   </svg>
   {stage===DEW?<span className="fx-weather">
    <Drops water={wet} label={t.side} side={side}/>{!complete&&<span>{rain?t.rain+' +2':t.dew+' +1'}</span>}
   </span>:stage!==LAY&&<span className="fx-score">{count}</span>}
  </button>
  <p role="status">{message}<span className="fx-read">{stage===DEW?
   wet.map((w,i)=>t.side+' '+(i+1)+' · '+w+(side===i?' ↑':'')).join(', ')+' · '+(rain?t.rain+' +2':t.dew+' +1'):count}</span></p>
  <div className="work-actions">
   {stage===DEW&&!complete&&!over&&<button type="button" onClick={()=>morning(false)}>{t.wait}</button>}
   {stage===FLY&&((!race&&n>=3)||done)&&<button type="button" className="work-primary" onClick={sprint}>{done?t.again:t.race}</button>}
   {(!complete||stage===FLY&&n<3)&&!race&&<button type="button" className={stage===FLY&&ready?'':'work-primary'} onClick={()=>act()}>{t.action[stage]}</button>}
   {(race||ready)&&<button type="button" className={stage===FLY?(n<3&&!race?'work-primary':''):complete?'work-primary':''} onClick={advance}>{t.next[stage]} →</button>}
  </div>
 </div>;
}
