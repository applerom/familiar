import {useEffect,useRef,useState} from 'react';
import {inLanguage as tr} from './reader-profile';
import {chapterHash,type Feed} from './feed';
import type {Language} from './i18n';
import type {Model,Row} from './tree/model';
import {chestAdd,sfx,useMute} from './play';
import {Run,Tram} from './wind';
import {Pocket,Winter} from './pocket';
import {Flax} from './flax';
import {lifetime,overlaps} from './tree/year';
import {episodes,getEpisode,treeLink,type Episode} from './episodes';
import {KiteSky,Vista} from './voyage-print';
import {atPlay} from './workshop-words';
import './workshop.css';

type Words=ReturnType<typeof atPlay>;
type Scene={t:Words;ep:Episode;role:number;l:Language;finish:()=>void};
type Cell=[number,number];
type Piece={part:number;turn:number;anchor:number};
const outlines:Cell[][]=[
 [[0,0],[1,0],[0,1],[1,1],[0,2],[1,2]],
 [[0,0],[0,1],[0,2],[1,2]],[[0,0],[0,1],[0,2],[-1,2]]
];
const linen=['#eeb86c','#93b8a5','#f1e0c3'];
function pattern(part:number,turn:number) {
 return outlines[part].map(([x,y])=>{
  for(let i=0;i<turn;i++) [x,y]=[-y,x];
  return {x,y};
 });
}
const holes=[[3,10,17],[2,9,15]];
function Tailor({role,t,finish}:Scene){
 const [laid,set]=useState<Piece[]>([]),[part,pick]=useState(0),[turn,rotate]=useState(0);
 const [blocked,mark]=useState(false);
 const used=new Map<number,number>();
 const cells=({part,turn,anchor}:Piece)=>pattern(part,turn).map(p=>({x:p.x+anchor%5,y:p.y+Math.floor(anchor/5)}));
 for(const piece of laid)for(const p of cells(piece))used.set(p.y*5+p.x,piece.part);
 function place(anchor:number){
  const piece={part,turn,anchor};
  if(cells(piece).some(({x,y})=>x<0||x>=5||y<0||y>=4||used.has(5*y+x)||holes[role].includes(5*y+x)))return mark(true);
  sfx('tick');set([...laid,piece]);mark(false);rotate(0);
  pick(outlines.findIndex((_,i)=>i!==part&&!laid.some(p=>p.part===i)));
 }
 function undo(){
  const p=laid.at(-1)!;set(laid.slice(0,-1));pick(p.part);rotate(p.turn);mark(false);
 }
 return <>
  <h2>{t.tailor}</h2><p>{t.chalk}</p>
  <div className="patterns">{outlines.map((_,i)=>{
   const shape=pattern(i,i===part?turn:0),xs=shape.map(p=>p.x),ys=shape.map(p=>p.y);
   return <button key={i} disabled={laid.some(p=>p.part===i)} aria-pressed={i===part}
    onClick={()=>{pick(i);rotate(0);mark(false)}}>
    <svg viewBox={[Math.min(...xs),Math.min(...ys),Math.max(...xs)-Math.min(...xs)+1,Math.max(...ys)-Math.min(...ys)+1].join(' ')} aria-hidden="true">
     {shape.map((p,j)=><rect key={j} x={p.x} y={p.y} width="1" height="1" fill={linen[i]} stroke="#463523" strokeWidth=".04"/>)}
     <circle cx=".5" cy=".5" r=".23" fill="#5b3120"/>
    </svg>{t.parts[i]}</button>
  })}</div>
  <div className="baize">{Array.from({length:20},(_,i)=>{
   const n=used.get(i),hole=holes[role].includes(i);
   return <button key={i} disabled={hole||n!==undefined||part===-1} data-patch={i}
    aria-label={String.fromCharCode(65+i%5)+(1+Math.floor(i/5))+(n===undefined?'':' '+t.parts[n])}
    style={{backgroundColor:n!==undefined?linen[n]:undefined}} onClick={()=>place(i)}>
     {hole?<i/>:n===undefined?'·':laid.find(p=>p.part===n)?.anchor===i?'●':''}</button>
  })}</div>
  <small role="status">{part===-1?t.fit:blocked?t.blocked:t.parts[part]+' · '+(laid.length+1)+' / 3'}</small>
  <div className="work-actions"><button disabled={!laid.length} onClick={undo}>↶ {t.undo}</button>
   {part===-1?<button className="work-primary" onClick={finish}>{t.cut} →</button>:
    <button className="work-primary" onClick={()=>{rotate((turn+1)%4);mark(false)}}>↻ {t.rotate}</button>}
  </div>
  {part!==-1&&<button className="ready-cut" onClick={finish}>{t.cutNow} →</button>}
 </>;
}

export default function Workshop({feed,step,language:l,model,labels}:{feed:Feed;step:number;language:Language;model:Model;labels:Row}){
 const chapter=feed.chapters[step],ep=getEpisode(chapter)!,sea=ep.kind==='crossing',field=ep.kind==='flax';
 const t=atPlay(l),back=chapterHash(feed.id,step);
 const [role,play]=useState(0),[page,go]=useState(0),[mute,toggle]=useMute();
 const current=ep.roles[role],next=episodes(feed).find(s=>s.i>step&&s.ep.hero===ep.hero);
 const ended=page===(field?2:3),scene={t,l,ep,role,finish:()=>go(page+1)};
 // A game date is not biographical evidence. Include the recorded starting
 // point if an isolated year would fade out the very person we played.
 const hero=model.info[ep.hero],life=hero&&lifetime(hero);
 const from=life?.birth&&life.birth<ep.year&&!overlaps(life,ep.year)?life.birth:undefined;
 const panel=useRef<HTMLDialogElement>(null);
 useEffect(()=>{
  const el=panel.current!;el.showModal();
  return ()=>el.close();
 },[]);
 useEffect(()=>{
  const el=panel.current!;el.scrollTop=0;
  const heading=el.querySelector('h2')||el.querySelector('section');
  heading?.setAttribute('tabindex','-1');heading?.focus({preventScroll:true});
  if(ended)chestAdd('game:'+feed.id+'/'+(chapter.id||tr(chapter.year,'')),{label:ep.title,feed:feed.id,kind:'game'});
 },[page]);
 return <dialog ref={panel} className={'workshop '+(sea?'ocean':field?'meadow':'sewing')} aria-label={tr(ep.title,l)}
  onCancel={e=>{e.preventDefault();location.hash=back}}>
  <article>
   <header><a href={back}>← {t.back}</a><span>{t.play} · {ep.year}</span>
    <div><button onClick={toggle} aria-pressed={mute} aria-label={mute?labels.playSound:labels.playMute}>
     <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
      <path d="M2 9h4l5-4v14l-5-4H2Z"/><path d={mute?'m15 9 6 6m0-6-6 6':'M15 8q4 4 0 8m3-11q7 7 0 14'}/>
     </svg>
    </button><button aria-label={labels.close} onClick={()=>location.hash=back}>×</button></div>
   </header>
   <div className="ticket" key={page}>
    {!page&&(field?<KiteSky/>:<Vista sea={sea}/>)}
    {ended&&(sea?<Vista sea/>:field?<KiteSky/>:<Winter role={role}/>)}
    <section>
     <div className="work-ribbon">
      <span>{!page?tr(feed.title,l):sea?tr(current.name,l):model.info[ep.hero]?.givenName}</span>
      <span>{ended?t.real:page?tr(ep.title,l):ep.year}</span>
     </div>
     {!page?<><h2>{tr(ep.title,l)}</h2>
      <p>{tr(ep.intro,l)}</p>
      <div className="work-roles">{ep.roles.map((r,i)=><button key={i} onClick={()=>{sfx('pick');play(i);go(1)}}>
       <strong>{tr(r.name,l)}</strong><small>{tr(r.to,l)}</small>
      </button>)}</div>
     </>:ended?<><h2>{sea?current.street:field?tr(ep.title,l):t.made+' · '+tr(current.name,l)}</h2>
       <p>{tr(ep.end,l)}</p>
       {next&&<a className="work-next" href={next.href}>{t.more} · {next.ep.year}<strong>{tr(next.ep.title,l)} →</strong></a>}
       <div className="work-actions">
        <a href={treeLink(model,ep.hero,ep.year,feed.id,step,from)}>{t.tree} · {from?from+'–':''}{ep.year}</a>
        <button onClick={()=>go(0)}>↶ {t.again}</button>
       </div>
      </>:field?<Flax {...scene}/>:sea?(page===1?<Run {...scene}/>:<Tram {...scene}/>):page===1?<Tailor {...scene}/>:<Pocket {...scene}/>}
    </section>
   </div>
  </article>
 </dialog>;
}
