'use client';
import {GuestKin,guestTitle} from './guest-kin';
import {registerTurns} from './upright';
import {readerStorage,profile,siteURL,inLanguage} from './reader-profile';
import {localizeGraph} from './localize';
import type {Later} from './parts';
import {lazy,Suspense,startTransition,useCallback,useEffect,useLayoutEffect,useMemo,useRef,useState} from 'react';
import KinshipWords,{kinNote} from './kinship-words';
import {kinshipLexicon} from './tree/kinship';
import TreeStage from './tree/tree-stage';
import {chapterHash,getEpisode,storyLink} from './episodes';
import {TreeTime} from './tree/year';
import {lineWords,myLines,myStories} from './tree/my-lines';
import {treeSpouse} from './tree/layout';
import LanguagePicker from './language-picker';
import PageTop,{familyHeading} from './page-top';
import type {Feed,Picture} from './feed';
import type {Doc} from './tree/lightbox';
import type {Paper,PaperMode} from './papers';
import {SearchSheet,SearchButton} from './search';
import {MiniMap,OverviewDialog,buildOverview} from './tree/overview';
import {buildModel,isPerson,kinPhrase,lifeLabel,placeLabel,relationPhrase} from './tree/model';
import {clanSigns,ClanArms,type ClanSign} from './tree/clan-sign';

import {plural,translations,type Language} from './i18n';
type Row=Record<string,any>;
const ICONS:Record<string,React.ReactNode>={tree:<><circle cx="12" cy="5" r="2.5"/><circle cx="6" cy="19" r="2.5"/><circle cx="18" cy="19" r="2.5"/><path d="M12 7.5V12M12 12 6.8 16.6M12 12l5.2 4.6"/></>,stories:<><path d="M3 5.5A2.5 2.5 0 0 1 5.5 3H11v16H5.5A2.5 2.5 0 0 0 3 21z"/><path d="M21 5.5A2.5 2.5 0 0 0 18.5 3H13v16h5.5A2.5 2.5 0 0 1 21 21z"/></>,papers:<><path d="M6 3h8l5 5v13H6z"/><path d="M14 3v5h5M9 13h7M9 17h5"/></>};
const Icon=({name}:{name:string})=><svg viewBox="0 0 24 24" aria-hidden="true">{ICONS[name]}</svg>;
const GRAVE=/памятник|могил|надгроб|grave|nagrob|· документ$/i;
/** A step through the reader is an entry of the browser's history: Back returns to the page and to the place on it. */
const Meadow=lazy(()=>import('./meadow'));
const Expedition=lazy(()=>import('./expedition'));
const Workshop=lazy(()=>import('./workshop'));
const params=()=>new URLSearchParams(location.hash.slice(1));
function clockAddress(){
 const q=params();
 const valid=(n:number)=>Number.isInteger(n)&&n>=1&&n<=new Date().getFullYear();
 const y=Number(q.get('year')),start=Number(q.get('from'));
 return {initialYear:valid(y)?y:undefined,initialFrom:valid(start)&&start<=y?start:undefined};
}
let entry=Date.now();
const push=(hash:string)=>history.pushState({n:++entry},'',hash);
const baseHash=()=>{const q=new URLSearchParams(location.hash.slice(1));q.delete('paper');return q.toString()};
export default function Family({initialData,signedInViewer,drawing,later,onDrawn}:{drawing:boolean;initialData:Row;signedInViewer:string;later?:Later;onDrawn:()=>void}){
 // The tree is drawn from its own small part; the cards and papers join it in place, then the pages of each feed.
 const [pages,setPages]=useState<typeof import('./pages')>();
 const research=profile().guest?.research;
 const connection=profile().guest&&initialData.connection;
 const opening=connection?'connection':'tree';
 const {GuestResearch,WorldMap,worldText,PersonPanel,Families,Stories,FeedViewer,PaperView,Lightbox,Papers}=pages||{};
 const [ready,setReady]=useState(!drawing&&!later);const [told,setTold]=useState<Set<string>>(new Set());
 const asked=useRef('');
 const tell=useCallback((id:string)=>setTold(old=>old.has(id)?old:new Set([...old,id])),[]);
 useEffect(()=>{
  void import('./pages').then(setPages);
  requestAnimationFrame(()=>requestAnimationFrame(onDrawn));
 },[]); // One opening, even as the rest of the tree arrives.
 useEffect(()=>{if(!later)return;let live=true;
  void later.cards.then(async()=>{
   if(!live)return;
   startTransition(()=>setReady(true));
   const rest=(initialData.feeds as Feed[]).map(f=>f.id);
   while(live&&rest.length){const [next]=rest.splice(Math.max(0,rest.indexOf(asked.current)),1);await later.feed(next);tell(next)}
  });
  return()=>{live=false}},[later,initialData,tell]);
 const spouseFromHash=()=>new URLSearchParams(location.hash.slice(1)).get('spouse')||'';
 const [selectedSpouse,setSelectedSpouse]=useState(spouseFromHash);
 useEffect(()=>{const change=()=>setSelectedSpouse(spouseFromHash());addEventListener('hashchange',change);return()=>removeEventListener('hashchange',change)},[]);
 const [viewer,setViewer]=useState(()=>{try{return readerStorage.getItem('family-me')??(signedInViewer||null)}catch{return signedInViewer||null}});
 const [id,select]=useState(()=>typeof location==='undefined'?'':new URLSearchParams(location.hash.slice(1)).get('person')||'');const [picked,setPicked]=useState('');const [view,V]=useState(()=>location.hash?'tree':opening);const [language,L]=useState<Language>(()=>{
  const {languages,source_language}=profile().family;
  try{const saved=readerStorage.getItem('family-language') as Language;if(saved&&languages.includes(saved))return saved}catch{}
  return source_language;
 });
 // Each drawing has its own model. Once the full tree arrives its cards fill in place.
 useMemo(()=>registerTurns(initialData),[initialData]);
 const base=useMemo(()=>({ready,data:localizeGraph(initialData,language)}),[initialData,language]);// eslint-disable-line react-hooks/exhaustive-deps
 const data=useMemo(()=>base.ready===ready?base.data:localizeGraph(initialData,language),[initialData,language,base,ready]);const [expanded,Expand]=useState(false);const [map,Map_]=useState(false);const [visible,setVisible]=useState<Set<string>>(new Set());const [feed,setFeed]=useState<{id:string;step:number;play?:boolean}|null>(null);const [finding,Find]=useState(false);const [paperId,setPaper]=useState('');const [paperList,setPaperList]=useState<string[]>([]);const [paperMode,setPaperMode]=useState<PaperMode>(profile().guest?'time':'people');const [of,setOf]=useState('');const [place,setPlace]=useState('');const wording=translations[language];const title=profile().family.title;const t=useMemo(()=>({...wording,...(language===profile().family.source_language?data.readerLabels:{}),title:typeof title==='string'?title:title[language]||title[profile().family.source_language]||wording.title,homeGenitive:profile().reader_names?.[language]||{}}),[wording,initialData,language,title]);// eslint-disable-line react-hooks/exhaustive-deps
 // the feed being opened is asked for before the others
 const opened=feed?.id||'';
 useEffect(()=>{asked.current=opened;if(opened&&later)void later.feed(opened).then(()=>tell(opened))},[opened,later,tell]);
 const labels:Row=useMemo(()=>({...t,status:{verified:t.document,export:t.family,hypothesis:t.familyUncertain,conflict:t.conflict}}),[t]);
 // "me" is who is looking at the tree: from a personal link (#person=…&me=…) or chosen in the panel, remembered in this browser
 const rememberViewer=(pid:string)=>{setViewer(pid);try{readerStorage.setItem('family-me',pid)}catch{}};
 const setMe=(pid:string)=>{
  rememberViewer(pid);
  if(view==='tree'&&(pid||home))go(pid||home);
  else select(pid);
 };
 const [albumOriginal,setAlbumOriginal]=useState<Doc>();
 const [arms,setArms]=useState<ClanSign>();
 const signReturn=useRef<{hash:string;map:boolean}|null>(null);
 const [undo,setUndo]=useState<{name:string}|null>(null);
 useEffect(()=>{if(!undo)return;const timer=setTimeout(()=>setUndo(null),6000);return()=>clearTimeout(timer)},[undo]);
 const [branch,setBranch]=useState(()=>params().get('branch')||'');
 const [time,setTime]=useState(clockAddress);
 const [clockKey,setClockKey]=useState(0);
 const timeNow=useRef(time);
 const writeTime=useCallback((year?:number,from?:number)=>{
  const q=params();
  if(year)q.set('year',String(year));else q.delete('year');
  if(year&&from&&from<=year)q.set('from',String(from));else q.delete('from');
  if(!q.size)q.set('view','tree');
  history.replaceState(history.state,'','#'+q);
  timeNow.current=clockAddress();
  at.current=baseHash();
 },[]);
 const at=useRef<string|null>(null),places=useRef(new Map<number,number>());
 useEffect(()=>{const change=()=>{const q=new URLSearchParams(location.hash.slice(1));setPaper(q.get('paper')||'');const now=baseHash();if(at.current===now)return;at.current=now;
  setBranch(q.get('branch')||'');
  const next=clockAddress(),before=timeNow.current;
  if(next.initialYear!==before.initialYear||next.initialFrom!==before.initialFrom){setTime(next);setClockKey(k=>k+1)}
  timeNow.current=next;
  setOf(q.get('of')||'');setPlace(q.get('place')||'');if(q.has('place'))setPaperMode('places');const p=q.get('person');const m=q.get('me');const v=q.get('view');const f=q.get('feed');if(m)rememberViewer(m);if(f){V('stories');setFeed({id:f,play:q.get('play')==='1',step:Math.max(0,(parseInt(q.get('step')||'1',10)||1)-1)});return}setFeed(null);if(p){const center=q.get('center');select(center||p);setPicked(center?p:'');V('tree');Map_(false);Expand(q.get('details')==='1')}else if(v&&(v==='connection'&&connection||v==='research'&&research?.labels||['tree','stories','world','families','papers','kinship'].includes(v))){if(v==='tree'){select('');setPicked('');Expand(false)}V(v);Map_(false);Find(false)}else{select('');setPicked('');V(!q.size?opening:'tree');Expand(false)}};change();addEventListener('hashchange',change);return()=>removeEventListener('hashchange',change)},[]);// eslint-disable-line react-hooks/exhaustive-deps
 // the place on a page belongs to its history entry: a new step starts at the top, Back returns to where the reader was
 const where=view+'|'+of+'|'+place;
 useEffect(()=>{const keep=()=>{const n=history.state?.n;if(typeof n==='number')places.current.set(n,scrollY)};addEventListener('scroll',keep,{passive:true});return()=>removeEventListener('scroll',keep)},[]);
 useLayoutEffect(()=>{const n=history.state?.n;if(typeof n==='number'){const y=places.current.get(n)??0;requestAnimationFrame(()=>scrollTo(0,y))}else{history.replaceState({...(history.state||{}),n:++entry},'');if(!/(^|[#&])(word)=/.test(location.hash))scrollTo(0,0)}},[where]);
 useEffect(()=>{const key=(e:KeyboardEvent)=>{const el=e.target as HTMLElement;if(el.closest('dialog')||/INPUT|TEXTAREA|SELECT/.test(el.tagName))return;if(e.key==='/'||((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k')){e.preventDefault();Find(true)}};addEventListener('keydown',key);return()=>removeEventListener('keydown',key)},[]);
 useEffect(()=>{if(view!=='kinship')return;const word=new URLSearchParams(location.hash.slice(1)).get('word');if(word)requestAnimationFrame(()=>document.getElementById('word-'+word)?.scrollIntoView())},[view,language]);
 useEffect(()=>{
  document.documentElement.lang=language;
  document.title=view==='world'&&worldText?worldText[language].title+' · '+t.title:t.title;
  const branch=profile().guest&&document.querySelector('#desk-more .desk-colophon');
  if(branch&&branch.textContent!==t.title)branch.textContent=t.title;
 },[language,t.title,view,worldText]);
 const model=useMemo(()=>buildModel(base.data,t),[base]);// eslint-disable-line react-hooks/exhaustive-deps
 const login=profile().guest?'':base.data.identityAliases?.[signedInViewer]||signedInViewer;
 const accountPerson=base.data.presentationAliases?.[login]||login;
 const [everyone,setEveryone]=useState(()=>{try{return readerStorage.getItem('tree-view')==='all'}catch{return false}});
 const personal=useMemo(()=>myLines(model,accountPerson,base.data,t),[model,accountPerson,base,t]);
 const tree=!everyone&&personal||model;
 const mine=tree===model?undefined:tree.familyPeople;
 const words=lineWords[language];
 const shelf=useMemo(()=>mine&&ready?{...data,feeds:myStories(data.feeds,mine)}:data,[data,ready,mine]);
 const people=useMemo(()=>mine?Object.fromEntries(Object.entries(data.people).filter(([pid])=>mine.has(pid))):data.people,[mine,data]);
 const signs=useMemo(()=>clanSigns(base.data.feeds||[],language),[base,language]);
 // The household of a story can be separate from the main tree. Never draw a path between the two.
 const household=useMemo(()=>{
  if(mine || !branch || !isPerson(model.info[branch]) || model.familyPeople.has(branch))return null;
  return buildModel({...base.data,root:branch},t);
 },[model,branch,base,mine]);
 const separate=!!household&&household.familyPeople.has(id)&&!model?.familyPeople.has(id);
 const shownModel=separate?household:tree;
 // the open picture takes the shape of the screen: a wide one spreads the lines out, a phone keeps the natural width
 const overview=useMemo(()=>shownModel&&map?buildOverview(shownModel,{aspect:innerWidth/Math.max(320,innerHeight-200)}):null,[shownModel,map]);
 // the corner picture is wide and low: its lines spread out to fill it
 const mini=useMemo(()=>shownModel&&view==='tree'?buildOverview(shownModel,{aspect:3.4}):null,[shownModel,view]);
 const mapped=shownModel?.clans && mini ? mini.pos.size : shownModel?.familyPeople.size || 0;
 const openMap=useCallback((shown:Set<string>)=>{setVisible(shown);Map_(true)},[]);
 function changeLanguage(value:Language){L(value);try{readerStorage.setItem('family-language',value)}catch{}}
 // Open a person from the papers beside the current tree. Keep that centre in the address for Back and shared links.
 function go(pid:string,details=false,mate?:string){
  if(!model||!isPerson(model.info[pid]))return;
  const nearby=separate&&household.familyPeople.has(pid)&&!model.familyPeople.has(pid);
  const inFamily=(tree.familyPeople.has(pid)||nearby) && !(details && model.unjoined.has(pid));
  const center=inFamily?pid:personId;
  const partner=inFamily?mate:spouse;
  const expanded=details||!inFamily;
  const address=new URLSearchParams({person:pid});
  if(nearby||(!inFamily&&separate))address.set('branch',branch);
  // The wheel and pinch can reach the home person too. Moving the centre
  // of the tree keeps the time window and the way back to the chapter.
  if(view==='tree'){
   const current=params();
   for(const name of ['year','from','story','page']){
    const value=current.get(name);
    if(value)address.set(name,value);
   }
  }
  if(!inFamily&&center)address.set('center',center);
  if(partner)address.set('spouse',partner);
  if(expanded)address.set('details','1');
  Find(false);V('tree');select(center||'');setPicked(inFamily?'':pid);setSelectedSpouse(partner||'');
  location.hash=address.toString();Expand(expanded);
 }
 function switchView(all:boolean){
  if(everyone===all)return;
  setEveryone(all);
  try{readerStorage.setItem('tree-view',all?'all':'mine')}catch{}
  const next=all?model:personal!;
  // Stay at the current person when both pictures contain them.
  if(view==='tree'){
   const center=next.familyPeople.has(personId)?personId:next.homes[0];
   const q=params();
   q.set('person',center);
   for(const key of ['details','center','branch','spouse'])q.delete(key);
   history.replaceState(history.state,'','#'+q);at.current=baseHash();
   select(center);setPicked('');setBranch('');setSelectedSpouse('');Expand(false);
  }else if(view==='papers'&&(of||place))papersOf('');
 }
 function show(v:string){Find(false);if(v===view&&!of&&!place&&!feed){scrollTo({top:0,behavior:'smooth'});return}V(v);setTime({});timeNow.current={};setBranch('');setOf('');setPlace('');setFeed(null);Map_(false);push('#view='+v);at.current=baseHash()}
 // a historical feed opens over the Stories page; the chapter lives in the hash so a link can point at it
 function openFeed(fid:string,step=0){if(!feed)signReturn.current=null;setFeed({id:fid,step});V('stories');push(chapterHash(fid,step));at.current=baseHash()}
 function readSign(sign:ClanSign){
  const hash=location.hash||'#view=tree';
  setArms(undefined);Map_(false);openFeed(sign.feed);
  signReturn.current={hash,map};
 }
 function openSign(sign:ClanSign){if(sign.arms)setArms(sign);else readSign(sign)}
 // a paper lies over whatever was open: closing it, or Back, uncovers the same place
 function openPaper(id:string,list:string[]=[]){if(!paperId)push((location.hash||'#view='+view)+'&paper='+encodeURIComponent(id));else history.replaceState(history.state,'',location.hash.replace(/([#&])paper=[^&]*/,'$1paper='+encodeURIComponent(id)));setPaperList(list);setPaper(id)}
 function closePaper(){if(paperList.length)history.back();else{history.replaceState(history.state,'','#'+(baseHash()||'view='+view));setPaper('')}}
 function papersOf(pid:string){setOf(pid);setPlace('');V('papers');push('#view=papers'+(pid?'&of='+encodeURIComponent(pid):''));at.current=baseHash()}
 function closeFeed(){
  const back=signReturn.current;
  signReturn.current=null;
  setFeed(null);history.replaceState(history.state,'',back?.hash||'#view=stories');
  if(back){dispatchEvent(new HashChangeEvent('hashchange'));Map_(back.map)}else at.current=baseHash();
 }
 const papers=useMemo(()=>pages&&ready?pages.collectPapers(data,model,language,!!profile().guest):[],[data,model,language,ready,pages]);
 const albumPapers=useMemo(()=>mine?papers.flatMap(p=>{
  const people=p.people.filter(id=>mine.has(id));return people.length?[{...p,people}]:[];
 }):papers,[papers,mine]);
 const paperPlaces=useMemo(()=>new Set(papers.flatMap(p=>p.place?[p.place]:[])),[papers]);
 const paperBy=useMemo(()=>{const m=new Map<string,Paper>();for(const x of papers){m.set(x.id,x);for(const k of [...x.ids,x.page,x.full,x.thumb,x.photoOriginal])if(k&&!m.has(k))m.set(k,x)}for(const [sid,s] of Object.entries<Row>(initialData.sources||{})){const x=m.get(sid);if(x)for(const k of [s.asset,...Object.values<string>(s.assetIn||{})])if(k&&!m.has(k))m.set(k,x)}return m},[papers,initialData,ready]);// eslint-disable-line react-hooks/exhaustive-deps
 if(!data||!model)return <main className="loading">{t.opening}</main>;
 const connected=tree.familyPeople;
 const home=tree.homes[0];const resolveViewer=(pid:string)=>data.identityAliases?.[pid]||pid;
 const resolvePerson=(pid:string)=>{const canonical=resolveViewer(pid);return data.presentationAliases?.[canonical]||canonical};
 const resolvedId=resolvePerson(id), requested=resolvePerson(picked||id);
 const start=profile().guest?'':resolveViewer(viewer||'');
 const me=profile().guest?'':viewer===null?resolveViewer(initialData.defaultViewer||initialData.narrator||''):isPerson(model.info[start])?start:'';
 const personId=separate||connected.has(resolvedId)?resolvedId:mine?home:connected.has(start)?start:home;
 const spouse=personId?treeSpouse(tree,personId,resolveViewer(selectedSpouse)):undefined;
 const panelId=isPerson(model.info[requested])?requested:personId;
 const outside=!!mine&&!mine.has(panelId) || panelId!==personId && model.unjoined.has(panelId);
 const row=(pid:string,kin?:string)=>{const i=model.info[pid];if(!isPerson(i))return null;const tone=model.tone(pid);const line=[kin,data.people[pid]?.disambiguator?.[language],lifeLabel(i,t,language)||i.note,placeLabel(i,t)].filter(Boolean).join(' · ');return <button key={pid} className="person-row" onClick={()=>go(pid)}><span className={'av'+(tone?.kin?' line-kin':'')} style={tone?{background:tone.color}:undefined}>{i.name.slice(0,1)}</span><span><strong>{i.short}{i.story&&<i className="st-dot" title={t.hasStory} aria-label={t.hasStory}/>}</strong>{i.maidenShown&&<small className="maiden" title={t.maidenLabel}>{i.maidenShown}</small>}{line&&<small>{line}</small>}</span></button>};
 // who this person is: from the viewer when chosen, otherwise from the two home people
 const kinOf=(pid:string)=>{const from=me&&model.info[me]?me:'';const r=from&&from!==pid?model.relation(from,pid):null;if(r){const note=kinNote(r,language);return relationPhrase(r,labels,language)+(note?': '+note:'')}const k=model.kinship(pid)[0];return k?kinPhrase(k,labels,language):''};
 // pictures attached to people: family photographs, gravestones and the editorial period pictures from the stories
 const album=view==='papers'?(()=>{const byPic=new Map<string,{asset:string;title:string;people:string[];grave:boolean}>();for(const p of Object.values<Row>(people)){for(const m of p.media||[]){if(!m.photo||!m.asset||m.cardOnly)continue;const e=byPic.get(m.asset)||byPic.set(m.asset,{asset:m.asset,title:m.title||'',people:[],grave:m.type==='grave'||GRAVE.test(m.title||'')}).get(m.asset)!;if(!e.people.includes(p.id))e.people.push(p.id)}}return [...byPic.values()]})():[];
 const period=view==='papers'?(()=>{const seen=new Set<string>();const out:{asset:string;caption:string;person:string;original?:Picture}[]=[];for(const p of Object.values<Row>(people))for(const s of p.illustrations||[]){if(!s.asset||seen.has(s.asset))continue;seen.add(s.asset);const [original]=s.kind!=='document-scan'&&s.photo!==false?model.portraitsFor(s.asset,s.record,s.subjects,[p.id]):[];out.push({asset:original?.ours?.asset||s.asset,caption:inLanguage(s.caption,language),person:p.id,original})}return out})():[];
 const openPrint=(pair:Picture,title:string)=>setAlbumOriginal({sid:pair.asset,asset:pair.asset,title,photo:true});
 const albumGrid=(items:typeof album)=><div className="album">{items.flatMap(a=>{
  const title=a.people.map(p=>model.info[p].short).join(', ')||a.title;
  const prints=model.portraitsFor(a.asset,undefined,[],a.people);
  if(prints.length)return prints.map(pair=><button key={pair.ours!.asset} onClick={()=>openPrint(pair,title)} aria-label={title+' · '+t.feedRealTab}>
   <img src={pair.ours!.asset} alt={inLanguage(pair.ours?.caption,language)} loading="lazy"/><p>{title}</p></button>);
  return <button key={a.asset} onClick={()=>a.people[0]&&go(a.people[0])}><img src={a.asset} alt={title} loading="lazy"/><p>{title}</p></button>;
 })}</div>;
 // Most families can show the tabs without assembling the news and the two albums.
 const stories=(shelf.feeds||[]).some((f:Feed)=>f.chapters?.length)||Object.values(tree.info).some(p=>p.story&&!p.placeholder);
 const updates=pages&&(view==='stories'||!stories)?pages.storyUpdates(shelf,tree,albumPapers,labels,language,go,openFeed,openPaper):[];
 const hasStories=stories||updates.length>0;
 const hasPhotos=album.length>0||period.length>0;
 const hasPapers=!ready?!!initialData.parts?.papers:albumPapers.length>0||Object.values<Row>(people).some(p=>
  p.media?.some((m:Row)=>m.photo&&m.asset&&!m.cardOnly)||p.illustrations?.some((s:Row)=>s.asset));
 const currentView=(view==='stories'&&!hasStories||view==='papers'&&!hasPapers||view==='world'&&ready&&!data.worldMap||view==='kinship'&&!kinshipLexicon(language))?'tree':view;
 // the lower row holds the places a reader comes for; whatever is empty in this family is not there
 const tabs:[string,string][]=[['tree',t.tree],...(hasStories?[['stories',t.stories] as [string,string]]:[]),...(hasPapers?[['papers',t.papers] as [string,string]]:[])];
 // a desk lists the quieter places itself, together with its own pages
 const quiet:[string,string][]=document.getElementById('desk-more')?[]:[['families',t.families],...(worldText&&data.worldMap?[['world',worldText[language].nav] as [string,string]]:[])];
 if(connection)quiet.unshift(['connection',guestTitle(language)]);
 // a page of stories, papers or places told before its part has come waits as the whole reader does on opening
 const waiting=(!ready||!pages)&&['stories','papers','world'].includes(currentView);
 const familyTitle=profile().guest?t.title:familyHeading(t.title,model.homes.map(h=>model.info[h]?.surnameKey));
 return <div className={'shell v-'+currentView} data-feedback-screen={finding?'search':currentView}>
  <PageTop title={familyTitle} home={siteURL('#view=tree')} onHome={()=>go(home)} notice={profile().family.fictional?t.fictionalDemo:undefined} navigation={<nav className="tabs-top" aria-label={t.title}>{tabs.map(([k,l])=><button className={currentView===k?'active':''} key={k} onClick={()=>show(k)}>{l}</button>)}</nav>} search={<SearchButton open={finding} label={t.find} onClick={()=>Find(!finding)}/>} language={profile().family.languages.length>1?<LanguagePicker languages={profile().family.languages} language={language} label={t.language} onChange={changeLanguage}/>:undefined}
   more={t.moreMenu} moreItems={<>{quiet.map(([k,l])=><a key={k} href={'#view='+k} onClick={e=>{e.preventDefault();show(k)}}>{l}</a>)}{profile().family.languages.length>1&&<label className="page-more-language">{t.languageWord}<LanguagePicker names languages={profile().family.languages} language={language} label={t.language} onChange={changeLanguage}/></label>}</>}/>
  {personal&&<div className="line-switch" role="group" aria-label={t.tree}>
   {words.slice(0,2).map((text,i)=><button key={i} aria-pressed={everyone===!!i} onClick={()=>switchView(!!i)}>{text}</button>)}
  </div>}
  {finding&&<SearchSheet mine={mine} others={words[2]} data={data} model={model} row={id=>row(id,kinOf(id))} labels={labels} onClose={()=>Find(false)}/>}
  {currentView==='tree'&&<TreeTime key={clockKey} {...time} onTime={writeTime}>
  {(personId||panelId)&&<div className="tree-body">
   {personId&&<TreeStage model={tree} me={me} branch={separate} story={storyLink(params(),data.feeds||[],language)} id={personId} spouse={spouse} go={(pid,mate)=>go(pid,false,mate)} labels={labels} onVisible={map?setVisible:undefined} signs={signs} openSign={openSign}>
    {shown=>mini&&<MiniMap ov={mini} model={shownModel!} visible={shown} center={personId} onOpen={openMap} label={t.map} caption={`${mapped} ${plural(mapped,labels.personsForms,language)}`}/>}
   </TreeStage>}
   {panelId&&!PersonPanel&&<aside className={'panel'+(expanded||outside?' open':'')} aria-busy="true">
    <div className="panel-peek"><button className="peek" aria-expanded={expanded||outside} onClick={()=>outside?go(personId):Expand(!expanded)}><span className="grab"/>
     <span className="av">{model.info[panelId].short.slice(0,1)}</span>
     <span className="who"><strong>{model.info[panelId].short}</strong><small>{lifeLabel(model.info[panelId],t,language)}</small></span><span className="chev">{expanded||outside?'▾':'▴'}</span>
    </button></div><div className="body"><header><h2>{model.info[panelId].short}</h2></header>{t.opening}</div>
   </aside>}
   {panelId&&PersonPanel&&<PersonPanel returnTo={outside?personId:undefined} data={data} model={model} id={panelId} spouse={panelId===personId?spouse:undefined} go={go} labels={labels} language={language} expanded={expanded||outside} setExpanded={v=>outside&&!v?go(personId):Expand(v)} me={me} setMe={setMe} openFeed={openFeed} papers={papers} openPaper={openPaper} papersOf={papersOf} ready={ready} keeper={initialData.parts?.keepers?.includes(panelId)}/>}
  </div>}
  {map&&overview&&<OverviewDialog ov={overview} model={shownModel!} visible={visible} center={personId} go={(pid,details,mate)=>{if(pid!==personId&&!model.unjoined.has(pid))setUndo({name:model.info[personId].short});go(pid,details,mate)}} onClose={()=>Map_(false)} labels={labels} language={language} me={me} signs={signs} openSign={openSign}/>}
  </TreeTime>}
  {waiting&&!feed&&<section className="page"><p className="loading">…</p></section>}
  {undo&&!map&&currentView==='tree'&&<button className="person-undo" onClick={()=>{history.back();setUndo(null)}}>← {t.backToPerson.replace('{name}',undo.name)}</button>}
  {currentView==='connection'&&connection&&<GuestKin connection={connection} model={model} go={go} labels={labels} language={language} research={research}/>}
  {currentView==='research'&&research&&GuestResearch&&ready&&<GuestResearch research={research} model={model} go={go} language={language}/>}
  {currentView==='stories'&&ready&&Stories&&<Stories data={shelf} model={tree} go={go} labels={labels} language={language} openFeed={openFeed} updates={updates}/>}
  {currentView==='world'&&ready&&WorldMap&&<WorldMap atlas={data.worldMap} language={language} go={go} openFeed={openFeed} feeds={data.feeds||[]} paperPlaces={paperPlaces} papersLabel={labels.papers} name={pid=>model.info[pid]?.short}/>}
  {feed&&FeedViewer&&(()=>{const f=(data.feeds||[]).find((x:Feed)=>x.id===feed.id);if(f&&(drawing||later&&!told.has(f.id)))return <div className="feed-viewer" aria-busy="true"><div className="feed-head"><small>{inLanguage(f.title,language)}</small><button className="feed-x" aria-label={t.close} onClick={closeFeed}>×</button></div></div>;const ep=f&&feed.play&&getEpisode(f.chapters[feed.step]),Game=ep&&ep.kind==='valley'?Expedition:ep&&ep.kind==='meadow'?Meadow:Workshop;if(f&&ep)return <Suspense fallback={<div className="feed-viewer" aria-busy="true"/>}>
   <Game back={chapterHash(feed.id,feed.step)} key={feed.id+feed.step} feed={f} step={feed.step} language={language} labels={labels} model={model}/>
  </Suspense>;
  return f?<FeedViewer feed={f} step={feed.step} setStep={n=>openFeed(f.id,n)} onClose={closeFeed} go={go} model={model} labels={labels} language={language} changeLanguage={changeLanguage} me={me} setMe={profile().guest?undefined:setMe} paper={href=>paperBy.get(href)?.id} openPaper={openPaper} sheetFor={(record,asset)=>data.markedSheets?.records?.[record]?.[asset.startsWith('/')?asset.slice(1):asset]}/>:null})()}
  {currentView==='kinship'&&<KinshipWords model={model} me={me} language={language} go={go}/>}
  {view==='families'&&Families&&<Families data={data} model={tree} connected={connected} go={go} labels={labels} language={language} row={row} signs={signs} openSign={openSign}/>}
  {currentView==='papers'&&ready&&Papers&&<Papers papers={of&&!mine?.has(of)?papers:albumPapers} model={model} me={me} labels={labels} language={language} mode={paperMode} setMode={m=>{setPaperMode(m);scrollTo({top:0})}} of={of} place={place} placeNames={data.placeNames} open={openPaper} show={papersOf} go={go} photos={hasPhotos?<div className="photos">
   {album.some(a=>!a.grave)&&<><h2 className="album-head">{t.photosReal}</h2>{albumGrid(album.filter(a=>!a.grave))}</>}
   {period.length>0&&<><h2 className="album-head">{t.photosPeriod}</h2><p className="lead">{t.photosPeriodHint}</p><div className="album period">{period.map(a=><button key={a.asset} onClick={()=>a.original?openPrint(a.original,a.caption):go(a.person,true)} aria-label={a.original?a.caption+' · '+t.feedRealTab:undefined}>{/* eslint-disable-next-line @next/next/no-img-element */}<img src={a.asset} alt={a.caption} loading="lazy"/><p>{a.caption}<small>{model.info[a.person]?.short}</small></p></button>)}</div></>}
   {album.some(a=>a.grave)&&<><h2 className="album-head">{t.photosGraves}</h2>{albumGrid(album.filter(a=>a.grave))}</>}
  </div>:undefined}/>}
  {albumOriginal&&Lightbox&&<Lightbox docs={[albumOriginal]} index={0} setIndex={()=>{}} onClose={()=>setAlbumOriginal(undefined)} labels={labels}/>}
  {arms?.arms&&<ClanArms item={arms.arms} language={language} close={()=>setArms(undefined)} read={()=>readSign(arms)} closeLabel={t.close} readLabel={t.feedOpen}/>}
  {paperId&&PaperView&&paperBy.get(paperId)&&<PaperView key={paperId} paper={paperBy.get(paperId)!} list={paperList.map(id=>paperBy.get(id)).filter((x):x is Paper=>!!x)} step={id=>openPaper(id,paperList)} onClose={closePaper} go={go} model={model} me={me} labels={labels} language={language}/>}
  <nav className="tabs-bottom" aria-label={t.title}>{tabs.map(([k,l])=><button className={currentView===k?'active':''} key={k} onClick={()=>show(k)}><Icon name={k}/>{l}</button>)}</nav>
 </div>
}
