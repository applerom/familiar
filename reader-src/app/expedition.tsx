import {useEffect,useLayoutEffect,useMemo,useRef,useState} from 'react';
import {inLanguage as tr,readerStorage} from './reader-profile';
import {chapterHash,type Feed} from './feed';
import type {Language} from './i18n';
import type {Model,Row} from './tree/model';
import {chestAdd,sfx,useMute} from './play';
import {getEpisode,treeLink} from './episodes';
import {act,actions,arrive,canFinish,dawn,delay,enabled,fare,grove,names,roads,route,sleep,status,stepWolf,tree,visible,type Act,type Run,type Site} from './valley-game';
import {atlas} from './valley-map';
import {spot} from './valley-land';
import {Lens} from './valley-gl';
import {words} from './valley-words';
import './expedition.css';

const glyph={
 coin:'M12 2a10 10 0 1 0 .01 0M12 5a7 7 0 1 0 .01 0M11 8h2v8h-2z',
 bread:'M3 19C-4 12 13-2 20 5c7 7-10 21-17 14ZM6 9l2 4m3-8l2 4m3-6 2 4',
 moon:'M19 18A10 10 0 0 1 8 3a10 10 0 1 0 11 15ZM17 3v6m-3-3h6',
 sun:'M12 6a6 6 0 1 0 .01 0M12 1v2m0 18v2M1 12h2m18 0h2M4 4l2 2m12 12 2 2M4 20l2-2M18 6l2-2',
 spoon:'M11 10C4 7 10 1 12 1s8 6 1 9l.5 11a1.5 1.5 0 0 1-3 0Z',
 shoe:'M4 21Q-2 2 12 2t8 19h-5Q21 7 12 7T9 21Z',
 beads:'M3 4a9 15 0 0 0 18 0M12 17a3 3 0 1 0 .1 0M4 13l1.5 2m13 0 1.5-2',
 sound:'M3 9h4l5-4v14l-5-4H3ZM16 8q4 4 0 8m3-11q7 7 0 14',
 mute:'M3 9h4l5-4v14l-5-4H3Zm13 0 6 6m0-6-6 6',
 center:'M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6M12 7l4 5-4 5-4-5Z',
 flag:'M5 22V2l16 5-16 5',fir:'M12 1 4 14h3l-4 5h18l-4-5h3ZM12 19v4',
 wolf:'M2 3l7 4h6l7-4-2 12-8 7-8-7ZM5 11l4 2m10-2-4 2m-5 4h4',
 rider:'M6 22h12l-1-4-2-3-1-6 4 3 3-3-7-7-1 2C5 6 4 13 4 17h3Z'
};
function Icon({id}:{id:keyof typeof glyph}){return <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><path d={glyph[id]}/></svg>}
function Face({n}:{n:number}){return <span className="vale-face" aria-hidden="true" style={{backgroundPosition:(n%3)*50+'% '+Math.floor(n/3)*100+'%'}}/>}
type Lex=Record<string,string>;
function Wolf({t,run,back,pass,fail}:{t:Lex;run:Run;back:()=>void;pass:()=>void;fail:()=>void}){
 const [board,move]=useState(grove),[count,inc]=useState(0);
 function walk(d:number){
  const next=stepWolf(board,d,run.hard);
  if(next===board)return;
  if(!next){sfx('low');move(grove);inc(0);fail();return}
  if(next.player===2){pass();return}
  sfx('snap');inc(n=>n+1);move(next);
 }
 useLayoutEffect(()=>{
  const key=(e:KeyboardEvent)=>{
   const d=({ArrowUp:-5,ArrowDown:5,ArrowLeft:-1,ArrowRight:1} as LexDir)[e.key];
   if(d){e.preventDefault();walk(d)}
  };
  window.addEventListener('keydown',key);return ()=>window.removeEventListener('keydown',key);
 });
 return <div className="vale-sheet wolf-sheet"><h2>{t.wood}</h2><p>{t.wolf}</p>
  <div className="vale-grove">{Array.from({length:25},(_,i)=>{
   const d=i-board.player,open=[-1,1,-5,5].includes(d)&&stepWolf(board,d,run.hard)!==board;
   return <button key={i} disabled={!open} className={i===2?'exit':''} aria-label={String.fromCharCode(65+i%5)+(5-Math.floor(i/5))} onClick={()=>walk(d)}>
    {i===2&&<Icon id="flag"/>}
    {tree(i,run.hard)?<Icon id="fir"/>:i===board.wolf?<Icon id="wolf"/>:i===board.player?<Icon id="rider"/>:open?({1:'→','-1':'←',5:'↓','-5':'↑'} as Record<number,string>)[d]:null}
   </button>
  })}</div>
  <small>{run.scares?t.scare:t.move+' · '+count}</small>
  <div className="vale-row"><button onClick={()=>{move(grove);inc(0)}}>↺ {t.again}</button><button onClick={back}>{t.out}</button></div>
 </div>;
}
type LexDir=Record<string,number>;
type Save={s:Run;mornings:Run[]};
function restore(key:string):Save|undefined{
 try{
  const a=JSON.parse(readerStorage.getItem(key)||'null');
  if(a&&Array.isArray(a.mornings)&&a.mornings.length&&a.mornings.length<=4&&names.includes(a.s?.at)
      &&Array.isArray(a.s.seen)&&Array.isArray(a.s.jobs)&&a.s.day>=0&&a.s.day<=3)return a;
 }catch{}
}
function Chart({s,pin,t,choose}:{s:Run;pin:Site;t:Lex;choose:(id:Site)=>void}){
 const cam=new Lens();cam.w=250;cam.h=168;
 const xy=(k:Site)=>cam.xy(spot(k));
 return <svg className="vale-chart" viewBox="0 4 250 160" preserveAspectRatio="xMidYMid meet">
   <path fill="#cda568" d="M0 0h250v168H0z"/>
   <path fill="#96794e" opacity=".53" d="M0 140Q24 103 58 125T128 150L160 128 164 180H0M0 57L31 28 62 0H0M250 6Q188 5 205 39L251 55M251 104Q213 98 181 163H254"/>
   {[[10,38],[42,10],[51,132],[139,58],[71,57],[218,128],[11,115],[223,16]].map(([x,y])=><g key={x} transform={'translate('+x+' '+y+')'} fill="#4a5739">
    <path d="M0 6 3-4 6 6M5 9 10-6 15 9M12 5 15-3 19 5"/>
   </g>)}
   <path d="M20 91 28 73 36 91 28 85Z" fill="#573923"/><path d="M20 91 28 107 36 91 28 97Z" fill="#a5844e"/>
  <path d="M167 -10Q174 10 186 39T171 91Q157 110 195 157L177 185" stroke="#497b85" strokeWidth="11" fill="none"/>
  {roads.filter(([a,b])=>visible(s,a)&&visible(s,b)).map(([a,b])=><path key={a+b} d={'M'+xy(a)+'L'+xy(b)} fill="none" stroke="#755031" strokeWidth="2" strokeDasharray="3 1"/>)}
  <path d={'M'+route(s,pin).map(xy).join('L')} fill="none" stroke="#a42f1b" strokeWidth="3"/>
   {names.filter(k=>visible(s,k)).map(id=>{
    const [x,y]=xy(id);
    return <g key={id} transform={'translate('+x+' '+y+')'} onClick={()=>choose(id)}>
     <title>{t[id]}</title><circle r="13" fill="transparent"/>
     <circle r={id===pin?7:4.5} strokeWidth="2" stroke="#472b19" fill={id===pin?'#fff277':s.seen.includes(id)?'#e0cc8d':'#4a2f1e'}/>
     {id===s.at&&<path d="M0 1v-21l14 5-14 6" stroke="#622313" fill="#bf3123" strokeWidth="2"/>}
    </g>
   })}
 </svg>;
}
export default function Expedition({feed,step,language:l,model,labels}:{feed:Feed;step:number;language:Language;model:Model;labels:Row}){
 const c=feed.chapters[step],ep=getEpisode(c)!,key='expedition-1:'+feed.id+'/'+step,back=chapterHash(feed.id,step);
 const saved=useMemo(()=>restore(key),[key]),t=useMemo(()=>words(l),[l]);
 const str=(id:string)=>tr(ep.lines?.[id],l);
 const [s,set]=useState<Run>(saved?.s||dawn()),[mornings,keep]=useState(saved?.mornings||[s]);
 const [selected,pick]=useState<Site>(s.at),[moving,ride]=useState<Site>(),[page,show]=useState<'start'|'help'|'wolf'|'map'|'restart'>(saved?'map':'start');
 const [mute,toggle]=useMute(),[plain,flat]=useState(false),[note,say]=useState('');
 const panel=useRef<HTMLDialogElement>(null),canvas=useRef<HTMLCanvasElement>(null),tags=useRef<HTMLDivElement>(null);
 const view=useRef<ReturnType<typeof atlas>>(undefined);
 const result=status(s),intro=page==='start',end=!intro&&!!result,won=result==='won',days=t.days.split(','),at=s.at;
 const routeTo=route(s,selected),next=routeTo[1],cost=next?fare(s,next):0,here=selected===at;
 const pledge=s.ending==='sea',missed=delay(s),cross=at==='raft'&&!missed&&!s.ending;
 const modal=page!=='map'||end||cross;
 const quest=s.ending?t.walk:missed?t.last:s.secret?t.track:s.beads?t.goHome:s.seen.includes('fair')?t.clue:t.quest;
 const face=at==='raft'||s.ending?2:at==='house'?1:at==='mill'?3:at==='hall'?4:at==='ferry'?5:0;
 const line=at==='house'?str(s.boat?'truth':'house'):at==='fair'||at==='mill'?str(at):at==='kiln'&&s.secret?str('name'):
  at==='ferry'&&s.paid?t.free:at==='wood'?s.trail?t.safe:t.wolf:t[at+'Text'];
 const story=s.ending?(at==='ferry'&&s.day===3&&!pledge?t.found:pledge?(s.boat&&at==='raft'?t.boat:t.foot):t.oath):missed?t.last:line;
 function choose(id:Site){if(!modal&&!moving){pick(id);say('');sfx('pick')}}
 function apply(run:Run){set(run);say('');pick(run.at)}
 function arrived(){
  if(!moving)return;
  const n=arrive(s,moving);apply(n);ride(undefined);
  sfx(status(n)==='won'?'done':n.secret&&!s.secret?'treasure':n.at==='chapel'?'bell':'pick');
 }
 const props={run:s,to:selected,travel:moving,arrived},chooseNow=useRef(choose);chooseNow.current=choose;
 useEffect(()=>{
  const el=panel.current!;el.showModal();
  const map=atlas(canvas.current!,tags.current!,props,id=>chooseNow.current(id),()=>flat(true));
  view.current=map;return ()=>{map.free();el.close()};
 },[]);
 useEffect(()=>{view.current?.update(props)},[s,selected,moving]);
 useEffect(()=>{
  if(!intro){
   try{readerStorage.setItem(key,JSON.stringify({s,mornings}))}catch{}
   if(won)chestAdd('game:'+feed.id+'/'+(c.id||tr(c.year,'')),{label:ep.title,feed:feed.id,kind:'game'});
  }
 },[s,page,mornings]);
 useEffect(()=>{
  const box=panel.current!.querySelector<HTMLElement>('.vale-sheet,.vale-scene');
  if(box){box.scrollTop=0;box.querySelector<HTMLElement>('h2,h3')?.focus({preventScroll:true})}
 },[page,at,result,s.ending]);
 function begin(hard:boolean){
  const a=dawn(hard);apply(a);keep([a]);show('map');view.current?.fit();sfx('autumn');
 }
 function redo(){
  const all=[...mornings];
  while(all.length>1&&!canFinish(all[all.length-1]))all.pop();
  keep(all);apply(all[all.length-1]);show('map');view.current?.fit();
 }
 function rest(){
  if(moving||s.day===3)return;
  const n=sleep(s);apply(n);keep([...mornings,n]);sfx('bell');
 }
 function action(a:Act){
  if(a==='trail'){show('wolf');return}
  const n=act(s,a);apply(n);
  if(a==='work')say(t.paid+'  +2');
  if(a==='shoe')say(t.shoe+'  +1');
  if(a==='loaf')say(t.bread+'  +1');
  sfx(a==='sea'||a==='home'?'horn':'hit');
 }
 function depart(){
  if(!next||!s.left||cost>s.coin||moving)return;
  if(at==='wood'&&next==='raft'&&!s.trail){show('wolf');return}
  sfx(at==='raft'&&next==='house'?'oars':pledge?'steps':'trot');ride(next);
 }
 function miss(){
  const left=s.left-(s.scares?1:0);
  set({...s,scares:s.scares+1,left:Math.max(0,left)});
  if(left<=0)show('map');
 }
 const moves=actions(s);
 function close(){
  if(page==='help'||page==='wolf'||page==='restart')show('map');
  else if(!here&&!moving)pick(at);
  else location.hash=back;
 }
 const name=tr(ep.title,l);
 return <dialog ref={panel} className="expedition" aria-label={name} onCancel={e=>{e.preventDefault();close()}}>
  <div className="vale-world">
   <div className="vale-map" data-plain={plain||undefined}>
    <canvas ref={canvas} aria-label={t.all}/>
    <div ref={tags} className="vale-tags" inert={modal||!!moving}>
     {names.map(id=><button key={id} data-site={id} hidden={!visible(s,id)||intro} data-now={id===at||undefined}
      className={id===selected?'target':s.seen.includes(id)?'visited':''} onClick={()=>choose(id)}>
      {id===at?'◆ ':''}{t[id]}{id===selected&&!here?' · '+(routeTo.length-1):''}</button>)}
    </div>
    {!plain&&!intro&&<div className="vale-tools" inert={modal}>
     <button onClick={()=>view.current?.rotate(-1)}>↶</button>
     <button onClick={()=>view.current?.zoom(.8)}>−</button>
     <button title={t.all} aria-label={t.all} onClick={()=>view.current?.fit()}><Icon id="center"/></button>
     <button onClick={()=>view.current?.zoom(1.25)}>+</button>
     <button onClick={()=>view.current?.rotate(1)}>↷</button>
    </div>}
   </div>
   <div className="vale-top">
    <a href={back} aria-label={labels.close}>‹ <span>{name}</span></a>
    {!intro&&<><strong><Icon id="sun"/>{days[won?4:s.day]}</strong>
    <div className="vale-stock"><span title={t.bread}><Icon id="bread"/>{s.bread}</span>
     <span title={t.coin}><Icon id="coin"/>{s.coin}</span>
     {s.shoe&&!pledge&&<span title={t.shoe}><Icon id="shoe"/></span>}
     {s.beads&&<span title={t.buy}><Icon id="beads"/></span>}</div></>}
    <div>
     <button aria-pressed={mute} aria-label={mute?labels.playSound:labels.playMute} onClick={toggle}><Icon id={mute?'mute':'sound'}/></button>
     {!modal&&<button disabled={!!moving} title={t.rules} onClick={()=>show('help')}>?</button>}
     <a aria-label={labels.close} href={back}>×</a>
    </div>
   </div>
   {!intro&&<aside className="vale-side" inert={modal}>
    <div className="vale-lead">
     <button title={str('hero')} aria-label={str('hero')} onClick={()=>{choose(at);if(!plain)view.current?.focus(at)}}><Face n={0}/></button>
     <div><small>{str('place')} ✦ {ep.year}</small><b>{str('hero')}</b>
      <span>{t.turn} <span className="vale-pips">{Array.from({length:s.limit},(_,i)=><i key={i} className={i<s.left?'on':''}/>)}</span>{s.left}/{s.limit}</span>
     </div>
    </div>
    <div className="vale-goal"><Icon id="spoon"/>{quest}</div>
    <div className="vale-scene" aria-live="polite">
     <div className="vale-person">{here&&face!==0&&<Face n={face}/>}<div><small>{here?face===1?str('wife'):face===2?str('sister'):days[s.day]:t.turn+' · '+(routeTo.length-1)}</small><h3 tabIndex={-1}>{t[selected]}</h3></div></div>
     {here?<><p>{story}</p>
      {note&&<small>✦ {note}</small>}
      {moves.filter(a=>a!=='sea'&&a!=='home').map(a=><button key={a} className="vale-task" data-act={a}
       disabled={!!moving||!enabled(s,a)} onClick={()=>action(a)}>
       {a==='work'?t[at+'Job']:t[a]}{a!=='trail'&&<span>{a==='work'?'−1 '+t.move.toLowerCase()+'  ·  +2':a==='buy'?'−4':a==='loaf'?'−1':'−2'} <Icon id="coin"/></span>}
      </button>)}
      <div className="vale-roads">{names.filter(id=>route(s,id).length===2).map(id=><button key={id} onClick={()=>choose(id)} disabled={!!moving}>↗ {t[id]}</button>)}</div>
     </>:<>
      <p className="vale-route">{routeTo.map(k=>t[k]).join(' → ')}</p>
      {next&&<><small>{t.next}</small><button className="vale-main" data-act="go" disabled={!s.left||!!moving||s.coin<cost} onClick={depart}>
       {moving?'⋯':cost>s.coin?t.noCoin:at==='raft'&&next==='house'?t.row:
       (pledge?t.leave:t.go)+' → '+t[next]} {cost>0&&<span> −1 <Icon id="coin"/></span>}
      </button></>}
      <button className="vale-back" disabled={!!moving} onClick={()=>pick(at)}>← {t[at]}</button></>}
    </div>
    {!plain&&<div className="vale-atlas"><Chart s={s} t={t} pin={selected} choose={id=>{if(!moving){choose(id);view.current?.focus(id)}}}/></div>}
    {s.day<3&&<div className="vale-rest">
     <button onClick={rest} disabled={!!moving} data-act="sleep" className={s.left?'':'shine'}>
      <Icon id="moon"/> {s.left?t.night:t.dusk}
      <span>{at==='house'?'↻ 2':s.bread?'−1':'−2'}{(at==='house'||!!s.bread)&&<Icon id="bread"/>}</span>
     </button>
     {!s.bread&&at!=='house'&&<small>{t.bare}</small>}
    </div>}
   </aside>}
   {modal&&<div className={'vale-shade'+(intro?' opening':'')}>
    {page==='wolf'&&!end?<Wolf run={s} t={t} back={()=>show('map')} pass={()=>{show('map');apply(act(s,'trail'));sfx('treasure')}} fail={miss}/>:
     <div className={'vale-sheet'+(intro||end||cross?' painted':'')}>
     {(intro||end||cross)&&<Face n={intro?0:won||cross?2:1}/>}
     <section>
      {intro?<><small>{str('place')}　✦　{ep.year}</small>
       <h2 tabIndex={-1}>{name}</h2><p>{tr(ep.intro,l)}</p>
       <button className="vale-main" data-act="start" onClick={()=>begin(false)}>{t.start}　→</button>
       <button className="vale-hard" data-act="hard" onClick={()=>begin(true)}>{t.second}<small>{t.tough}</small></button>
      </>:end?<><small>{days[won?4:s.day]}　✦　{ep.year}</small>
       <h2 tabIndex={-1}>{won?t[s.ending+'End']:t.missed}</h2>
       <p>{won?str(s.ending)+(s.beads?' '+str(pledge?'amber':'neck'):''):t.miss}</p>
       {won?<><small>{tr(ep.end,l)}</small><a className="vale-main" href={treeLink(model,ep.hero,ep.year,feed.id,step)}>{t.tree}　→</a></>:
        <button className="vale-main" data-act="retry" onClick={redo}>↶ {t.retry}</button>}
       <button className="vale-back" onClick={()=>show('start')}>↻ {t.again}</button>
      </>:cross?<><small>{t.raft}　✦　{days[s.day]}</small><h2 tabIndex={-1}>{str('sister')}</h2>
       <p>{str('raft')} {str(s.beads?'repaid':'debt')}<br/><br/>{str('choice')}</p>
       <button className="vale-main" data-act="sea" onClick={()=>action('sea')}>{t.sea}</button>
       <small>{t.foot} {s.boat?t.boat:s.trail?t.short+' · 2':t.long+' · 5'}</small>
       <button className="vale-task" data-act="home" onClick={()=>action('home')}>{t.home}</button>
       <small>{t.ride}</small>
      </>:page==='restart'?<><h2>{t.again}?</h2><div className="vale-row"><button onClick={()=>show('map')}>{t.more}</button><button onClick={()=>show('start')}>{t.again}</button></div></>:
      <><h2 tabIndex={-1}>{t.rules}</h2><p>{t.help}</p><p>{t.food}</p>{!plain&&<p>{t.camera}</p>}
       <button className="vale-main" onClick={()=>show('map')}>{t.more}</button>
       <button className="vale-back" onClick={()=>show('restart')}>↻ {t.again}</button>
      </>}
     </section>
    </div>}
   </div>}
  </div>
 </dialog>;
}
