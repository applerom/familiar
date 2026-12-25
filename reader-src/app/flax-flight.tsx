import {memo,useEffect,useRef} from 'react';
import {Kite,Spark} from './flax-art';
import {sfx} from './play';

export type Point={x:number;y:number};
const clamp=(x:number,lo:number,hi:number)=>Math.max(lo,Math.min(hi,x));
export function wind(n:number,quality:number){
 const top=117-22*quality;
 return [{x:98,y:top+16},{x:324,y:top+28},{x:197,y:top+2},
  {x:62,y:155},{x:288,y:top+7},{x:154,y:top+57}][n%6];
}
export const start={x:175,y:154};

const Flock=memo(function Flock(){
 return <g>
  {[[56,140,.67],[130,119,.84],[306,139,.75],[359,90,.5],[227,63,.47]].map(([x,y,s],i)=>
   <g key={i} transform={`translate(${x} ${y}) scale(${s}) rotate(${i%2?14:-15})`}>
    <g className="fx-bird" style={{animationDelay:-i*.6+'s'}}>
     <path fill="#123d49" d="M-30 2-14-2Q-22-19-28-20-10-19 0-5L8-7 14-4 22-4 15-1Q8 5-1 5-6 15-23 20L-12 5-31 11-22 5Z"/>
     <path fill="#fff1d2" d="M-12 1Q1 2 9-3L11 0Q1 6-12 1"/>
     <path fill="#df4824" d="M5-1 14-3 10 1Z"/>
    </g>
   </g>)}
 </g>;
});
const initial=()=>({head:{...start},vx:0,vy:0,tail:Array.from({length:11},(_,i)=>({x:start.x-7*i,y:start.y+40+7*i}))});

export function Flight({aim,quality,role,n,catchWind,reduced,racing,stopped}:{
 aim:Point;quality:number;role:number;n:number;catchWind:()=>void;reduced:boolean;racing:boolean;stopped:boolean
}){
 const body=useRef(initial()),rig=useRef<SVGGElement>(null),gustSign=useRef<SVGGElement>(null);
 const destination=useRef(aim);
 useEffect(()=>{destination.current=aim},[aim]);
 const still=reduced?aim:null;
 const target=wind(n,quality);

 const found=useRef(-1);
 useEffect(()=>{
  const b=body.current;
  const group=rig.current!,targetNode=gustSign.current!;
  const [shadow,string,trail,bows,kite]=Array.from(group.children);
  const knots=Array.from(bows.children);
  const moveNode=(p:Point,tilt:number)=>'translate('+p.x.toFixed(1)+' '+p.y.toFixed(1)+') rotate('+tilt.toFixed(1)+')';
  const t=wind(n,quality);
  if(stopped)return;
  let frame=0,previous=performance.now();
  function draw(now:number){
   const dt=clamp((now-previous)/16.67,.2,2);
   previous=now;
   const aim=destination.current;
   const move=aim!==start;
   const time=reduced?0:now/1000;
   const gust=reduced?0:Math.sin(time*2.7)*(9-quality*2);
   const x=clamp(aim.x,50,350)+gust;
   const y=clamp(aim.y,117-22*quality,198)+(reduced?0:Math.cos(time*3)*4);
   b.vx=(b.vx+(x-b.head.x)*.047*dt)*Math.pow(.72,dt);
   b.vy=(b.vy+(y-b.head.y)*.047*dt)*Math.pow(.72,dt);
   b.head.x=reduced?x:clamp(b.head.x+b.vx*dt,46,354);
   b.head.y=reduced?y:clamp(b.head.y+b.vy*dt,46,201);
   if(reduced)b.vx=b.vy=0;
   // Each bow follows the previous knot. Only the leading end is tied to the kite.
   const tilt=clamp(-b.vx*.9+gust-8,-28,20)*Math.PI/180;
   b.tail[0]={x:b.head.x-43*Math.sin(tilt),y:b.head.y+43*Math.cos(tilt)};
   for(let i=1;i<b.tail.length;i++){
    const p=b.tail[i-1],q=b.tail[i];
    const drag=reduced?0:Math.pow(.77,dt);
    const dx=(q.x-p.x)*drag+(-8+Math.sin(time*4-i*.62)*10)*(1-drag);
    const dy=(q.y-p.y)*drag+7*(1-drag);
    const f=11/Math.max(1,Math.hypot(dx,dy));
    q.x=p.x+dx*f;q.y=p.y+dy*f;
   }
   const {head,tail}=b;
   const sag=31-quality*7;
   const d='M263 268Q'+((head.x+263)/2-sag).toFixed(1)+' '+((head.y+268)/2+sag).toFixed(1)+' '+head.x.toFixed(1)+' '+head.y.toFixed(1);
   shadow.setAttribute('d',d);string.setAttribute('d',d);
   trail.setAttribute('points',tail.map(p=>p.x.toFixed(1)+','+p.y.toFixed(1)).join(' '));
   knots.forEach((bow,j)=>{
    const i=2*j+2,p=tail[i],q=tail[i-1];
    bow.setAttribute('transform',moveNode(p,Math.atan2(p.y-q.y,p.x-q.x)*180/Math.PI-90));
   });
   kite.setAttribute('transform',moveNode(head,tilt*180/Math.PI)+' scale(.84)');
   const sway=racing&&!reduced?Math.sin(time*3+n)*36:0;
   if(racing)targetNode.setAttribute('transform','translate('+(t.x+sway).toFixed(1)+' '+t.y+')');
   if(move&&found.current!==n&&Math.hypot(t.x+sway-head.x,t.y-head.y)<(racing?22:33)){
    found.current=n;sfx(n%3===2?'treasure':'hit');catchWind();
   }
   if(!reduced)frame=requestAnimationFrame(draw);
  }
  frame=requestAnimationFrame(draw);
  return ()=>cancelAnimationFrame(frame);
 },[still,n,quality,reduced,catchWind,racing,stopped]);
 const last=wind(Math.max(0,n-1),quality);
 return <>
  <g fill="none" stroke="#fcf1bf" strokeWidth="2" strokeLinecap="round" opacity=".8" className="fx-breeze">
   <path d="M-23 89Q47 67 90 91T179 91Q205 67 183 58 168 53 169 68M-21 99Q39 81 72 94T130 109"/>
   <path d="M430 144Q378 172 332 156T242 154Q223 161 236 173 246 178 251 167M428 156Q387 181 329 165"/>
  </g>
  {(n>=3||racing)&&<Flock/>}
  <g ref={gustSign} transform={`translate(${target.x} ${target.y})`}>
   <g className="fx-glint">
    <circle r="30" fill="#ffffae" opacity=".28"/><circle r="24" fill="#ffb02e" stroke="#fffcd7" strokeWidth="2" strokeDasharray="3 4"/>
    <g fill="none" stroke="#854023" strokeWidth="3" strokeLinecap="round"><path d="M-14-4H6a5 5 0 1 0-5-5M-10 3H10a5 5 0 1 1-5 5"/></g>
    <Spark x={18} y={-21}/><Spark x={-23} y={11} r={.7}/>
   </g>
  </g>
  {n>0&&<g key={n} transform={`translate(${last.x} ${last.y})`}>
   {Array.from({length:14},(_,i)=><g key={i} transform={`rotate(${i*26})`}><g className="fx-chip"><Spark x={0} y={-20} r={.72}/></g></g>)}
  </g>}
  <g ref={rig}>
   <path fill="none" stroke="#583924" strokeOpacity=".36" strokeWidth={3+quality*.35}/>
   <path fill="none" stroke="#fff5c8" strokeWidth={1.6+quality*.35}/>
   <polyline fill="none" stroke="#713626" strokeWidth="2.4"/>
   <g>{[0,1,2,3,4].map(i=><path key={i} d="M0 0-11-6-10 6 0 1 10 6 11-6Z" fill={i%2?'#dc3724':'#ffe376'} stroke="#813625"/>)}</g>
   <g><Kite role={role}/></g>
  </g>
 </>;
}
