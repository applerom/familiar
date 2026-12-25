import {useEffect,useRef,useState} from 'react';
import {sfx} from './play';
import {Horizon,Deck,Note,Traveller,Trunk} from './wind-print';
import type {Language} from './i18n';
import type {Episode} from './episodes';
import {inLanguage as tr} from './reader-profile';
import {atPlay} from './workshop-words';
import './wind.css';

const floor=301,span=2010;
const cargo=[[290,91,44],[485,94,58],[597,85,112],[685,76,45],[938,108,58],[1110,92,62],[1200,103,116],[1465,105,44],[1661,110,66],[1760,85,122]];
const notes=[[[195,245],[634,48],[871,165],[1250,52],[1820,108]],[[335,163],[628,59],[985,143],[1390,191],[1781,56]]];
type Input={keys:Set<string>;jump:number;goal?:number;start:boolean};
type Race={l:Language;ep:Episode;role:number;finish:()=>void};
const motion=(node:SVGElement,s:string)=>node.setAttribute('transform',s);
const pos=(x:number,y:number)=>'translate('+x.toFixed(1)+' '+y.toFixed(1)+')';
const bound=(x:number,min:number,max:number)=>Math.max(min,Math.min(x,max));

export function Run({l,ep,role,finish}:Race) {
 const t=atPlay(l),svg=useRef<SVGSVGElement>(null),time=useRef<HTMLElement>(null);
 const [round,replay]=useState(0),[storm,change]=useState(false),[paused,pause]=useState(false);
 const [won,win]=useState(false),[score,report]=useState(0),[started,start]=useState(false);
 const [best,save]=useState([0,0]),[behind,turn]=useState(false);
 const state=useRef<Input>({keys:new Set(),jump:0,start:false});
 const stop=()=>{state.current.keys.clear();state.current.goal=undefined;state.current.jump=0;pause(true)};
 function newGame(hard:boolean){
  state.current={keys:new Set(),jump:0,start:false};
  change(hard);replay(i=>i+1);win(false);report(0);turn(false);start(false);pause(false);
 }
 function act(key:string,down:boolean){
  const u=state.current;
  if(!down){u.keys.delete(key);return}
  if(paused||won)return;
  if(!u.start){start(true);u.start=true;sfx('tick')}
  if(key==='jump')u.jump=.19;
  else{u.goal=undefined;u.keys.add(key)}
 }
 useEffect(()=>{
  const key=(e:KeyboardEvent)=>{
   if(e.altKey||e.ctrlKey||e.metaKey)return;
   if(e.code==='KeyP'&&e.type==='keydown'&&!e.repeat&&!won){if(paused)pause(false);else stop();return}
   const k=({ArrowLeft:'left',ArrowRight:'right',KeyA:'left',KeyD:'right',ArrowUp:'jump',KeyW:'jump',Space:'jump'} as Record<string,string>)[e.code];
   if(!k||paused||won||e.code==='Space'&&e.target instanceof Element&&e.target.closest('button:not(.running-key)'))return;
   e.preventDefault();if(!e.repeat)act(k,e.type==='keydown');
  };
  const away=()=>{if(state.current.start&&!won)stop()};
  window.addEventListener('keydown',key);window.addEventListener('keyup',key);window.addEventListener('blur',away);
  return ()=>{window.removeEventListener('keydown',key);window.removeEventListener('keyup',key);window.removeEventListener('blur',away)};
 },[paused,won]);
 const frozen=useRef(false);
 useEffect(()=>{frozen.current=paused},[paused]);
 useEffect(()=>{
  const scene=svg.current!,el=(id:string)=>scene.querySelector<SVGElement>('#'+id)!;
  const camera=el('camera'),man=el('runner'),shade=el('footprint'),foam=el('foam'),birds=el('flock'),ribbon=el('gust');
  const notesNow=notes[role].map(([x,y],i)=>({x,y,node:el('money'+i),got:false}));
  const joints=['boot0','boot1','far-arm','near-arm'].map(el);
  const u=state.current,reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;
  let x=82,y=floor,vx=0,vy=0,facing=1,walk=0,standing=true,clock=0,elapsed=0,frame=0,last=0,left=0,score=0,back=false,done=false;
  let grace=.1,active=true;
  const tap=(e:PointerEvent)=>{
   if(frozen.current||done)return;
   const box=scene.getBoundingClientRect();
   const target=left+520*(e.clientX-box.left)/box.width;
   if(Math.abs(x-target)>25)u.goal=bound(target,22,span-22);
   if(350*(e.clientY-box.top)/box.height<y-25||Math.abs(x-target)<25)u.jump=.19;
   if(!u.start){u.start=true;start(true);sfx('tick')}
  };
  scene.addEventListener('pointerdown',tap);
  function paint(now:number){
   const dt=last?Math.min((now-last)/1000,.042):0;last=now;
   if(frozen.current){frame=requestAnimationFrame(paint);return}
   if(u.start)elapsed+=dt;
   clock+=dt;
   const gust=storm&&u.start?Math.sin(elapsed*2.35):0;
   let dir=Number(u.keys.has('right'))-Number(u.keys.has('left'));
   if(u.goal!==undefined){
    const dx=u.goal-x;
    if(Math.abs(dx)<6){u.goal=undefined;vx=0}else dir=Math.sign(dx);
   }
   if(dir)facing=dir;
   if(u.jump>0&&grace>0){vy=-Math.min(576,Math.sqrt(Math.max(1,y-80)*2460));u.jump=grace=0;standing=false;sfx('pick')}
   u.jump-=dt;
   const pace=storm?234:206;
   vx+=(dir*pace-vx)*Math.min(1,dt*(dir?16:21));
   x=bound(x+(vx+gust*(standing?0:143))*dt,23,span-23);
   const from=y;
   y+=vy*dt+615*dt*dt;vy+=1230*dt;
   let landing=floor;
   for(const [a,w,h] of cargo)if(x>=a-9&&x<=a+w+9&&from<=floor-h+.01&&vy>=0)landing=Math.min(landing,floor-h);
   standing=y>=landing;
   if(standing){y=landing;vy=0;grace=.115;walk+=Math.abs(vx)*dt/11}
   else grace-=dt;
   left=bound(x-213,0,span-520);
   const cycle=standing?Math.sin(walk)*Math.min(1,Math.abs(vx)/80):.88;
   motion(camera,pos(-left,0));
   motion(shade,pos(x,floor+1)+' scale('+(standing?1:.6)+' 1)');
   motion(man,pos(x,y-(standing?Math.abs(cycle)*3:0))+' scale('+facing+' 1)');
   joints.forEach((joint,i)=>motion(joint,'rotate('+(cycle*[38,-38,-47,47][i]).toFixed(1)+' 0 '+(i<2?-28:-46)+')'));
   if(!reduce){
    motion(foam,pos(-(clock*39+left*.24)%216,0));motion(birds,pos(82*Math.sin(clock*.58),10*Math.sin(clock*1.52)));
   }
   if(storm)motion(ribbon,pos(gust*120,0));
   let nearest=Infinity;
   for(const [i,n] of notesNow.entries()){
    if(n.got)continue;
    const phase=clock*1.9+i*1.9;
    const a=n.x+Math.sin(phase)*(storm?49:reduce?0:15),b=n.y+Math.cos(phase)*(storm?18:reduce?0:11);
    motion(n.node,pos(a,b)+' rotate('+(reduce?0:Math.sin(phase)*25).toFixed(1)+')');
    if(Math.abs(x-a)<38&&b>y-86&&b<y+12){
     n.got=true;n.node.style.visibility='hidden';++score;report(score);sfx(score===5?'done':'hit');
    }else if(Math.abs(a-x)<Math.abs(nearest))nearest=a-x;
   }
   if((nearest<0)!==back){back=nearest<0;turn(back)}
   const shown=elapsed.toFixed(1);
   if(time.current&&time.current.textContent!==shown)time.current.textContent=shown;
   if(score===5){
    done=true;win(true);
    save(old=>old.map((n,i)=>i===+storm&&(!n||elapsed<n)?elapsed:n));return;
   }
   if(active)frame=requestAnimationFrame(paint);
  }
  for(const n of notesNow)n.node.style.visibility='';
  frame=requestAnimationFrame(paint);
  return ()=>{active=false;cancelAnimationFrame(frame);scene.removeEventListener('pointerdown',tap)};
 },[round,role,storm]);
 function button(key:string,label:string,text:string){
  return <button aria-label={label} data-run={key} className="running-key" disabled={won||paused}
    onPointerDown={e=>{e.currentTarget.setPointerCapture(e.pointerId);act(key,true)}}
    onPointerUp={()=>act(key,false)} onLostPointerCapture={()=>act(key,false)} onPointerCancel={()=>act(key,false)}
    onContextMenu={e=>e.preventDefault()} onClick={e=>{if(!e.detail){act(key,true);act(key,false);if(key!=='jump'){
      const player=svg.current!.querySelector<SVGElement>('#runner')!.getCTM()!;
      const local=svg.current!.querySelector<SVGElement>('#camera')!.getCTM()!.inverse().multiply(player).e;
      state.current.goal=bound(local+(key==='right'?62:-62),23,span-23);
    }}}}>{text}</button>;
 }
 return <div className="wind-run">
   <div className="sea-meter"><b aria-live="polite">${score*5} / $25</b><span><i ref={time}/> {t.sec}</span>
    <button disabled={won} aria-label={paused?t.resume:t.pause} onClick={()=>paused?pause(false):stop()}>{paused?'▶':'Ⅱ'}</button>
   </div>
   <div className="wind-view">
    <svg viewBox="0 0 520 350" aria-label={t.jumpInfo} ref={svg}>
     <Horizon storm={storm}/>
     <g id="gust" stroke="#fff1d2" strokeWidth="2" opacity=".8">{storm&&Array.from({length:9},(_,i)=><path key={i} d={'M'+((i*311)%690-80)+' '+(26+i*30)+'h92l10 -5'}/>)}</g>
     <g id="camera">
      <Deck end={span}/>
      <ellipse id="footprint" rx="26" ry="5" fill="#341b2760"/>
      {cargo.map(([x,w,h])=><Trunk key={x} x={x} w={w} y={floor-h} h={h}/>)}
      <g id="runner"><Traveller role={role}/></g>
      {notes[role].map((_,i)=><g id={'money'+i} key={i}><Note/></g>)}
     </g>
    </svg>
    {paused&&<button className="wind-wait" onClick={()=>pause(false)}>▶ {t.resume}</button>}
   </div>
   {won?<><h2>{t.got}</h2><p>{tr(ep.arrival,l)} · {new Intl.DateTimeFormat(l,{day:'numeric',month:'long',timeZone:'UTC'}).format(Date.parse(ep.land!))}. {t.shore}</p>
    <div className="work-actions"><button onClick={()=>newGame(!storm)}>{storm?t.calm:t.storm}</button>
     <button className="work-primary" onClick={finish}>{t.ride} →</button></div></>:<>
    <div className="run-controls">{button('left',t.left,'←')}{button('right',t.right,'→')}{button('jump',t.jump,'↑ '+t.jump)}</div>
    <div className="wind-goal"><b aria-hidden="true">{behind?'←':'→'}</b><span>{!started?t.jumpInfo:behind?t.behind:storm?t.gust:t.goOn}</span></div>
    <div className="wind-modes"><button aria-pressed={storm} onClick={()=>newGame(!storm)}>{storm?'✓ ':''}{t.storm}{best[+storm]?' · '+best[+storm].toFixed(1)+' '+t.sec:''}</button><button onClick={()=>newGame(storm)}>↶ {t.again}</button></div>
   </>}
 </div>;
}

function House({n,goal}:{n:number;goal:boolean}){
 const colour=['#ae5039','#456e67','#ac7249','#748c8a'][n%4];
 return <g transform={'translate('+(n*223+7)+' 0)'}>
  <path d="M22 254V89l80-49 90 49v165Z" fill={colour} stroke="#2f3540" strokeWidth="3"/>
  {Array.from({length:18},(_,j)=><path key={j} stroke="#ffe0a6" opacity=".22" d={'M24 '+(96+j*9)+'h165'}/>)}
  <path d="M11 94 102 37l100 57" fill="none" stroke="#262f39" strokeWidth="11"/>
  <path d="M140 47V24h26v44M6 259v-26q0-34 7-5l11-8v39" fill="#343a3d"/>
  {[48,94,142].map((x,i)=><g key={x}>
   <rect x={x} y="102" width="30" height="43" fill={i!==n%3||goal?'#ffdc87':'#243846'} stroke="#efd6ab" strokeWidth="4"/>
   <path d={'M'+x+' 123h30m-15-20v40'} stroke="#795333" strokeWidth="2"/>
   {i!==1&&<rect x={x} y="173" width="30" height="44" fill="#ffcf78" stroke="#f4ce91" strokeWidth="4"/>}
  </g>)}
  <rect x="85" y="168" width="48" height="84" fill={goal?'#ffe9a8':'#303844'} stroke="#d3ba8e" strokeWidth="5"/>
  <path d="M79 250h60m-66 7h72" stroke="#4b3934" strokeWidth="7"/>
  {goal&&<g transform="translate(145 178)">
   <circle r="30" fill="#ffdb7a" opacity=".46"/>
   <g transform="scale(-.95 .95) translate(0 79)"><Traveller role={0} coat="#764030"/></g>
   <path d="m-11 38 14-8 9-27" fill="none" stroke="#764030" strokeWidth="11"/><circle cx="13" cy="3" r="6" fill="#f3c898"/>
   <g className="tram-wave"><path d="M12 6Q-5-7-32 1L-56-17l8 28 45 4Z" fill="#d82f23" stroke="#ffe7ad" strokeWidth="3"/></g>
  </g>}
 </g>;
}
function Car({role}:{role:number}){
 return <g transform="translate(76 0)">
  <path d="M49 159l84-74" stroke="#1b2c33" strokeWidth="5"/>
  {[31,127].map(x=><g key={x}><circle cx={x} cy="278" r="14" fill="#152935"/><circle cx={x} cy="278" r="7" fill="#ab9867"/></g>)}
  <rect x="10" y="159" width="142" height="110" rx="8" fill="#b53928" stroke="#4c2b21" strokeWidth="4"/>
  <path fill="#f2bc64" d="M10 166h141v56H10Z"/>
  {[18,54,90,126].map(n=><rect key={n} x={n} y="170" width="20" height="42" rx="3" fill="#254759"/>)}
  <path d="M5 160h152m-135-10h116" stroke="#202f37" strokeWidth="10" strokeLinecap="round"/>
  <path fill="#ae7341" d="M25 145h110v9H25Z"/>
  <g transform="translate(101 240) scale(.8)"><Traveller role={role}/></g>
  <path fill="#983323" d="M13 212h136v52H13Z"/>
  <path d="M12 217h138M11 260h140" stroke="#f5c46d" strokeWidth="3"/>
  <path d="M1 269h168" stroke="#252938" strokeWidth="8" strokeLinecap="round"/>
  <text x="79" y="248" textAnchor="middle" fill="#ffda88" fontSize="26" fontWeight="bold" fontFamily="Georgia">7</text>
  <circle cx="153" cy="240" r="9" stroke="#503729" strokeWidth="4" fill="#fff1bc"/>
  <path d="M157 239l154-42v84l-154-39" fill="#ffdf91" opacity=".33"/>
 </g>;
}

export function Tram({l,ep,role,finish}:Race) {
 const t=atPlay(l),road=useRef<SVGGElement>(null),pull=useRef<()=>void>(()=>{}),meter=useRef<HTMLSpanElement>(null);
 const [mode,set]=useState('wait'),[trial,replay]=useState(0),[misses,miss]=useState(0);
 const target=role?6:5;
 useEffect(()=>{
  let frame=0,dist=0,last=0,ring=-1;
  const pace=role?169:145,brake=pace*.76,stop=target*223+152-213;
  const aim=meter.current!;
  function paint(now:number){
   const dt=last?Math.min((now-last)/1000,.05):0;last=now;
   const before=stop-dist;
   if(ring<0)dist+=pace*dt;
   else dist=ring+brake*(1-Math.max(0,1-(now-start)/1520)**2);
   motion(road.current!,pos(-dist,0));
   aim.style.width=Math.max(0,Math.min(100,100*dist/stop))+'%';
   if(ring>=0&&now-start>=1520||before< -124){
    const dx=stop-dist,close=Math.abs(dx)<(misses>1?102:69);
    set(close?'home':dx>0?'early':'late');
    if(!close)miss(n=>n+1);
    sfx(close?'treasure':'low');pull.current=()=>{};return;
   }
   frame=requestAnimationFrame(paint);
  }
  let start=0;
  pull.current=()=>{
   if(!frame){frame=requestAnimationFrame(paint);set('ride');sfx('tick')}
   else if(ring<0){ring=dist;start=performance.now();set('brake');sfx('bell')}
  };
  motion(road.current!,pos(0,0));aim.style.width='0';
  return ()=>cancelAnimationFrame(frame);
 },[trial,role]);
 const missStop=mode==='early'||mode==='late',home=mode==='home';
 return <div className="wind-run">
   <h2>{home?ep.roles[role].street:t.bell}</h2>
   <p role="status">{home?t.knock:missStop?mode==='early'?t.early:t.late:t.ring}</p>
   <div className="tram-scene">
    <svg viewBox="0 0 520 328" aria-hidden="true">
     <defs><linearGradient id="dusk" x2="0" y2="1"><stop stopColor="#364969"/><stop offset=".6" stopColor="#ffa369"/></linearGradient></defs>
     <path fill="url(#dusk)" d="M0 0h520v328H0Z"/><circle cx="373" cy="80" r="43" fill="#ffdb8b"/>
     <path fill="#35414b" opacity=".6" d="M0 240V85h57v35h40V70h26V45h14v26h12v42h13V85h73v40h51V56h18V14h9v93h58V86h34v44h43V88h72v156Z"/>
     <path fill="#564643" d="M0 248h520v80H0Z"/>
     <g ref={road}>
      {Array.from({length:10},(_,i)=><House n={i} key={i} goal={i===target}/>)}
      <rect x={target*223+83} y="297" width="138" height="16" rx="8" fill="#ffe17f"/>
      <path d={'M'+(target*223+110)+' 265h120'} stroke="#e8b766" strokeWidth="6"/>
     </g>
     <path stroke="#27323a" strokeWidth="3" d="M0 86h520M0 294h520M0 313h520"/>
     <path stroke="#f3c986" strokeWidth="2" d="M0 291h520"/>
     {!home&&<Car role={role}/>}{home&&<g transform="translate(104 274) scale(.93)"><Traveller role={role}/></g>}
     {!home&&<path d="m205 292 8 11 8-11Z" fill="#fffbce"/>}
     {misses>0&&!home&&<g><path stroke="#ffeeae" strokeWidth="3" strokeDasharray="4 5" d={'M'+(213+(role?128:110))+' 90v197'}/><path d={'M'+(213+(role?128:110))+' 85l-13-19h26Z'} fill="#fff0b0"/></g>}
    </svg>
    <div><span ref={meter}/></div>
   </div>
   <div className="work-actions">
    {home?<button className="work-primary" onClick={finish}>{t.door} →</button>:missStop?<>
     <button onClick={()=>{replay(n=>n+1);set('wait')}}>↶ {t.again}</button>
     <button className="work-primary" onClick={finish}>{t.walk} →</button></>:
     <button className="work-primary" disabled={mode==='brake'} onClick={()=>pull.current()}>{mode==='wait'?t.ride:mode==='brake'?t.braking:t.pull}</button>}
   </div>
   {!!misses&&!home&&!missStop&&<small>{t.marker}</small>}
 </div>;
}
