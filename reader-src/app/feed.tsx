'use client';
import {locales,localWords} from './languages';
import {Upright} from './upright';
import {readerStorage,profile,inLanguage} from './reader-profile';
import {Fragment,useEffect,useRef,useState,type CSSProperties,type ReactNode,type SyntheticEvent} from 'react';
import {createPortal} from 'react-dom';
import {isPerson,lifeLabel,relationPhrase,type Slot,type Model,type Relation,type Row} from './tree/model';
import {kinNote} from './kinship-words';
import {kinshipTerm} from './tree/kinship';
import Feedback from './tree/feedback';
import {plural,type Language} from './i18n';
import LanguagePicker from './language-picker';
import Lightbox,{markedReading,type Doc,type Sheet} from './tree/lightbox';
import {ChestChip,GameCard,PlayFeed,SpotFrame,type Offer,type Pano} from './play';
import {AssemblyCard,type Assembly} from './assembly';
import {KeepsakeFigure,type Keepsake} from './keepsake';
import {chapterHash,ChapterTime,EpisodeList,getEpisode,type Episode} from './episodes';
export {chapterHash};
import {FilmPlayer,type FeedFilm} from './feed-film';
import {clanSigns} from './tree/clan-sign';
import {proseLinks} from './prose-links';
/** A historical feed: a chain of short chapters, each with a year, a period picture, a child-first text and optional details,
 *  a person of the tree, a document crop and links to archival films. Editorial content from `family-edition.json` (`feeds`). */
/** `kind` tells the reader how to frame the chapter: `version` — a scene restored without a document (no label is shown: SCENE-2, 3.11.2026); `truth` — what the documents
 *  really say; `visit` — places one can see today (with `places`); `famous` — a hook onto something well known; `fork` — two versions side by side
 *  (`variants`); `surname` — the origin of a family name. A plain chapter has no kind. */
export type ChapterKind='version'|'truth'|'visit'|'famous'|'fork'|'surname';
/** `kind:'ours'` marks a drawing made for the feed ("наша версия": our people, or the paper the text speaks of, drawn after a real one) — never
 *  a document or a portrait. `ours` pairs a real period picture with such a drawing: the page opens on the drawing and the reader switches
 *  «Наша версия» / «Как было». No badge on the picture (the author, 31.10.2026: it distracts from the story); the credit says it under «Подробнее». */
type RestorationRecipe={version:number;model:string;date:string;prompt:string;invented:string[];comparison:Record<string,number>;original_asset:string;crop?:number[];original_sha256:string;sha256:string};
type Size={width?:number;height?:number};
type RestorationVersion=Size&{id:string;label?:Row;asset:string;caption:Row;disclosure:Row;recipe:RestorationRecipe};
export type Picture=Size&{asset:string;treeIcon?:string;id?:string;caption?:Row;disclosure?:Row;credit?:string;url?:string;license?:string;kind?:'ours'|'ours-drawing'|'photo-treatment'|'photo-restoration'|'document-scan'|'derived-paper'|'family-photograph'|'period-picture';record?:string;subjects?:string[];primary?:string;versions?:RestorationVersion[];ours?:Picture;orig?:string|Picture;portraits?:Picture[];spots?:Spot[];pano?:Pano;small?:boolean};
/** A thing on a picture (play layer, 2.11.2026, `scripts/feed-play.py`): a box in percent of the picture from the top left, its name and two lines
 *  on why it is here; `kids` replaces `text` in the children's mode; `find` is the task of the «Найди» game. */
export type Spot={x:number;y:number;w:number;h:number;label:Row;text:Row;kids?:Row;find?:Row};
/** «Сыграй за …»: steps one by one — a choice with its outcome, or a lot (`draw`: a number <= `cut` gives `low`); then the truth and the
 *  document crop of the chapter whose asset is `truth.record`. `kids` texts replace the others in the children's mode where present. */
export type GameStep={q:Row;kids?:Row;choices?:{text:Row;outcome:Row;kids?:Row;icon?:string;gain?:Row}[];draw?:{from:number;to:number;cut:number;low:Row;high:Row;lowKids?:Row;highKids?:Row;button?:Row;stampLow?:Row;stampHigh?:Row}};
export type Route={asset:string;points:{x:number;y:number;label?:Row}[]};
export type Game={episode?:Episode;title:Row;intro?:Row;kids?:Row;reward?:Row;route?:Route;inspect?:boolean;steps:GameStep[];truth:{text:Row;kids?:Row;record?:string}};
/** `read` is the transcription of the crop in the original language and spelling (never translated); `parts` are further small crops
 *  of the same document, each with its own reading, shown under the first one. `**word**` in a reading is highlighted; `where` says where
 *  to look on the full page. `source` (archive references) is listed under «Подробнее», not under the crop. */
/** A paper record whose title says it is a stone: its picture is a photograph, not a scan. */
const STONE=/^(?:[^\s]+\s)?(?:памятник|надгроби|надмаг|могильная плита|nagrob|gravestone|headstone|tombstone|gravsten)/im;
export type Rec=Size&{kids?:boolean;moreOnly?:boolean;fictional?:boolean;record?:string;asset?:string;kind?:'index'|'home-paper'|'archive-scan'|'document-scan'|'derived-paper'|'family-photograph'|'period-picture';subjects?:string[];title?:Row;full?:string;source?:string;read?:string;where?:string;parts?:(Size&{asset?:string;read?:string})[]};
/** The line of generations drawn above every chapter (`Feed.gens`, oldest first); a chapter marks its generation(s) in `gen.at`
 *  and names who and where it is about (`who`, `where` — proper names, language-neutral). `kids` labels replace `name` in the children's mode.
 *  `ids` are the tree people of the generation: kinship to the chosen reader is counted to the first one the tree can reach. */
export type Gen={name:Row;years:string;kids?:Row;ids?:string[]};
/** A family of today: a couple and their children (`clan`), drawn as cards under the common ancestors. */
export type Clan={parents:string[];families:{head:string;spouse?:string;kids:string[]}[]};
type Activity={kind:'game';key:string;game:Game}|{kind:'assembly';key:string;assembly:Assembly}|{kind:'spots'|'pano';key:string;picture?:Picture};
type TimelineStop={year:string;label:Row;picture?:Picture};
type Beat={timeline?:TimelineStop[];after:number;figure?:number;record?:number;do?:Activity;placeholder?:{ratio?:[number,number];kind?:string;says?:string}};
/** `flow` places figures, records, activities and draft frames by zero-based paragraph of the full text.
 *  Frames and activities can also stand before the first paragraph.
 *  In the shorter children's text the beats keep their order and use the available paragraph breaks. */
/** `facts` are short documented facts shown as chips inside the story ("кнопки фактов"); `figures` are extra period pictures inside the text;
 *  `records` are document crops shown full-width inside the text with a link to the whole page; `tree` draws a small family diagram
 *  (a couple, their children, and lines of descent from one child down to the family of today). */
export type Chapter={id?:string;part?:Row;year:string|Row;title:Row;text:Row;more?:Row;kind?:ChapterKind;variants?:{title:Row;text:Row;more?:Row}[];places?:{name:Row;note?:Row;url?:string}[];picture?:Picture;figures?:Picture[];keepsakes?:Keepsake[];facts?:{text:Row;record?:string}[];tree?:{parents:TreeNode[];children:TreeNode[];highlight?:string[];descend?:TreeNode[];descendLabel?:Row;right?:TreeNode[];rightLabel?:Row};person?:string;people?:string[];record?:Rec;records?:Rec[];kids?:{title?:Row;text:Row};kidsRecords?:boolean;kidsSelection?:boolean;flow?:Beat[];extras?:Extra[];gen?:{at:number[];who?:string|Row;where?:string|Row};clan?:Clan;links?:{label:Row;url:string;kind?:'video'|'read'|'map'}[];tone?:string;ask?:Row;game?:Game};
/** A side story attached to a chapter: folded under its own heading, so it does not take a card of its own in the line of the feed.
 *  In the children's mode only extras with a `kids` text are shown. */
export type Extra={title:Row;text:Row;kids?:Row;more?:Row;picture?:Picture;records?:Rec[]};
/** A node of the chapter's small family diagram: a tree person by id (its name from the tree), or a name with no card; `year` is the
 *  birth year the story goes by («≈1880» for an estimate), shown under the name, so the reader sees at once who the chapter is about. */
export type TreeNode=string|{id?:string;name?:Row;year?:string};
export type Feed={id:string;title:Row;lead:Row;cover:string;poster?:Picture & {sign?:{asset:string}};sign_at?:string;film?:FeedFilm;period:string|Row;line?:string;people?:string[];gens?:Gen[];chapters:Chapter[];names?:Record<string,Row>};
/** A person's name as the feed writes it in the reader's language (feed.names, RULES LANG-2); else the tree card's short name. */
const feedName=(feed:Feed,pid:string,language:string,short=false):string|undefined=>{const r=feed.names?.[pid] as (Record<string,string>&{short?:Record<string,string>})|undefined;if(!r||typeof r!=='object')return undefined;return (short?r.short?.[language]:undefined)||r[language]||undefined};
const personName=(feed:Feed,model:Model,pid:string,language:string)=>model.info[pid]?.short||feedName(feed,pid,language)||pid;
export const tr=(x:any,language:string):string=>inLanguage(x,language);
const FRAME_LABELS:Record<string,Record<string,string>>={
 'period-picture':{ru:'Здесь будет картинка тех лет',pl:'Tu będzie obraz z tamtych lat',en:'A picture from those days will go here',sv:'Här kommer en bild från den tiden'},
 drawing:{ru:'Здесь будет рисунок',pl:'Tu będzie rysunek',en:'A drawing will go here',sv:'Här kommer en teckning'},
 map:{ru:'Здесь будет карта',pl:'Tu będzie mapa',en:'A map will go here',sv:'Här kommer en karta'},
 'family-photograph':{ru:'Здесь будет семейный снимок',pl:'Tu będzie zdjęcie rodzinne',en:'A family photo will go here',sv:'Här kommer ett familjefoto'}
};

function DraftFrame({frame,language}:{frame:NonNullable<Beat['placeholder']>;language:string}){
 if(!frame.ratio||!frame.says)return null;
 const kind=FRAME_LABELS[frame.kind||''];
 return <figure className="feed-placeholder" style={{aspectRatio:frame.ratio.join(' / ')}}>
  <figcaption>{frame.says}{kind&&<small>{kind[language]||localWords('feed.FRAME_LABELS.'+frame.kind,kind.ru,language as Language)}</small>}</figcaption>
 </figure>;
}
const imageStyle=({width,height}:Size)=>({'--image-width':width && width+'px','--image-height':height && height+'px'} as CSSProperties);
const measureImage=({currentTarget:img}:SyntheticEvent<HTMLImageElement>)=>{
 img.style.setProperty('--image-width',img.naturalWidth+'px');
 img.style.setProperty('--image-height',img.naturalHeight+'px');
};
const imageSizing=(size:Size)=>({style:imageStyle(size),onLoad:size.width&&size.height?undefined:measureImage});
const smallHeader=(p:Picture|undefined)=>p&&(p.small??(p.width??Infinity)<640);
const coverImage=(p:Picture|undefined)=>p?.ours||p;
const derived=(p:{kind?:string}|undefined)=>p?.kind==='derived-paper';
const inMore=(r:Rec|undefined)=>r?.moreOnly===true||derived(r);
const timelineNames:Record<Language,string>=locales('feed.timelineNames',{ru:'Лента времени',pl:'Oś czasu',en:'Timeline',sv:'Tidslinje'});

function Timeline({stops,labels,language}:{stops:TimelineStop[];labels:Row;language:Language}){
 const [index,setIndex]=useState(0);
 const rail=useRef<HTMLDivElement>(null);
 const start=useRef<{x:number;y:number}>(undefined);
 const swiped=useRef(false);
 const move=(step:number)=>setIndex(i=>Math.max(0,Math.min(stops.length-1,i+step)));
 useEffect(()=>{
  const strip=rail.current,active=strip?.children[index] as HTMLElement|undefined;
  if(strip&&active)strip.scrollLeft=active.offsetLeft+(active.offsetWidth-strip.clientWidth)/2;
 },[index]);
 const stop=stops[index];
 return <section className={'feed-timeline'+(stops.length<=5?' compact':'')} aria-label={timelineNames[language]}
  onKeyDown={e=>{if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();e.stopPropagation();move(e.key==='ArrowLeft'?-1:1)}}}
  onPointerDown={e=>{start.current={x:e.clientX,y:e.clientY};swiped.current=false}}
  onPointerCancel={()=>{start.current=undefined}}
  onPointerUp={e=>{
   const point=start.current;
   start.current=undefined;
   if(!point||e.pointerType==='mouse')return;
   const dx=e.clientX-point.x,dy=e.clientY-point.y;
   if(Math.abs(dx)>40&&Math.abs(dx)>Math.abs(dy)*1.5){swiped.current=true;move(dx<0?1:-1)}
  }}
  onClickCapture={e=>{if(swiped.current){e.preventDefault();e.stopPropagation();swiped.current=false}}}>
  <div className="timeline-controls">
   <button aria-label={labels.prev} disabled={index===0} onClick={()=>move(-1)}>‹</button>
   <div className="timeline-years" ref={rail}>{stops.map((entry,i)=><button key={i} aria-current={i===index?'step':undefined} onClick={()=>setIndex(i)}>{entry.year}</button>)}</div>
   <button aria-label={labels.next} disabled={index===stops.length-1} onClick={()=>move(1)}>›</button>
  </div>
  <div className="timeline-stop" aria-live="polite">
   <strong>{stop.year}</strong>
   <p>{tr(stop.label,language)}</p>
  </div>
  {stop.picture&&!derived(stop.picture)&&<FeedFigure key={stop.picture.asset} f={stop.picture} labels={labels} language={language}/>}
 </section>;
}

/** A feed without its own cover opens with its first picture, else its first document: never a dark empty tile. */
const coverOf=(f:Feed)=>f.cover||f.chapters.map(c=>c.picture?.asset||c.figures?.find(x=>x.asset)?.asset||c.record?.asset||c.records?.find(r=>r.asset)?.asset).find(Boolean)||'';
export async function shareChapter(feed: string, step: number) {
 const url=location.origin+location.pathname+chapterHash(feed,step);
 if(navigator.share){await navigator.share({url});return false}
 await navigator.clipboard.writeText(url);
 return true;
}
/** Covers of every feed for the Stories page. */
export function FeedCovers({feeds,labels,language,open}:{feeds:Feed[];labels:Row;language:Language;open:(id:string)=>void}){
 if(!feeds.length)return null;
 const signs=new Map(clanSigns(feeds,language).map(sign=>[sign.feed,sign]));
 return <section className="feeds"><p className="lead">{labels.feedsHint}</p>
  <div className="feed-grid">{feeds.map(f=>{
   const title=tr(f.title,language), poster=f.poster?.asset||coverOf(f), sign=signs.get(f.id);
   const summary=<><small>{[tr(f.period,language),`${f.chapters.length} ${plural(f.chapters.length,labels.feedChaptersForms as any,language)}`].filter(Boolean).join(' · ')}</small>
    <strong className={sign?'feed-title-with-sign':undefined}>{sign&&<img className="feed-clan-sign" src={sign.asset} alt="" loading="lazy"/>}{title}</strong>
    <span>{tr(f.lead,language)}</span><em>{labels.feedOpen} →</em></>;
   if(f.film&&poster)return <article key={f.id} id={'film-'+f.id} className="feed-cover poster feed-film-card">
    <FilmPlayer id={f.id} film={f.film} poster={poster} title={title} language={language}/>
    <button className="feed-cover-text" onClick={()=>open(f.id)}>{summary}</button>
   </article>;
   return <button key={f.id} className={'feed-cover'+(f.poster?' poster':coverOf(f)?'':' plain')} onClick={()=>open(f.id)} style={!f.poster&&coverOf(f)?{backgroundImage:`url(${coverOf(f)})`}:undefined}>
    {f.poster&&<span className="feed-poster-frame"><img src={f.poster.asset} alt=""/></span>}
    <span className="feed-cover-text">{summary}</span>
   </button>;
  })}</div>
 </section>
}
const MODE_KEY='reader-feed-mode';
/** Older children's texts can be a single run of sentences. Give those sentences
 *  breathing room without changing the words or touching authored paragraphs. */
function childParagraphs(text:string,language:Language,beats:number){
 const paragraphs=text.split(/\n{2,}/);
 if(paragraphs.length!==1||!beats||!Intl.Segmenter)return paragraphs;
 const sentences=Array.from(new Intl.Segmenter(language,{granularity:'sentence'}).segment(text),s=>s.segment);
 const count=Math.min(4,beats+1,Math.ceil(sentences.length/2));
 return count<2?paragraphs:Array.from({length:count},(_,i)=>
  sentences.slice(Math.round(i*sentences.length/count),Math.round((i+1)*sentences.length/count)).join('').trim());
}
/** "For whom" (21.10.2026): the reader is the person chosen as "me" in the tree (or by a `me=` link). Kinship on the strip of generations is
 *  counted from the reader; a child gets the children's mode. Children hear the long chain of "great-" they like; adults get the tree's words. */
const childTerms=locales('feed.KIDS_ANCESTOR',{ru:{mother:'мама',father:'папа',grandmother:'бабушка',grandfather:'дедушка',
 greatPrefix:'пра-',greatGrandmotherBase:'прабабушка',greatGrandfatherBase:'прадедушка'}});
const ancestor=(lang:'be'|'uk')=>(n:number,f:boolean)=>{
 const t=childTerms[lang];
 return n===1?(f?t.mother:t.father):n===2?(f?t.grandmother:t.grandfather):t.greatPrefix.repeat(n-3)+(f?t.greatGrandmotherBase:t.greatGrandfatherBase);
};
const KIDS_ANCESTOR:Record<string,(n:number,f:boolean)=>string>={
 be:ancestor('be'),uk:ancestor('uk'),
 ru:(n,f)=>n===1?(f?'мама':'папа'):n===2?(f?'бабушка':'дедушка'):'пра-'.repeat(n-3)+(f?'прабабушка':'прадедушка'),
 pl:(n,f)=>n===1?(f?'mama':'tata'):n===2?(f?'babcia':'dziadek'):'pra-'.repeat(n-3)+(f?'prababcia':'pradziadek'),
 en:(n,f)=>n===1?(f?'mum':'dad'):n===2?(f?'grandma':'grandpa'):'great-'.repeat(n-2)+(f?'grandma':'grandpa')};
const KIDS_YOUR:Record<string,[string,string]>=locales<[string,string]>('feed.KIDS_YOUR',{ru:['твой','твоя'],pl:['Twój','Twoja'],en:['your','your']});
const KIDS_MAYBE:Record<string,string>=locales('feed.KIDS_MAYBE',{ru:'может быть, ',pl:'może ',en:'maybe '});
const CHILD_AGE=14;
function kinWords(r:Relation,labels:Row,language:string,kids:boolean){
 const word=KIDS_ANCESTOR[language];
 if(kids&&word&&r.kind==='ancestor'&&!r.spouseOf&&r.viaSpouse===undefined&&r.g){const f=r.g==='f';return (r.sure?'':KIDS_MAYBE[language])+KIDS_YOUR[language][f?1:0]+' '+word(r.n1,f)}
 const s=relationPhrase(r,labels,language);
 const TY:Record<string,string>={ваш:'твой',ваша:'твоя',вашего:'твоего',вашей:'твоей'};
 if(!kids)return s;
 const familiar=language==='be'?{ваш:'твой',ваша:'твая',вашага:'твайго',вашай:'тваёй'}:
  language==='uk'?{ваш:'твій',ваша:'твоя',вашого:'твого',вашої:'твоєї'}:language==='ru'?TY:undefined;
 return familiar?s.split(' ').map(w=>(familiar as Record<string,string>)[w]||w).join(' '):s;
}
const readAgain:Record<Language,string>=locales('feed.readAgain',{ru:'Прочитать ещё раз',pl:'Przeczytaj jeszcze raz',en:'Read it again',sv:'Läs igen'});
function PaperChoice({game,kids,labels,language,zoom,reading}:{game:Game;kids:boolean;labels:Row;language:Language;zoom:(doc:Doc)=>void;reading:()=>ReactNode}){
 const [pick,setPick]=useState<number>();
 const [scan,setScan]=useState<'loading'|'ready'|'broken'>('loading');
 const card=useRef<HTMLElement>(null);
 const result=useRef<HTMLDivElement>(null);
 useEffect(()=>{if(pick!==undefined)result.current?.scrollIntoView({block:'nearest'})},[pick]);
 const step=game.steps[0],choices=step?.choices,asset=game.truth?.record;
 if(!asset||!choices?.length)return null;
 const question=tr(kids&&step.kids||step.q,language);
 const answer=pick===undefined?undefined:choices[pick];
 const again=()=>{
  setPick(undefined);
  card.current?.focus({preventScroll:true});
  card.current?.scrollIntoView({block:'start'});
 };
 return <section className="paper-choice" ref={card} tabIndex={-1} aria-label={question}>
  <h3>{question}</h3>
  {scan!=='broken'&&<button className="paper-zoom" disabled={scan!=='ready'}
   onClick={()=>zoom({asset,sid:asset,title:question,photo:false})}>
   <img src={asset} alt="" loading="lazy" onLoad={()=>setScan('ready')} onError={()=>setScan('broken')}/>
   <span><svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true">
    <circle cx="8" cy="8" r="6"/><path d="M12.5 12.5 18 18M5 8h6M8 5v6"/>
   </svg>{labels.zoomIn}</span>
  </button>}
  {scan==='broken'?<button className="link" aria-expanded={pick!==undefined}
   onClick={()=>setPick(pick===undefined?-1:undefined)}>{labels.feedTranscribedExcerpt}</button>
  :<div className="game-choices">{choices.map((choice,j)=><button key={j} className={pick===j?'on':''}
    disabled={scan!=='ready'||pick!==undefined&&pick!==j} aria-pressed={pick===j}
    onClick={()=>setPick(j)}>{tr(choice.text,language)}</button>)}</div>}
  <div ref={result} aria-live="polite">{pick!==undefined&&<>
   {reading()}
   {answer&&<p>{tr(kids&&answer.kids||answer.outcome,language)}</p>}
   <p>{tr(kids&&game.truth.kids||game.truth.text,language)}</p>
   {answer&&<button className="link" onClick={again}>↻ {readAgain[language]}</button>}
  </>}</div>
 </section>;
}

/** Full-screen reader: one chapter at a time, progress on top, explicit controls to turn. A feed with children's texts (`kids`)
 *  has two modes: the full story by default and a shorter reading for children. */
export function FeedViewer({feed,step,setStep,onClose,go,model,labels,language,changeLanguage,me='',setMe,paper,openPaper,sheetFor}:{sheetFor?:(record:string,asset:string)=>Sheet|undefined;paper?:(href:string)=>string|undefined;openPaper?:(id:string,list:string[])=>void;feed:Feed;step:number;setStep:(n:number)=>void;onClose:()=>void;go:(id:string,details?:boolean)=>void;model:Model;labels:Row;language:Language;changeLanguage:(language:Language)=>void;me?:string;setMe?:(id:string)=>void}){
 const n=feed.chapters.length;const i=Math.min(Math.max(step,0),n-1);const c=feed.chapters[i];
 const [open,setOpen]=useState(false);const [sheet,setSheet]=useState<Doc>();const hasKids=feed.chapters.some(x=>x.kids);
 const ageMode=(pid:string)=>{const b=model.info[pid]?.birth;return b?(new Date().getFullYear()-b<CHILD_AGE?'kids':'adults'):undefined};
 const linkedReader=!!me&&/(^|[#&])me=/.test(location.hash);
 const [mode,setModeState]=useState<'kids'|'adults'>(()=>{
  const byAge=ageMode(me);
  if(linkedReader&&byAge)return byAge;
  try{const saved=readerStorage.getItem(MODE_KEY);if(saved==='kids'||saved==='adults')return saved}catch{}
  return byAge||'adults';
 });
 const setMode=(m:'kids'|'adults')=>{setModeState(m);try{readerStorage.setItem(MODE_KEY,m)}catch{}};
 // the reader: a child (younger than CHILD_AGE) gets the children's mode when chosen here or arriving by a `me=` link
 const reader=me&&model.info[me]&&!model.info[me].placeholder?model.info[me]:null;
 const [pick,setPick]=useState(false);const [toc,setToc]=useState(false);const [options,setOptions]=useState(false);const [query,setQuery]=useState('');const [copied,setCopied]=useState(false);
 const modeFor=(pid:string)=>{const byAge=ageMode(pid);if(byAge)setMode(byAge)};
 useEffect(()=>{if(linkedReader)modeFor(me)},[me,linkedReader]);// eslint-disable-line react-hooks/exhaustive-deps
 const chooseReader=(pid:string)=>{setMe?.(pid);modeFor(pid);setPick(false);setQuery('');setCopied(false)};
 const lastIds=feed.gens?.[feed.gens.length-1]?.ids||[];
 const needle=query.trim().toLocaleLowerCase();
 const hits=!pick?[]:needle?Object.values(model.info).filter(x=>model.familyPeople.has(x.id)&&(x.name+' '+x.short).toLocaleLowerCase().includes(needle)).sort((a,b)=>(b.birth??0)-(a.birth??0)).slice(0,8)
  // without a query: the youngest descendants of the feed's line, the readers it is most likely shown to
  :Object.values(model.info).filter(x=>model.familyPeople.has(x.id)&&(x.birth??0)>=1990&&lastIds.some(a=>model.relation(x.id,a)?.kind==='ancestor')).sort((a,b)=>(b.birth??0)-(a.birth??0)).slice(0,10);
 const share=async()=>{try{if(await shareChapter(feed.id,i))setCopied(true)}catch{}};
 const [density,setDensity]=useState(1);
 useEffect(()=>{
  const update=()=>setDensity(window.devicePixelRatio||1);
  update();
  addEventListener('resize',update);
  return()=>removeEventListener('resize',update);
 },[]);
 const kidsMode=hasKids&&mode==='kids';const [credit,setCredit]=useState(false);const [variant,setVariant]=useState(0);const body=useRef<HTMLDivElement>(null);
 const prev=()=>i>0&&setStep(i-1),next=()=>i<n-1&&setStep(i+1);
 useEffect(()=>{setOpen(false);setToc(false);setOptions(false);setCredit(false);setVariant(0);setSheet(undefined);body.current?.scrollTo({top:0})},[i,feed.id]);
 useEffect(()=>{const key=(e:KeyboardEvent)=>{if(sheet||e.defaultPrevented||e.target instanceof HTMLElement&&e.target.closest('input,textarea,select,[contenteditable="true"]'))return;if(e.key==='Escape')onClose();else if(e.key==='ArrowRight'){e.preventDefault();next()}else if(e.key==='ArrowLeft'){e.preventDefault();prev()}else if(e.code==='Space'&&!(e.target instanceof HTMLElement&&e.target.closest('button,a,summary'))){e.preventDefault();body.current?.scrollBy({top:(e.shiftKey?-1:1)*(body.current.clientHeight*.85),behavior:'smooth'})}};addEventListener('keydown',key);return()=>removeEventListener('keydown',key)});
 useEffect(()=>{const u=feed.chapters[i+1]?.picture?.asset;if(u){const im=new Image();im.src=u}},[feed,i]);
 const people=[...(c.person?[c.person]:[]),...(c.people||[])].filter(pid=>isPerson(model.info[pid]));
 const paras=(t:string)=>t.split(/\n{2,}/).map((x,k)=>{const ls=x.split('\n');return ls.every(l=>/^[-•] /.test(l))?<ul key={k}>{ls.map((l,j)=><li key={j}>{proseLinks(l.slice(2))}</li>)}</ul>:<p key={k}>{proseLinks(x)}</p>});
 /** A scene title opens a paragraph as `**Title.** text` (lab feeds, 11.11.2026): shown bold, not as literal asterisks. */
 const scened=(t:string)=>t.split(/\*\*(.+?)\*\*/).map((x,k)=>k%2?<strong key={k}>{x}</strong>:x);
 const kinds=(labels.feedKind||{}) as Record<string,string>;const kind=c.kind;
 const kt=kidsMode?c.kids:undefined;
 const vars=!kt&&kind==='fork'&&c.variants?.length?c.variants:null;const v=vars?vars[Math.min(variant,vars.length-1)]:null;
 const bodyText=kt?.text||v?.text||c.text;
 const text=tr(bodyText,language),more=kidsMode?'':tr(v?.more||c.more,language);
 const source=profile().family.source_language;
 const fallsBack=(row:Row)=>language!==source&&(typeof row==='string'||!row?.[language])&&!!tr(row,source);
 const originalText=fallsBack(bodyText),originalIntro=!!v&&fallsBack(c.text);
 const allRecs=[...(c.record?[c.record]:[]),...(c.records||[])];
 const paperId=(r:Rec)=>[r.full,r.asset].map(h=>h&&paper?.(h)).find(Boolean) as string|undefined;
 const headerCut=c.picture?.kind==='document-scan'?c.picture.asset:undefined;
 const cuts=(r:Rec)=>[r,...(r.parts||[])];
 const match=(r:Rec,asset?:string)=>r.record&&asset?sheetFor?.(r.record,asset):undefined;
 const sheetDoc=(r:Rec,p:{asset?:string;read?:string}):Doc|undefined=>{
  const found=match(r,p.asset);
  return found?{sid:p.asset!,title:tr(r.title,language)||tr(c.title,language),asset:found.asset,
   mark:found.box,reading:p.read,photo:false,href:r.full,hrefLabel:r.full?labels.feedOpenDoc:undefined}:undefined;
 };
 const record=(r:Rec,k:number)=>{
  const revealed=k===-1&&reserved(r);
  const title=tr(r.title,language),id=paperId(r);
  const openRecord=id&&openPaper?()=>openPaper(id,chapterPapers):undefined;
  const parts=cuts(r).map(p=>({...p,sheet:sheetDoc(r,p)}));
  const first=parts.find(p=>p.sheet)?.sheet;
  const hasImage=parts.some(p=>p.asset);
  const scanKind=r.kind==='archive-scan'||r.kind==='document-scan';
  const stone=hasImage&&STONE.test(typeof r.title==='string'?r.title:Object.values(r.title||{}).join('\n'));
  const paperLabel=r.kind==='index'?labels.feedIndexOnly
    :r.fictional&&!hasImage?labels.feedFictionalExcerpt
    :r.kind==='home-paper'?labels.feedHomePaper
    :scanKind?(stone?labels.feedGravestone:hasImage?labels.feedArchiveScan:labels.feedTranscribedExcerpt):'';
  return <figure key={k} className={'feed-record'+(r.kind==='index'||!r.asset?' feed-index':'')}>
   {parts.map((p,j)=>{
    const faces=k>=0&&(r.kind==='family-photograph'||r.kind==='period-picture')&&p.asset
     ?model.portraitsFor(p.asset,r.record,r.subjects,c.people):[];
    const thumb=!revealed&&p.asset&&p.asset!==headerCut?<img src={p.asset} alt={title} {...imageSizing(p)} loading="lazy"/>:null;
    const show=p.sheet?()=>setSheet(p.sheet):openRecord;
    return <div key={j} className="feed-snip">
     {faces.length?<FeedFigure f={{...faces[0],portraits:faces.slice(1)}} labels={labels} language={language} kids={kidsMode}/>:thumb&&show?<button className="feed-paper" onClick={show} aria-label={p.sheet?labels.fullPage:labels.feedOpenDoc}>{thumb}</button>:thumb}
     {p.read&&<q className="feed-read">{markedReading(p.read)}</q>}
    </div>;
   })}
   <figcaption>
    {title&&<b>{title}</b>}
    {revealed&&!kidsMode&&<span>{[r.source,r.where].filter(Boolean).join(' · ')}</span>}
    {paperLabel&&<em>{paperLabel}</em>}
    {first?<button className="link" onClick={()=>setSheet(first)}>{labels.fullPage}</button>
     :openRecord?<button className="link" onClick={openRecord}>{labels.feedOpenDoc}</button>
     :(r.full||r.asset)&&<a href={r.full||r.asset} target="_blank" rel="noreferrer">{r.full?labels.feedFullDoc:labels.feedOpenDoc} ↗</a>}
   </figcaption>
  </figure>;
 };
 // play layer: children get «Найди», adults «Рассмотри»; a feed with one text for all ages offers both (2.11.2026)
 const play={kids:kidsMode,offer:(kidsMode?'find':hasKids?'look':'both') as Offer};
 const fullParagraphs=text.split(/\n{2,}/);
 const flow=(v?[]:c.flow||[]).filter(f=>Number.isInteger(f.after)&&f.after>=-1);
 const visibleFlow=kt?[...flow].sort((a,b)=>a.after-b.after):flow.filter(f=>f.after<fullParagraphs.length);
 const placedF=new Set(visibleFlow.filter(f=>f.after>=0).map(f=>f.figure));
 const placedR=new Set(visibleFlow.filter(f=>f.after>=0).map(f=>f.record));
 const unplaced=allRecs.map((r,k)=>({r,k})).filter(({r,k})=>!inMore(r)&&!placedR.has(k));
 const markedRecs=unplaced.filter(({r})=>r.kids===true);
 let remaining=c.kidsRecords===false?0:4;
 const limitCrops=(r:Rec,extra=remaining-1)=>{
  if(!remaining)return undefined;
  const parts=(r.parts||[]).slice(0,Math.min(extra,remaining-1));
  remaining-=1+parts.length;
  return {...r,parts};
 };
 // The question takes the place of the ordinary cut, including its caption in the sources.
 let inspections:Set<string>|undefined;
 const reserve=(game?:Game)=>{
  if(game?.inspect&&game.truth?.record)(inspections??=new Set()).add(game.truth.record);
 };
 reserve(c.game);
 const reserved=(r?:{asset?:string})=>r?.asset&&inspections?.has(r.asset);
 const placedRecords=visibleFlow.map(beat=>{
  if(beat.do?.kind==='game')reserve(beat.do.game);
  const r=beat.after>=0&&beat.record!==undefined?allRecs[beat.record]:undefined;
  return inMore(r)?undefined:r;
 });
 if(kidsMode){
  // Spend the same four slots, with inline questions ahead of ordinary excerpts.
  const allocate=(questions:boolean)=>placedRecords.forEach((r,j)=>{
   if(r&&Boolean(reserved(r))===questions)placedRecords[j]=limitCrops(r);
  });
  if(inspections)allocate(true);
  allocate(false);
 }
 const selectedKids=c.kidsSelection||allRecs.some(r=>r.kids===true);
 const unplacedRecords=!kidsMode?unplaced:(selectedKids?markedRecs:unplaced.slice(0,1))
  .flatMap(({r,k})=>{const visible=limitCrops(r,selectedKids?remaining-1:1);return visible?[{r:visible,k}]:[]});
 const visibleRecords=kidsMode?[...placedRecords.filter((r):r is Rec=>!!r),...unplacedRecords.map(({r})=>r)]:allRecs.filter(r=>!inMore(r));
 const navigableRecords=kidsMode?visibleRecords:allRecs.filter(r=>!derived(r)||r.moreOnly===true);
 const chapterPapers=navigableRecords.map(paperId).filter((x):x is string=>!!x);
 const headerRecord=headerCut&&visibleRecords.find(r=>cuts(r).some(p=>p.asset===headerCut&&match(r,p.asset)));
 const headerDoc=headerRecord?sheetDoc(headerRecord,cuts(headerRecord).find(p=>p.asset===headerCut)!):undefined;
 const header=derived(c.picture)||reserved(c.picture)?undefined:c.picture;
 const inlineHeader=smallHeader(coverImage(header))?header:undefined;
 const headerImage=header&&<img key={header.asset} src={header.asset} alt={tr(header.caption,language)} {...imageSizing(header)}/>;
 const moved=(kind:Activity['kind'],key?:string)=>visibleFlow.some(f=>f.do?.kind===kind&&f.do.key===key&&
  (f.do.kind==='game'||('picture' in f.do&&f.do.picture)));
 const staticPicture=(p:Picture):Picture=>({...p,spots:moved('spots',p.asset)?undefined:p.spots,
  pano:moved('pano',p.asset)?undefined:p.pano,ours:p.ours&&staticPicture(p.ours)});
 const cover=header&&!inlineHeader?staticPicture(header):undefined;
 const figure=(f:Picture,k:number)=><FeedFigure key={'f'+k+(f.ours?.asset||'')} f={staticPicture(f)} labels={labels} language={language} {...play}/>;
 const chapterGame=feed.id+'/'+(c.id||tr(c.year,''));
 const game=(g:Game,id:string,key=id)=>{
  if(g.episode&&getEpisode(c))return null;
  if(g.inspect){
   const r=g.truth?.record&&visibleRecords.find(x=>x.asset===g.truth.record);
   return r?<PaperChoice key={key} game={g} kids={kidsMode} labels={labels} language={language}
    zoom={setSheet} reading={()=>record(r,-1)}/>:null;
  }
  return <GameCard key={key} id={id} game={g} kids={kidsMode} labels={labels} language={language}
   doc={(a:string)=>{const r=visibleRecords.find(x=>x.asset===a);return r?record(r,-1):null}}/>;
 };
 const activity=(item:Activity,key:number)=>{
  if(item.kind==='game')return game(item.game,item.key,`${chapterGame}/do/${item.key}/${key}`);
  if(item.kind==='assembly')return <AssemblyCard key={`${chapterGame}/assembly/${key}`} assembly={item.assembly} language={language} labels={labels}/>;
  const picture=item.picture;
  const p=picture?.asset===item.key?picture:picture?.ours;
  if(!p||!(item.kind==='spots'?p.spots?.length:p.pano))return null;
  return <figure className="feed-figure" key={'do'+key}>
   <SpotFrame className="feed-figure-frame" asset={p.asset} spots={item.kind==='spots'?p.spots:undefined}
    pano={item.kind==='pano'?p.pano:undefined} labels={labels} language={language} {...play} offer="both">
    <img src={p.asset} alt={tr(p.caption,language)} {...imageSizing(p)} loading="lazy"/>
   </SpotFrame>
  </figure>;
 };
 // archive references of the documents and authors/licences of the pictures go under «Подробнее», so the story stays light (author, 24.10.2026)
 const srcDocs=kidsMode?[]:[...allRecs,...(c.extras||[]).flatMap(x=>x.records||[])].filter(r=>!reserved(r)&&(r.source||r.where)).map(r=>({t:tr(r.title,language),s:[r.source,r.where].filter(Boolean).join(' · '),u:r.full}));
 const srcPics=kidsMode?[]:([c.picture,c.picture?.ours,...(c.figures||[]).flatMap(f=>[f,f.ours]),...(c.extras||[]).flatMap(x=>[x.picture,x.picture?.ours])].filter(Boolean) as Picture[]).filter(p=>!reserved(p)&&(p.credit||p.license||p.url)).map(p=>({t:tr(p.caption,language),s:[p.credit,p.license].filter(Boolean).join(' · '),u:p.url}));
 const srcList=(title:string,xs:{t:string;s:string;u?:string}[])=>xs.length>0&&<div className="feed-src"><b>{title}</b><ul>{xs.map((d,k)=><li key={k}>{d.t}{d.s&&<>{d.t?': ':''}{d.s}</>}{d.u&&<> · <a href={d.u} target="_blank" rel="noreferrer">↗</a></>}</li>)}</ul></div>;
 const groundRecords=kidsMode?[]:allRecs.filter(inMore);
 const groundPictures=kidsMode?[]:[c.picture,...(c.figures||[])].filter((p):p is Picture=>!!p&&derived(p));
 const unplacedGame=c.game&&!moved('game',chapterGame)?game(c.game,chapterGame):null;
 const unplacedFigures=(c.figures||[]).flatMap((f,k)=>placedF.has(k)||derived(f)?[]:[figure(f,k)]);
 const beats=visibleFlow.flatMap((beat,j)=>[
   beat.timeline?.length?<Timeline key={i+'-timeline-'+j} stops={beat.timeline} language={language} labels={labels}/>:null,
   !beat.timeline?.length&&beat.after>=0&&beat.figure!==undefined&&c.figures?.[beat.figure]&&!derived(c.figures[beat.figure])?figure(c.figures[beat.figure],beat.figure):null,
   placedRecords[j]&&!reserved(placedRecords[j])?record(placedRecords[j]!,beat.record!):null,
   beat.placeholder?.ratio&&<DraftFrame key={'placeholder'+j} frame={beat.placeholder} language={language}/>,
   beat.do&&activity(beat.do,j)
  ].filter(Boolean).map(node=>({after:beat.after,node})));
 const childBeats=kt?[...beats.filter(b=>b.after>=0).map(b=>b.node),...(unplacedGame?[unplacedGame]:[]),...unplacedFigures]:[];
 const storyParagraphs=kt?childParagraphs(text,language,childBeats.length):fullParagraphs;
 const after=(k:number)=>kt&&k>=0
  ?childBeats.filter((_,j)=>Math.min(j,storyParagraphs.length-1)===k)
  :beats.filter(b=>b.after===k).map(b=>b.node);
 const storyBody=()=>[...after(-1),...storyParagraphs.flatMap((x,k)=>[<p key={'p'+k}>{scened(x)}</p>,...(k===0&&inlineHeader?[figure(inlineHeader,-1)]:[]),...after(k)])];
 const showKind=kind&&kinds[kind]&&(!kidsMode||kind==='visit'||kind==='famous');
 const following=feed.chapters[i+1];
 return <div data-feedback-feed={feed.id} data-feedback-feed-label={tr(feed.title,language)} data-feedback-step={String(i+1)} data-feedback-last={following?undefined:'true'} data-feedback-text-mode={kt?'kids':'full'} style={{'--feed-dpr':density} as CSSProperties} className={'feed-viewer'+(kind&&!kidsMode?' kind-'+kind:'')+(kidsMode?' feed-kids-mode':'')} role="dialog" aria-modal="true" aria-label={tr(feed.title,language)}>
  {sheet&&<Lightbox docs={[sheet]} index={0} setIndex={()=>{}} onClose={()=>setSheet(undefined)} labels={labels}/>}
  <div className="feed-progress" aria-hidden="true">{feed.chapters.map((_,k)=><i key={k} className={k<i?'done':k===i?'now':''}/>)}</div>
  <div className="feed-head"><button className="feed-count" onClick={()=>{setToc(v=>!v);setPick(false);setOptions(false)}} aria-expanded={toc} title={labels.feedContents}><small>{tr(feed.title,language)} · {i+1} / {n} ☰</small></button>
   <button className="feed-options-toggle" onClick={()=>{setOptions(v=>!v);setPick(false);setToc(false)}} aria-expanded={options} aria-controls="feed-options" aria-label={labels.moreMenu} title={labels.moreMenu}>⋯</button>
   <div id="feed-options" className={'feed-options'+(options?' open':'')}>
   {setMe&&<button className={'feed-reader'+(reader?' on':'')} onClick={()=>{setPick(v=>!v);setOptions(false);setToc(false)}} aria-expanded={pick} title={reader?`${labels.feedReader}: ${reader.short}`:labels.feedForWhom}>{reader?`◈ ${reader.short}`:labels.feedForWhom}</button>}
   {hasKids&&<div className="feed-mode" role="tablist" aria-label={labels.feedModeLabel}>{(['kids','adults'] as const).map(m=><button key={m} role="tab" aria-selected={mode===m} className={mode===m?'on':''} onClick={()=>{setMode(m);setOptions(false)}}>{m==='kids'?labels.feedKids:labels.feedAdults}</button>)}</div>}
   <ChestChip feed={feed} labels={labels} language={language}/>
   <LanguagePicker languages={profile().family.languages} language={language} label={labels.language} onChange={lang=>{changeLanguage(lang);setOptions(false)}}/>
   </div>
   <button className="feed-x" onClick={onClose} aria-label={labels.close}>×</button></div>
  {toc&&<nav className="feed-toc" aria-label={labels.feedContents}>{feed.chapters.map((x,k)=><div key={k}>{x.part&&<small>{tr(x.part,language)}</small>}<button className={k===i?'on':''} aria-current={k===i?'step':undefined} onClick={()=>{setStep(k);setToc(false)}}><span>{tr(x.year,language)}</span>{tr((kidsMode&&x.kids?.title)||x.title,language)}</button></div>)}</nav>}
  {pick&&setMe&&<div className="feed-reader-pick">
   <p>{labels.feedReaderHint}</p>
   <input autoFocus aria-label={labels.feedReaderSearch} placeholder={labels.feedReaderSearch} value={query} onChange={e=>setQuery(e.target.value)}/>
   <div className="feed-reader-hits">{hits.map(x=><button key={x.id} className={'chip'+(x.id===me?' on':'')} onClick={()=>chooseReader(x.id)}><b>{x.short}</b>{x.life&&<small>{lifeLabel(x,labels,language)}</small>}</button>)}</div>
   {reader&&<div className="feed-reader-actions"><button onClick={share}>{copied?labels.feedCopied:labels.feedShare}</button><button onClick={()=>{setMe('');setPick(false)}}>{labels.meReset}</button></div>}
  </div>}
  <PlayFeed.Provider value={feed.id}><div ref={body} className="feed-body">
   <div className={cover?'feed-pic-mat':undefined}>
    <SpotFrame key={feed.id+'-'+i} className={'feed-pic'+(cover?'':' empty')} spots={cover?.ours?undefined:cover?.spots} asset={cover?.asset} pano={cover?.ours?undefined:cover?.pano} labels={labels} language={language} {...play}>
     {cover&&(cover.ours||cover.orig||['photo-treatment','photo-restoration'].includes(cover.kind||'')
      ?<FeedFigure f={cover} head labels={labels} language={language} {...play}/>
      :headerDoc?<button className="feed-paper feed-cover-paper" onClick={()=>setSheet(headerDoc)} aria-label={labels.fullPage}>{headerImage}</button>:headerImage)}
     <span className="feed-year" style={c.tone?{background:c.tone}:undefined}>{tr(c.year,language)}</span>
     {cover&&<button className="feed-credit-btn" onClick={()=>setCredit(v=>!v)} aria-expanded={credit}>i</button>}
    </SpotFrame>
    {credit&&cover&&<p className="feed-credit">{[tr(coverImage(cover)?.caption,language),tr(coverImage(cover)?.disclosure,language),cover.credit].filter(Boolean).join(' · ')}{cover.url&&<> · <a href={cover.url} target="_blank" rel="noreferrer">{labels.storyPicSource} ↗</a></>}</p>}
   </div>
   {feed.gens&&c.gen&&<GenStrip model={model} gens={feed.gens} gen={c.gen} people={[...new Set([c.person,...(c.people||[])])].filter((id):id is string=>!!id)} kids={kidsMode} language={language} labels={labels}
    kin={id=>{const r=reader&&model.relation(reader.id,id);return r&&kinshipTerm(r,language)?kinWords(r,labels,language,kidsMode):''}}/>}
   <div className="feed-text">
    {c.part&&<span className="feed-part">{tr(c.part,language)}</span>}
    {showKind&&<span className={'feed-kind '+kind}>{kinds[kind!]}</span>}
    <h2>{tr(kt?.title||c.title,language)}</h2>
    <ChapterTime c={c} feed={feed.id} step={i} model={model} language={language}/>
    <EpisodeList feeds={[feed]} step={i} language={language}/>
    {c.keepsakes?.map(item=><KeepsakeFigure key={item.asset} item={item} language={language}/>)}
    {(originalText||originalIntro)&&<p><small>{labels.feedOriginalText}</small></p>}
    {v&&<div className="feed-simple" lang={originalIntro?source:undefined}>{paras(tr(c.text,language))}</div>}
    {vars&&<div className="feed-variants" role="tablist">{vars.map((x,k)=><button key={k} role="tab" aria-selected={k===variant} className={k===variant?'on':''} onClick={()=>setVariant(k)}>{tr(x.title,language)}</button>)}</div>}
    {c.clan&&<FeedClan clan={c.clan} model={model} labels={labels} name={pid=>personName(feed,model,pid,language)} open={pid=>{onClose();go(pid,true)}}/>}
    {c.tree&&<FeedTree tree={c.tree} model={model} language={language} labels={labels} name={pid=>feedName(feed,pid,language,true)} open={pid=>{onClose();go(pid,true)}}/>}
    <div className="feed-simple" lang={originalText?source:undefined}>{storyBody()}</div>
    {/* one text for all ages (author, 25.10.2026): a short question or "did you know" for a child reading with an adult */}
    {c.ask&&<aside className="feed-ask"><b>{labels.feedAsk}</b>{paras(tr(c.ask,language))}</aside>}
    {!kt&&unplacedGame}
    {!kidsMode&&c.facts&&c.facts.length>0&&<div className="feed-facts">{c.facts.map((f,k)=><span key={k} className="feed-fact">{f.record?<a href={f.record} target="_blank" rel="noreferrer">◆ {tr(f.text,language)}</a>:<>◆ {tr(f.text,language)}</>}</span>)}</div>}
    {!kt&&unplacedFigures}
    {(more||srcDocs.length>0||srcPics.length>0||groundRecords.length>0||groundPictures.length>0)&&<details className="story-more" open={open} onToggle={e=>setOpen((e.target as HTMLDetailsElement).open)}><summary>{kind==='truth'?labels.feedMoreTruth:labels.feedMore}</summary>{more&&paras(more)}{groundRecords.map(record)}{groundPictures.map(figure)}{srcList(labels.feedSrcDocs,srcDocs)}{srcList(labels.feedSrcPics,srcPics)}</details>}
    {c.places&&c.places.length>0&&<div className="feed-places"><small>{labels.feedPlaces}</small>{c.places.map((p,k)=><div key={k} className="feed-place"><b>{tr(p.name,language)}</b>{p.note&&<span>{tr(p.note,language)}</span>}{p.url&&<a href={p.url} target="_blank" rel="noreferrer">◎ {labels.feedOnMap} ↗</a>}</div>)}</div>}
    {unplacedRecords.map(({r,k})=>reserved(r)?null:record(r,k))}
    {(c.extras||[]).filter(x=>!kidsMode||x.kids).map((x,k)=><details key={i+'-'+k} className="story-more feed-extra"><summary>{labels.feedExtra}: {tr(x.title,language)}</summary>
     {x.picture&&(!kidsMode||!derived(x.picture))&&<FeedFigure f={staticPicture(x.picture)} labels={labels} language={language} {...play}/>}
     <div className="feed-simple">{paras(tr(kidsMode?x.kids:x.text,language))}</div>
     {!kidsMode&&x.more&&<div className="feed-extra-more">{paras(tr(x.more,language))}</div>}
     {!kidsMode&&(x.records||[]).map(record)}
    </details>)}
    {(people.length>0||(c.links||[]).length>0)&&<div className="feed-links">
     {people.map(pid=>{const r=reader&&reader.id!==pid?model.relation(reader.id,pid):null,note=r?kinNote(r,language):'';return <button key={pid} className="feed-chip person" onClick={()=>go(pid,true)}><span>{personName(feed,model,pid,language)}{r&&<small>{kinWords(r,labels,language,kidsMode)}{note&&': '+note}</small>}</span></button>})}
     {(c.links||[]).map((l,k)=><a key={k} className={'feed-chip '+(l.kind||'read')} href={l.url} target="_blank" rel="noreferrer">{l.kind==='video'?'▶ ':l.kind==='map'?'◎ ':'↗ '}{tr(l.label,language)}</a>)}
    </div>}
    <div className="paper-remark"><Feedback language={language}/></div>
    {following&&<button className="feed-next" onClick={next}>
     <small>{labels.feedNextChapter} · {tr(following.year,language)} →</small>
     <strong>{tr((kidsMode&&following.kids?.title)||following.title,language)}</strong>
     <span>{tr((kidsMode&&following.kids?.text)||following.text,language).split(/\n/)[0].replace(/\*\*/g,'')}</span>
    </button>}
   </div>
  </div></PlayFeed.Provider>
  <div className="feed-foot"><button onClick={prev} disabled={i===0}>‹ {labels.prev}</button><span>{tr(c.year,language)}</span>{i<n-1?<button onClick={next}>{labels.next} ›</button>:<button onClick={onClose}>{labels.feedEnd}</button>}</div>
 </div>
}

/** The line of generations, oldest on the left; the chapter's generation is lit, the ones before it are passed. */
/** A picture inside the text. A real picture with a paired drawing shows the drawing, and the real one sits in its corner as a small
 *  «Оригинал» inset: a tap opens it over the feed, so the page never jumps and the scene keeps its rhythm (author, 31.10.2026). */
/** A paired photograph shows its caption and the original in the corner. How it was made opens with the original. */
const PAIR_WORDS:Record<Language,{restored:string;treated:string;how:string;variant:string;invented:string;version:string;recipe:string;original:string;check:string}>=locales('feed.PAIR_WORDS',{
 ru:{restored:'Восстановлено по старому снимку',treated:'Обработка настоящего снимка',how:'как сделано',variant:'Вариант',invented:'Додумано',version:'номер',recipe:'Рецепт',original:'оригинал доступен',
  check:'Сверка с оригиналом: попытка {chosen_attempt} из {attempts}; уменьшено до {reduced_width_px} пикс., размытие {blur_radius_px} пикс., средняя разница {mean_absolute_error} из 255'},
 pl:{restored:'Odtworzone ze starego zdjęcia',treated:'Obróbka prawdziwego zdjęcia',how:'jak to zrobiono',variant:'Wariant',invented:'Dopowiedziane',version:'numer',recipe:'Przepis',original:'oryginał dostępny',
  check:'Porównanie z oryginałem: próba {chosen_attempt} z {attempts}; zmniejszone do {reduced_width_px} pks, rozmycie {blur_radius_px} pks, średnia różnica {mean_absolute_error} z 255'},
 en:{restored:'Restored from an old photograph',treated:'Treated real photograph',how:'how it was made',variant:'Variant',invented:'Invented',version:'version',recipe:'Recipe',original:'the original is available',
  check:'Compared with the original: attempt {chosen_attempt} of {attempts}; reduced to {reduced_width_px} px, blur {blur_radius_px} px, mean difference {mean_absolute_error} of 255'},
 sv:{restored:'Återskapat från ett gammalt fotografi',treated:'Bearbetat fotografi',how:'så gjordes det',variant:'Variant',invented:'Detaljer som lagts till',version:'version',recipe:'Recept',original:'originalet finns att se',
  check:'Jämförelse med originalet: försök {chosen_attempt} av {attempts}; förminskat till {reduced_width_px} px, oskärpa {blur_radius_px} px, genomsnittlig skillnad {mean_absolute_error} av 255'}});
/** The variant a reader chose stays chosen while the page is open: in the feed, on the person card and after leaving the chapter. */
const chosenVariant=new Map<string,string>();
/** "Model X; model and revision not recorded" → "Model X": an empty statement is skipped, not printed. */
const recorded=(s:string)=>(s||'').split(/\s*;\s*/).filter(x=>x&&!/(не\s+записан|not\s+recorded|nie\s+zapisan|unrecorded)/i.test(x)).join('; ');
type FigureProps={f:Picture;labels:Row;language:Language;kids?:boolean;offer?:Offer;head?:boolean};
export function FeedFigure({f,...props}:FigureProps){
 if(!f.portraits?.length)return <SingleFigure f={f} {...props}/>;
 return <div className="feed-portraits">{[f,...f.portraits].map(p=><SingleFigure key={p.ours?.asset} f={p} {...props}/>)}</div>;
}
function SingleFigure({f,labels,language,kids=false,offer='look',head=false}:FigureProps){
 const [real,setReal]=useState(false);
 const originalButton=useRef<HTMLButtonElement>(null);
 const base=f.ours||f;
 const original:Picture|undefined=f.ours?f:(typeof f.orig==='string'?{asset:f.orig}:f.orig);
 const pair=base.kind==='photo-restoration'||base.kind==='photo-treatment'?base.kind:null;
 const key=base.id||base.versions?.[0]?.asset||base.asset;
 const [choice,setChoiceState]=useState(chosenVariant.get(key)||base.primary);
 const setChoice=(v:string)=>{chosenVariant.set(key,v);setChoiceState(v)};
 const version=base.versions?.find(v=>v.id===choice)||base.versions?.find(v=>v.id===base.primary);
 const p=version?{...base,...version}:base;
 const w=PAIR_WORDS[language];
 const number=(x:number)=>new Intl.NumberFormat(language).format(x);
 const when=(d:string)=>{const m=/^(\d{4})-(\d{2})-(\d{2})$/.exec(d||'');return m?new Intl.DateTimeFormat(language,{day:'numeric',month:'long',year:'numeric',timeZone:'UTC'}).format(new Date(Date.UTC(+m[1],+m[2]-1,+m[3]))):d||''};
 const recipe=version?.recipe;
 const how=pair==='photo-restoration'?w.restored:w.treated;
 const caption=tr(p.caption,language);
 const disclosure=tr(p.disclosure,language)||(typeof f.orig==='string'?p.credit||'':'');
 const closeOriginal=()=>{setReal(false);originalButton.current?.focus()};
 useEffect(()=>{if(!real)return;const key=(e:KeyboardEvent)=>{
   if(e.key==='Escape'){e.stopImmediatePropagation();closeOriginal()}
   else if(e.key==='ArrowLeft'||e.key==='ArrowRight'||e.code==='Space')e.stopImmediatePropagation();
  };
  addEventListener('keydown',key,true);return()=>removeEventListener('keydown',key,true)},[real]);
 const howBlock=pair||disclosure?<details className="pair-how" open={original?true:undefined}>
    <summary>{pair&&<span>{how} · </span>}<u>{w.how}</u></summary>
    {disclosure&&<p>{disclosure}</p>}
    {recipe&&<>
     {recipe.invented?.length>0&&<p>{w.invented}: {recipe.invented.map(x=>tr(x,language)).filter(Boolean).join(', ')}</p>}
     <p>{[recorded(recipe.model),when(recipe.date),recipe.version?`${w.version} ${recipe.version}`:''].filter(Boolean).join(' · ')}</p>
     {recipe.comparison&&<p>{w.check.replace(/\{(\w+)\}/g,(_,key)=>number(recipe.comparison[key]))}</p>}
     <details className="pair-recipe"><summary>{w.recipe}</summary><pre>{JSON.stringify(recipe,null,2)}</pre></details>
    </>}
   </details>:null;
 const variants=(base.versions?.length||0)>1&&<div className="pair-variants" role="group" aria-label={w.variant}>{base.versions!.map((v,n)=><button key={v.id} aria-pressed={v.id===version?.id} onClick={()=>{setChoice(v.id);closeOriginal()}}>{tr(v.label,language)||`${w.variant} ${n+1}`}</button>)}</div>;
 return <figure className={'feed-figure'+(head?' feed-header-figure':'')+(p.small?' small':'')+(pair?' photo-pair':'')+(pair==='photo-restoration'?' photo-restoration':'')}>
  <SpotFrame className="feed-figure-frame" spots={pair==='photo-restoration'?undefined:p.spots} asset={p.asset} pano={pair==='photo-restoration'?undefined:p.pano} kids={kids} offer={pair==='photo-restoration'?'look':offer} labels={labels} language={language}>{/* eslint-disable-next-line @next/next/no-img-element */}<img src={p.asset} alt={pair?[caption,how+(original?', '+w.original:'')].filter(Boolean).join('. '):caption} {...imageSizing(p)} loading={head?'eager':'lazy'}/>
   {original&&<button ref={originalButton} className="feed-figure-orig" onClick={e=>{e.stopPropagation();setReal(true)}} aria-label={labels.feedRealTab}>
    {/* eslint-disable-next-line @next/next/no-img-element */}<Upright src={original.asset} alt="" loading="lazy" onLoad={measureImage}/><span>{labels.feedRealTab}</span></button>}
  </SpotFrame>
  {!head&&(pair?<>
   {caption&&<figcaption>{caption}</figcaption>}
   {variants}
   {!original&&howBlock}
  </>:<figcaption>{[caption,original?'':disclosure].filter(Boolean).join(' · ')}</figcaption>)}
  {real&&original&&createPortal(<div className="feed-figure-over" style={{'--feed-dpr':window.devicePixelRatio||1} as CSSProperties} role="dialog" aria-modal="true" aria-label={labels.feedRealTab} onClick={e=>{e.stopPropagation();closeOriginal()}}>
   <button className="feed-figure-close" autoFocus type="button" aria-label={labels.close}>×</button>
   <div className="feed-figure-original" onClick={e=>e.stopPropagation()}>
    {/* eslint-disable-next-line @next/next/no-img-element */}<Upright src={original.asset} alt={tr(original.caption,language)} onLoad={measureImage}/>
    <p>{[tr(original.caption,language),original.credit].filter(Boolean).join(' · ')}</p>
    {howBlock}
    {head&&variants}
   </div>
  </div>,document.body)}
 </figure>;
}

/** One line above the title says who the page is about, what they are to the reader, and where; the rail above it shows the generation.
 *  A name gets its kinship word only when the language has one and a single person of the page bears the name; a distant tie has no word here. */
function GenStrip({model,gens,gen,people,kids,language,labels,kin}:{model:Model;gens:Gen[];gen:NonNullable<Chapter['gen']>;people:string[];kids:boolean;language:Language;labels:Row;kin:(id:string)=>string}){
 const generationName=(g:Gen)=>g.ids?.some(id=>model.info[id]?.readerName||model.info[id]?.clanSurname)?g.ids.map(id=>model.info[id]?.givenName||model.info[id]?.short).filter(Boolean).join(' · '):tr(kids&&g.kids?g.kids:g.name,language);
 // A chapter outside any one generation (a surname page, the whole land: `at` empty) shows the whole line, nothing lit or passed.
 const ats=(Array.isArray(gen.at)?gen.at:[]).filter(Number.isInteger);const at=new Set(ats);const first=ats.length?Math.min(...ats):-1;
 const stripLabel=(value:typeof gen.who)=>tr(value,language).trim().replace(/^[-–—]$/,'');
 const who=stripLabel(gen.who).split(/( · | → )/),where=stripLabel(gen.where);
 const bearers=(name:string,ids:string[])=>ids.filter(id=>model.info[id]&&[model.info[id].givenName,model.info[id].short].includes(name));
 const words=who.map(name=>{if(!name.trim()||who.filter(other=>other===name).length>1)return '';
  const own=bearers(name,[...new Set(ats.flatMap(k=>gens[k]?.ids||[]))]),found=own.length?own:bearers(name,people);
  return found.length===1?kin(found[0]):''});
 const spoken=words.filter(Boolean).length<=2?words:[];
 return <div className="feed-gens" aria-label={labels.feedGensLabel}>
  <ol>{gens.map((g,k)=><li key={k} className={at.has(k)?'on':k<first?'past':''}><i/><b>{generationName(g)}</b><small>{g.years}</small></li>)}</ol>
  {(who[0]||where)&&<p>{who.map((name,k)=><Fragment key={k}>{k%2?name:<b>{name}</b>}{spoken[k]&&<span>, {spoken[k]}</span>}</Fragment>)}{where&&<em>{who[0]&&' '}{'◎\u00a0'+where}</em>}</p>}
 </div>
}
function diagramParents(model:Model, child:string, parents:(string|undefined)[]) {
 const {slots,extra,versions}=model.parents(child);
 return [...slots,...extra,...versions].filter((link):link is Slot=>!!link&&parents.includes(link.id));
}
function diagramWeights(model:Model, links:{status?:string;weight?:number}[]) {
 return [...new Set(links.filter(edge=>edge.status==='hypothesis'||model.connectionLevel(edge)>1||
  (typeof edge.weight==='number'&&edge.weight<1)).map(edge=>edge.weight))];
}
function DiagramNode({id,name,year,weights,cls='',model,labels,open}:{
 id:string;name:string;year?:string;weights:(number|undefined)[];cls?:string;
 model:Model;labels:Row;open:(id:string)=>void;
}){
 return <button className={'ft-node '+cls+(year?' ft-dated':'')+(weights.length?' ft-version':'')} onClick={()=>open(id)} disabled={!model.info[id]}>
  {name}{year&&<small>{year}</small>}{weights.length>0&&<small>{labels.assumption}{weights.map((weight,i)=>
   weight===undefined?null:<Fragment key={i}>{' · '+Number((weight*100).toFixed(2))+'%'}</Fragment>)}</small>}
 </button>;
}

/** The family of today: common ancestors on top, then one card per child with spouse and children. */
function FeedClan({clan,model,labels,name,open}:{clan:Clan;model:Model;labels:Row;name:(id:string)=>string;open:(id:string)=>void}){
 const Node=({id,cls,links=[]}:{id:string;cls?:string;links?:{status?:string;weight?:number}[]})=>
  <DiagramNode {...{id,cls,model,labels,open}} name={name(id)||id} weights={diagramWeights(model,links)}/>;
 return <div className="feed-tree feed-clan" aria-label={labels.feedTreeLabel}>
  <div className="ft-row ft-parents">{clan.parents.map(id=><Node key={id} id={id}/>)}</div>
  <div className="ft-link"/>
  <div className="fc-grid">{clan.families.map(f=><div key={f.head} className="fc-family">
   <div className="fc-couple"><Node id={f.head} cls="hl" links={diagramParents(model,f.head,clan.parents)}/>
    {f.spouse&&<Node id={f.spouse} links={[model.spouseConnection(f.head,f.spouse)]}/>}</div>
   {f.kids.length>0&&<div className="fc-kids">{f.kids.map(id=><Node key={id} id={id}
    links={diagramParents(model,id,[f.head,f.spouse])}/>)}</div>}
  </div>)}</div>
 </div>
}

/** A small family diagram: a couple, their children in a row, and lines of descent from one child down to the family of today. */
function FeedTree({tree,model,language,labels,name:pname,open}:{tree:NonNullable<Chapter['tree']>;model:Model;language:Language;labels:Row;name:(id:string)=>string|undefined;open:(id:string)=>void}){
 const hl=new Set(tree.highlight||[]);
 const idOf=(node:TreeNode)=>typeof node==='string'?node:node.id;
 const parents=tree.parents.map(idOf);
 const Node=({node,couple=false,from=parents}:{node:TreeNode;couple?:boolean;from?:(string|undefined)[]})=>{
  const x=typeof node==='string'?{id:node}:node;
  const id=x.id||'',info=model.info[id];
  const spouse=couple?parents.find(p=>p&&p!==id&&model.spouses(id).includes(p)):undefined;
  const name=info?model.familyName(id,spouse).name:(id&&pname(id))||(x.name?tr(x.name,language):'')||id;
  const year=info?model.tileDates(id).birth||info.referenceText||(info.guess&&'≈'+info.guess.year):x.year;
  const links=couple?(spouse?[model.spouseConnection(id,spouse)]:[]):diagramParents(model,id,from);
  return <DiagramNode {...{id,name,year,model,labels,open}} cls={hl.has(id)?'hl':''} weights={diagramWeights(model,links)}/>;
 };
 const key=(n:TreeNode,k:number)=>typeof n==='string'?n:(n.id||tr(n.name,'pl')||'')+k;
 return <div className="feed-tree" aria-label={labels.feedTreeLabel}>
  <div className="ft-row ft-parents">{tree.parents.map((n,k)=><Node key={key(n,k)} node={n} couple/>)}</div>
  <div className="ft-link"/>
  <div className="ft-row ft-children">{tree.children.map((n,k)=><Node key={key(n,k)} node={n}/>)}</div>
  {(tree.descend?.length||tree.right?.length)?<div className="ft-cols">
   {tree.descend&&tree.descend.length>0&&<div className="ft-col"><small>{tr(tree.descendLabel,language)}</small>{tree.descend.map((n,k)=><div key={key(n,k)} className="ft-step"><i/><Node node={n} from={k?[idOf(tree.descend![k-1])]:tree.children.map(idOf)}/></div>)}</div>}
   {tree.right&&tree.right.length>0&&<div className="ft-col"><small>{tr(tree.rightLabel,language)}</small>{tree.right.map((n,k)=><div key={key(n,k)} className="ft-step"><i/><Node node={n} from={k?[idOf(tree.right![k-1])]:tree.children.map(idOf)}/></div>)}</div>}
  </div>:null}
 </div>
}
