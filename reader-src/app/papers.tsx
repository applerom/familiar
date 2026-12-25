'use client';
import {Upright} from './upright';
import {useEffect,useMemo,useRef,useState} from 'react';
import Lightbox,{type Sheet} from './tree/lightbox';
import Feedback from './tree/feedback';
import {kinNote} from './kinship-words';
import {peopleSections} from './search';
import {isPerson,lifeLabel,relationPhrase,translated,type Model,type Row} from './tree/model';
import type {Language} from './i18n';
import {inLanguage} from './reader-profile';
import {proseLinks} from './prose-links';
/** One paper of the family: its picture, its own page with the reading, and whose it is. */
export type Paper={id:string;ids:string[];title:string;preview?:string;titleFor?:Record<string,string>;year?:number;thumb?:string;full?:string;page?:string;reading?:string;people:string[];place?:string;sheet?:Sheet;photoOriginal?:string};
const PAPER_KINDS=new Set(['archive-record','home-paper','record','document','document-scan']);
const PICTURE=/[.](png|jpe?g|webp|gif)$/i,PAGE=/[.]html?($|[?#])/i,YEAR=/(?<!\d)(1[5-9]\d\d|20[0-2]\d)(?!\d)/;
const picture=(s?:Row):string=>s?.image||(PICTURE.test(s?.asset||'')?s!.asset:'');
/** A fact too weak for the card takes its source off the card and the papers alike. */
export function weakOnlySources(p:Row,from:number){const weak=(f:Row)=>typeof f.weight==='number'&&f.weight<from;
 const kept=new Set<string>([...(p.names||[]),...(p.events||[]),...(p.facts||[]).filter((f:Row)=>!weak(f))].flatMap((r:Row)=>[...(r.sources||[]),...(r.provenance||[])]));
 return new Set<string>((p.facts||[]).filter(weak).flatMap((f:Row)=>f.sources||[]).filter((sid:string)=>!kept.has(sid)))}
/** Everything the delivered graph shows as a paper, once each. Nothing is added to it and nothing withheld is asked for. */
export function collectPapers(data:Row,model:Model,language:Language,guest=false):Paper[]{
 const out=new Map<string,Paper>(),years=new Map<string,number>(),photos=new Set<string>();
 // Repeats of one sheet (an import, a card service, a later corpus record) are one paper: the engine names the showing source.
 const paperOf=(sid:string)=>{const p=data.sources[sid]?.paper;return p&&data.sources[p]?p:sid};
 const get=(sid:string)=>{const id=paperOf(sid),x=out.get(id)||out.set(id,{id,ids:[],title:'',people:[],sheet:data.markedSheets?.sources?.[id]}).get(id)!;
  if(!x.ids.includes(sid))x.ids.push(sid);return x};
 // of a joined sheet's titles the tile takes the one that says who and what, not where on the film: fewest locator words, then shortest
 const LOCATOR=/кадр|\bDGS\b|\bimage\b|\bframe\b|карточка корпуса|FamilySearch/gi,plain=(t:string)=>[(t.match(LOCATOR)||[]).length,t.length];
 const by=new Map<Paper,string>(),titled=(x:Paper,sid:string,title?:string)=>{if(!title)return;
  const [a,b]=plain(title),[c,d]=x.title?plain(x.title):[0,0];
  if(!x.title||by.get(x)!==sid&&(a<c||a===c&&b<d)){x.title=title;by.set(x,sid)}};
 // a person sees a joined sheet by the title of the source that is theirs
 const add=(x:Paper,pid:string,title?:string)=>{if(!x.people.includes(pid))x.people.push(pid);if(title)(x.titleFor||={})[pid]||=title};
 for(const p of Object.values<Row>(data.people||{}))for(const m of p.media||[])if(m.photo)photos.add(m.sourceSid||m.sid);
 const source=(sid:string,pid?:string)=>{const s=data.sources[sid];if(!s||photos.has(sid))return;const shot=picture(s);
  if(!shot&&!((PAPER_KINDS.has(s.kind)||s.paperPlace)&&s.asset))return;
  const x=get(sid);titled(x,sid,s.title);x.place||=s.paperPlace;x.preview||=translated(s.description,language);if(shot){x.thumb||=shot;x.full||=shot}if(s.asset&&s.asset!==shot)x.page||=s.asset;
  if(pid&&(!guest||s.named?.includes(pid)))add(x,pid,s.title)};
 const media=(m:Row,pid?:string)=>{if(!m.asset||m.photo||m.kind==='photo-restoration'||m.ours?.kind==='photo-restoration')return;
  const sid=m.sourceSid||m.sid||m.asset,s=data.sources[sid],x=get(sid);
  const raster=PICTURE.test(m.asset)?m.asset:undefined;
  titled(x,sid,m.title||s?.title);x.thumb||=picture(s)||raster;x.full||=(PICTURE.test(m.originalAsset||'')?m.originalAsset:raster)||x.thumb;x.reading||=translated(m.description,language)||undefined;
  if(s?.asset&&PAGE.test(s.asset))x.page||=s.asset;if(pid&&(!guest||s?.named?.includes(pid)))add(x,pid,m.title||s?.title)};
 for(const [pid,p] of Object.entries<Row>(data.people||{})){const info=model.info[pid];if(!isPerson(info))continue;
  for(const m of p.media||[])media(m,pid);
  for(const match of p.probableIdentities||[]){
   for(const m of match.card?.media||[])media(m);
   for(const sid of match.card?.papers||[])source(sid);
  }
  const dropped=weakOnlySources(p,.3);
  for(const sid of info.growth.documents)if(!dropped.has(sid))source(sid,pid);
  for(const r of [...(p.events||[]),...(p.facts||[])]){const y=Number((YEAR.exec(String(r.date||''))||[])[1]);
   if(y)for(const sid of [...(r.sources||[]),...(r.provenance||[])])years.set(sid,Math.min(years.get(sid)??9999,y))}}
 // A scanned record belongs to everybody it names, whatever cites it. `subjects` is the wider disclosure circle
 // (every chapter and citation around the paper); only `named` says whom the paper itself names.
 for(const [sid,s] of Object.entries<Row>(data.sources||{})){
  if(s.paperPlace)source(sid);
  if(s.kind!=='memory')for(const pid of s.named||[])
   if(isPerson(model.info[pid])&&!weakOnlySources(data.people[pid]||{},.3).has(sid))source(sid,pid);
 }
 for(const x of out.values()){
  const s=data.sources[x.id];
  // a joined sheet shows the showing source's own picture and page
  if(x.ids.length>1&&picture(s)){x.thumb=x.full=picture(s);if(s.asset&&PAGE.test(s.asset))x.page=s.asset}
  const dated=x.ids.map(sid=>years.get(sid)).filter((y):y is number=>!!y);
  x.year=Number((YEAR.exec(x.title)||[])[1])||(dated.length?Math.min(...dated):undefined);
  const [pair]=s?.photoAsset&&!x.sheet?model.portraitsFor(s.photoAsset,s.record,[],x.people):[];
  if(pair?.ours){x.thumb=pair.ours.asset;x.photoOriginal=pair.asset}
 }
 return [...out.values()].filter(x=>x.title||x.thumb).sort(byYear);
}
const byYear=(a:Paper,b:Paper)=>(a.year??9999)-(b.year??9999)||a.title.localeCompare(b.title);
/** A sheet one can see comes before a line one can only read. */
export const pictured=(list:Paper[])=>[...list.filter(x=>x.thumb),...list.filter(x=>!x.thumb)];
const decade=(y:number,labels:Row)=>String(labels.decade).replace('{n}',String(Math.floor(y/10)*10));
/** A paper lies on the table: whole, never cropped; one that has no picture shows its own title as a written line. */
/** One line cut from a register is a thread in a tile: show its sheet, or the beginning of the line large enough to see. */
const strip=(i:HTMLImageElement,paper:Paper)=>{const ratio=i.naturalWidth/i.naturalHeight;if(ratio<4)return;
 if(ratio>8&&paper.full&&paper.full!==i.getAttribute('src')){i.src=paper.full;return}
 i.classList.add('strip');i.style.height=Math.min(72,1000/ratio)+'px'};
export function PaperTile({paper,open,who}:{paper:Paper;open:()=>void;who?:string}){
 return <div className={'paper-tile'+(paper.thumb?'':' written')}>
  {/* eslint-disable-next-line @next/next/no-img-element */}
  <span className="paper-sheet">{paper.thumb?<img src={paper.thumb} alt="" loading="lazy" decoding="async" onLoad={paper.photoOriginal?undefined:e=>strip(e.currentTarget,paper)}/>:<span className="paper-excerpt">{proseLinks(paper.preview||paper.reading||paper.title)}</span>}</span>
  <button className="paper-open" onClick={open}><span className="paper-title">{(paper.ids.length>1&&who&&paper.titleFor?.[who])||paper.title}</span></button>
 </div>}
/** Who is nearest to the reader comes first. */
export function papersByPerson(papers:Paper[],model:Model,me:string){
 const from=me&&model.info[me]?me:model.homes[0];
 const near=(id:string)=>{if(id===from)return 0;const r=from?model.relation(from,id):null;return r?r.n1+r.n2+(r.spouseOf||r.viaSpouse!==undefined?1.5:0)+(r.kind==='collateral'?.5:0):99};
 const by=new Map<string,Paper[]>();for(const x of pictured(papers))for(const id of x.people)(by.get(id)||by.set(id,[]).get(id)!).push(x);
 const people=[...by].map(([id,list])=>({id,list,near:near(id)})).sort((a,b)=>a.near-b.near||(model.info[b.id].birth??0)-(model.info[a.id].birth??0)||model.info[a.id].short.localeCompare(model.info[b.id].short));
 const groups=peopleSections(model,people);
 return [...groups.family,...groups.papers];
}
/** "отец · 1895": who this is to the reader, then the years. */
const whoLine=(id:string,model:Model,me:string,labels:Row,language:Language)=>{const i=model.info[id],r=me&&me!==id&&model.info[me]?model.relation(me,id):null;
 return [r?relationPhrase(r,labels,language):'',lifeLabel(i,labels,language)].filter(Boolean).join(' · ')};
const FIRST=12,EACH=4;
export type PaperMode='people'|'places'|'time'|'photos';
/** «Show me the papers»: by person, place or time, with photographs beside them. */
export default function Papers({papers,model,me,labels,language,mode,setMode,of='',place='',placeNames,open,show,go,photos}:{papers:Paper[];model:Model;me:string;labels:Row;language:Language;mode:PaperMode;setMode:(m:PaperMode)=>void;of?:string;place?:string;placeNames?:Row;open:(id:string,list:string[])=>void;show:(of:string)=>void;go:(id:string,details?:boolean)=>void;photos?:React.ReactNode}){
 const [limit,setLimit]=useState(FIRST);
 const people=useMemo(()=>papersByPerson(papers,model,me),[papers,model,me]);
 const places=useMemo(()=>{const by=new Map<string,Paper[]>();for(const x of pictured(papers))if(x.place)(by.get(x.place)||by.set(x.place,[]).get(x.place)!).push(x);
  return [...by].sort(([a],[b])=>a.localeCompare(b,language))},[papers,language]);
 const eras=useMemo(()=>{const by=new Map<string,Paper[]>();for(const x of papers){const k=x.year?decade(x.year,labels):labels.papersNoYear;(by.get(k)||by.set(k,[]).get(k)!).push(x)}return [...by]},[papers,labels.languageCode]);
 const who=(id:string)=>whoLine(id,model,me,labels,language);
 const grid=(list:Paper[],all=list,person?:string)=><div className="paper-grid">{list.map(x=><PaperTile key={x.id} paper={x} who={person} open={()=>open(x.id,all.map(y=>y.id))}/>)}</div>;
 const personPapers=({id,list}:typeof people[number])=><section className="paper-person" key={id}>
  <button className="paper-who" onClick={()=>go(id,true)}><strong>{model.info[id].short}</strong>{who(id)&&<small>{who(id)}</small>}</button>
  {grid(list.slice(0,EACH),list,id)}
  {list.length>EACH&&<button className="wide-btn" onClick={()=>show(id)}>{labels.papersAll}: {list.length}</button>}
 </section>;
 const own=of&&model.info[of]?pictured(papers.filter(x=>x.people.includes(of))):[];
 if(own.length)return <section className="page papers"><h1>{model.info[of].short}</h1>{who(of)&&<p className="lead">{who(of)}</p>}{grid(own,own,of)}
   <button className="wide-btn" onClick={()=>show('')}>{labels.papersEveryone}</button></section>;
 const placeName=(key:string)=>inLanguage(placeNames?.[key],language)||key;
 const atPlace=places.find(([name])=>name===place)?.[1];
 if(atPlace)return <section className="page papers"><h1>{placeName(place)}</h1>{grid(atPlace)}
   <a className="wide-btn" href="#view=papers&place=">{labels.papersByPlace}</a></section>;
 const modes=[...(people.length?[['people',labels.papersByPeople]]:[]),...(places.length?[['places',labels.papersByPlace]]:[]),
   ...(papers.length?[['time',labels.papersByTime]]:[]),...(photos?[['photos',labels.photos]]:[])] as [PaperMode,string][];
 const shown=modes.some(([k])=>k===mode)?mode:modes[0]?.[0];
 const visiblePeople=peopleSections(model,people.slice(0,limit));
 return <section className="page papers"><h1>{labels.papers}</h1>
  {modes.length>1&&<div className="paper-modes" role="group" aria-label={labels.papers}>{modes.map(([k,l])=><button key={k} aria-pressed={shown===k} className={shown===k?'on':''} onClick={()=>setMode(k)}>{l}</button>)}</div>}
  {shown==='people'&&<>{visiblePeople.family.map(personPapers)}
   {visiblePeople.papers.length>0&&<><h2 className="people-from-papers">{labels.peopleFromPapers}</h2>{visiblePeople.papers.map(personPapers)}</>}
   {people.length>limit&&<button className="wide-btn" onClick={()=>setLimit(limit+FIRST)}>{labels.papersMore}</button>}</>}
  {shown==='places'&&places.map(([name,list])=><section className="paper-era" key={name}><h2>{placeName(name)}</h2>{grid(list)}</section>)}
  {shown==='time'&&eras.map(([k,list])=><section className="paper-era" key={k}><h2>{k}</h2>{grid(list,papers)}</section>)}
  {shown==='photos'&&photos}
 </section>
}
/** One paper, large: the picture, whose it is and what it says. Closing it uncovers exactly what was underneath. */
export function PaperView({paper,list,step,onClose,go,model,me,labels,language}:{paper:Paper;list:Paper[];step:(id:string)=>void;onClose:()=>void;go:(id:string,details?:boolean)=>void;model:Model;me:string;labels:Row;language:Language}){
 const [showSheet,setShowSheet]=useState(true);const [page,setPage]=useState({reading:'',credit:''});const [zoom,setZoom]=useState<number|null>(null);const body=useRef<HTMLDivElement>(null);
 const removal=useRef<HTMLDivElement>(null);
 useEffect(()=>{
  const bind=()=>{(window as any).familiarPaperRemoval?.(removal.current)};
  bind();document.addEventListener('familiar-desk-ready',bind);
  return ()=>document.removeEventListener('familiar-desk-ready',bind);
 },[paper.id,language,showSheet]);
 const at=list.findIndex(x=>x.id===paper.id),prev=at>0?list[at-1]:null,next=at>=0&&at<list.length-1?list[at+1]:null;
 // The paper's own page carries its reading in the reader's language; the same text is shown here.
 useEffect(()=>{setPage({reading:'',credit:''});setZoom(null);body.current?.scrollTo({top:0});if(paper.sheet&&showSheet||!paper.page||!PAGE.test(paper.page))return;let live=true;
  fetch(paper.page).then(r=>r.ok?r.text():'').then(text=>{
   if(!live||!text)return;
   const doc=new DOMParser().parseFromString(text,'text/html');
   const reading=doc.querySelector('.document-reading'),credit=doc.querySelector('.document-credit');
   for(const node of [reading,credit])node?.querySelectorAll('script,style,iframe,object,link').forEach(x=>x.remove());
   if(reading){
    const lines=document.createTreeWalker(reading,NodeFilter.SHOW_TEXT);
    for(let t=lines.nextNode();t;t=lines.nextNode())t.textContent=(t.textContent||'').replace(/\s*\|\s*/g,'\n');
   }
   setPage({reading:reading?.innerHTML||'',credit:credit?.innerHTML||''});
  }).catch(()=>{});
  return()=>{live=false}},[paper.id,paper.page,paper.sheet,showSheet]);
 useEffect(()=>{const key=(e:KeyboardEvent)=>{if(paper.sheet&&showSheet||zoom!==null||e.target instanceof HTMLElement&&e.target.closest('input,textarea,select'))return;
  const take=()=>{e.preventDefault();e.stopImmediatePropagation()};
  if(e.key==='Escape'){take();onClose()}else if(e.key==='ArrowRight'){take();if(next)step(next.id)}else if(e.key==='ArrowLeft'){take();if(prev)step(prev.id)}};
  addEventListener('keydown',key,true);return()=>removeEventListener('keydown',key,true)});
 const pictures=paper.photoOriginal?[{src:paper.photoOriginal,label:''}]:[...(paper.thumb?[{src:paper.thumb,label:''}]:[]),...(paper.full&&paper.full!==paper.thumb?[{src:paper.full,label:labels.fullPage}]:[])];
 const docs=pictures.map((x,k)=>({sid:paper.id+':'+k,title:paper.title,asset:x.src,photo:false}));
 if(paper.sheet&&showSheet){
  const {asset,box,read}=paper.sheet;
  const doc={sid:paper.id,title:paper.title,asset,mark:box,photo:false,reading:read||paper.reading,
   href:paper.page};
  return <Lightbox docs={[doc]} index={0} setIndex={()=>{}} onClose={onClose} labels={labels} onDetails={()=>setShowSheet(false)}/>;
 }
 const {reading,credit}=page;
 const people=peopleSections(model,paper.people.map(id=>({id})));
 const named=({id}:{id:string})=>{
  const i=model.info[id];if(!isPerson(i))return null;
  const r=me&&me!==id&&model.info[me]?model.relation(me,id):null,line=[r?relationPhrase(r,labels,language):'',r?kinNote(r,language):''].filter(Boolean).join(': ')||lifeLabel(i,labels,language);
  return <button className="chip" key={id} onClick={()=>go(id,true)}><b>{i.short}</b>{line&&<small>{line}</small>}</button>;
 };
 return <div className="paper-view" role="dialog" aria-modal="true" aria-label={paper.title}>
  <div className="paper-bar"><button className="paper-back" onClick={onClose}>← {labels.back}</button>{list.length>1&&at>=0&&<span>{at+1} / {list.length}</span>}</div>
  <div ref={body} className="paper-body"><div className="paper-column">
   {paper.sheet&&<button className="wide-btn" onClick={()=>setShowSheet(true)}>{labels.fullPage}</button>}
   {pictures.map((x,k)=><figure key={x.src} className="paper-large">{x.label&&<figcaption>{x.label}</figcaption>}
    {/* eslint-disable-next-line @next/next/no-img-element */}
    <button onClick={()=>setZoom(k)} aria-label={labels.paperZoom}><Upright src={x.src} alt={paper.title}/></button></figure>)}
   <h2>{paper.title}</h2>
   {paper.people.length>0&&<div className="paper-whose"><h3>{labels.paperWhose}</h3>
    {people.family.length>0&&<div className="chips">{people.family.map(named)}</div>}
    {people.papers.length>0&&<><h4 className="people-from-papers">{labels.peopleFromPapers}</h4><div className="chips">{people.papers.map(named)}</div></>}
   </div>}
   {reading?<div className="paper-reading"><h3>{labels.paperReading}</h3><div className="document-reading" dangerouslySetInnerHTML={{__html:reading}}/></div>
    :paper.reading?<div className="paper-reading"><h3>{labels.paperReading}</h3><div className="document-reading"><p>{paper.reading}</p></div></div>:null}
   {credit&&<p className="document-credit" dangerouslySetInnerHTML={{__html:credit}}/>}
   {!pictures.length&&paper.page&&!PAGE.test(paper.page)&&<a className="wide-btn" href={paper.page}>{labels.feedOpenDoc}</a>}
   <div className="paper-remark"><Feedback language={language} finding={paper.title}/></div>
   <div ref={removal} className="paper-remark" data-paper-removal={paper.id} data-language={language}/>
   {list.length>1&&at>=0&&<div className="paper-turn"><button disabled={!prev} onClick={()=>prev&&step(prev.id)}>‹ {labels.paperPrev}</button><button disabled={!next} onClick={()=>next&&step(next.id)}>{labels.paperNext} ›</button></div>}
  </div></div>
  {zoom!==null&&<Lightbox docs={docs} index={zoom} setIndex={setZoom} onClose={()=>setZoom(null)} labels={labels}/>}
 </div>
}
