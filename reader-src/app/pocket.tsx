import {useRef,useState} from 'react';
import {Coat} from './voyage-print';
import {sfx} from './play';
import {atPlay} from './workshop-words';

type Words=ReturnType<typeof atPlay>;
const colour=['#b9482b','#236761'];
const seam=[[94,68],[94,165],[180,207],[266,165],[266,68]];
const pins=seam.slice(1).flatMap(([x,y],i)=>Array.from({length:6},(_,j)=>{
 const [a,b]=seam[i];return [a+(x-a)*(j+1)/6,b+(y-b)*(j+1)/6];
}));
const thread=(n:number)=>[seam[0],...pins.slice(0,n)].map(p=>p.join(',')).join(' ');

export function Pocket({role,t,finish}:{role:number;t:Words;finish:()=>void}){
 const [step,sew]=useState(0),[miss,warn]=useState(false),[side,choose]=useState(-1);
 const work=useRef({step:0,pointer:-1}),done=step===pins.length;
 function stitch(to:number){
  work.current.step=to;sew(to);warn(false);
  if(to===pins.length)sfx('done');else if(!(to%2))sfx('tick');
 }
 function draw(e:React.PointerEvent<SVGSVGElement>){
  const u=work.current;
  if(u.pointer!==e.pointerId||u.step===pins.length)return;
  const r=e.currentTarget.getBoundingClientRect();
  const x=(e.clientX-r.left)*360/r.width,y=(e.clientY-r.top)*248/r.height;
  const dist=(i:number)=>Math.hypot(pins[i][0]-x,pins[i][1]-y);
  let nearest=u.step;
  for(let i=u.step+1;i<Math.min(pins.length,u.step+6);i++)if(dist(i)<dist(nearest))nearest=i;
  if(dist(nearest)<25)stitch(nearest+1);
  else if(dist(u.step)>46)warn(true);
 }
 const [x,y]=pins[step]||pins.at(-1)!;
 return <>
  <h2>{done?t.secret:t.stitch}</h2>
  {!done&&<p>{t.finger}</p>}
  <svg className="seam" viewBox="0 0 360 248" aria-label={t.finger}
    onPointerDown={e=>{work.current.pointer=e.pointerId;e.currentTarget.setPointerCapture(e.pointerId);draw(e)}}
    onPointerMove={draw} onLostPointerCapture={()=>{work.current.pointer=-1}}>
   <defs>
    <pattern id="twill" width="12" height="12" patternUnits="userSpaceOnUse"><path d="M0 6 6 0M6 12 12 6" stroke="#ffe2aa" strokeWidth="3" opacity=".14"/></pattern>
   </defs>
   <path fill={colour[role]} d="M0 0h360v248H0Z"/><path fill="url(#twill)" d="M0 0h360v248H0Z"/>
   {[0,1,2].map(n=><g key={n} transform={'translate(31 '+(50+n*74)+')'}>
    <circle r="14" cy="3" fill="#331c1e"/><circle r="14" fill="#dca354" stroke="#ffe193" strokeWidth="2"/>
    <path d="M-5-3 5 3m0-6L-5 3" stroke="#6c3a21" strokeWidth="3"/></g>)}
   <path d="M81 56Q180 42 279 56V177L180 225 81 177Z" fill="#321a22" opacity=".5"/>
   <path d="M81 46H279V173L180 220 81 173Z" fill={role?'#174b51':'#933320'} stroke="#6c3023" strokeWidth="2"/>
   <path d="M81 46H279V173L180 220 81 173Z" fill="url(#twill)"/>
   <path d="M80 46q100 28 200 0v12q-100 29-200 0Z" fill="#e7ac5d"/>
   <polyline points={thread(pins.length)} stroke="#fdd794" strokeDasharray="3 5" strokeWidth="3" fill="none"/>
   <polyline points={thread(step)} fill="none" stroke="#fff4cc" strokeWidth="5" strokeLinecap="round" strokeDasharray="8 5"/>
   {!done&&<g><circle cx={x} cy={y} r="18" fill="#fff2ac55" stroke="#ffdf76" strokeWidth="3"/>
    <circle cx={x} cy={y} r="6" fill="#ffee9e"/>
    <path d={'M'+x+' '+y+'l44-57'} stroke="#fffbec" strokeWidth="4" strokeLinecap="round"/>
    <path d={'M'+(x+44)+' '+(y-57)+'q25 4 27 35t54 32'} fill="none" stroke="#fff0b5" strokeWidth="2"/>
   </g>}
   {done&&side>=0&&<g transform="translate(180 55)"><g key={side} className="hide-treasure">
    {side?<g transform="rotate(-18)"><circle r="24" fill="#ecbd61" stroke="#573535" strokeWidth="4"/><path d="M8-21H65v24H19" fill="#e7ae56" stroke="#643e2a" strokeWidth="3"/><circle r="12" fill="#764c34"/><path d="M26-19v11h9v-11" fill="#3e3940"/></g>:
     <g stroke="#975338" strokeWidth="2"><path d="M-12 23-39-5Q-39-32-20-30-8-44 3-37 23-42 28-23 45-18 38 1L12 24Z" fill="#ffdeb1"/><path d="M-12 20-26-16M-6 22-12-27M0 22 3-29M6 22 17-28M12 20 30-12" fill="none"/></g>}
   </g></g>}
   {done&&side<0&&<g transform="translate(180 128)"><path d="M-24-11A24 24 0 0 1 24-11V13A24 24 0 0 1-24 13Z" stroke="#f8d180" fill="none" strokeWidth="4"/><path d="M-10 0 0 10 16-9" fill="none" stroke="#ffe4a1" strokeWidth="6"/></g>}
  </svg>
  {!done?<div className="work-actions">
    <small role="status">{miss?t.retry:step+' / '+pins.length}</small>
    <button className="work-primary" onClick={()=>stitch(step+1)}>{t.needle}</button>
   </div>:<>
    <div className="work-roles">{[t.shell,t.whistle].map((label,i)=><button key={i} aria-pressed={side===i} onClick={()=>{choose(i);sfx(i?'whistle':'horn')}}>
     <strong>{label}</strong></button>)}</div>
    {side!==-1&&<><p>{side?t.call:t.listen}</p><div className="work-actions"><button className="work-primary" onClick={finish}>{t.fitCoat} →</button></div></>}
   </>}
 </>;
}

export function Winter({role}:{role:number}){
 return <svg className="winter" viewBox="0 0 380 194" aria-hidden="true">
  <path d="M0 0h380v194H0Z" fill="#355767"/>
  {[0,1,2,3].map(i=><g key={i} transform={'translate('+(i*105-18)+' '+(50-i%2*28)+')'}>
   <path d="M0 40 49 1l48 39v120H0Z" fill={i%2?'#9c563c':'#24424d'}/>
   <path d="M-5 42 48 0l55 42" stroke="#f9f1d2" strokeWidth="10" fill="none"/>
   {[17,61].map(n=><g key={n}><path d={'M'+n+' 55h22v32H'+n+'Z'} fill="#ffda80"/><path d={'M'+n+' 71h21m-10-16v32'} stroke="#704330" strokeWidth="3"/></g>)}
  </g>)}
  <path d="M0 154q92-26 183-7t197-11v58H0Z" fill="#eaeedc"/>
  <ellipse cx="187" cy="175" rx="62" ry="6" fill="#98b9b6"/>
  <g className="ice-step"><g transform="translate(144 63) scale(1.3)">
   <path d="M19 58v26h-6m33-22v22h8" stroke="#393237" strokeWidth="10" fill="none" strokeLinecap="round"/>
   <circle cx="33" cy="-11" r="20" fill="#efb880" stroke="#47342a" strokeWidth="2"/>
   {!role&&<path d="M11-14q-1 35-11 38 16 8 20-20m34-19q2 34 12 39-16 7-20-20" fill="#633a29"/>}
   <path d="M10-18Q15-41 35-36 56-32 56-16L45-19l-16 2-17 1Z" fill="#f3b84e" stroke="#5c402c" strokeWidth="2"/>
   <circle cx="33" cy="-38" r="6" fill="#ffdb75"/>
   <path d="M24-11v3m17-3v3M28-3q4 7 11 0" fill="none" stroke="#3b2724" strokeWidth="2.4" strokeLinecap="round"/>
   <Coat colour={colour[role]}/><path d="M17 51v12l7 3 6-4V48" fill="#5c352c66" stroke="#ffc975" strokeDasharray="2 1"/>
  </g></g>
  <g className="flurry">{Array.from({length:88},(_,i)=><circle key={i} cx={i*127%383} cy={i*i*63%247-45} r={i%3*.65+1} fill="#fffceb" opacity=".9"/>)}</g>
 </svg>;
}
