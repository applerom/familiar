'use client';
import {locales} from '../languages';
import {EpisodeList} from '../episodes';
import {profile,feedbackEnabled,inLanguage} from '../reader-profile';
import {SecondWay} from './second-way';
import {useEffect,useMemo,useRef,useState} from 'react';
import {createPortal} from 'react-dom';
import {isListed,genitive,humanText,kinPhrase,relationPhrase,lifeLabel,placeLabel,lifeFactText,translated,DOCUMENT_NAME_TYPES,type Model,type Row,type Slot} from './model';
import {kinshipTerm} from './kinship';
import {KinshipExplanation} from '../kinship-words';
import {PaperTile,pictured,type Paper} from '../papers';
import Feedback from './feedback';
import OwnerNotes,{cardWords} from './owner-notes';
import {confirmationText} from './confirmation';
import Lightbox,{type Doc} from './lightbox';
import {Face,region} from './portrait';
import {storyParts,storyText} from '../stories';
import {FeedFigure,tr,type Feed} from '../feed';
import {KeepsakeFigure} from '../keepsake';
import {plural,type Language} from '../i18n';
import {cited} from '../guest-research';
import {proseLinks} from '../prose-links';
const PLACEHOLDER=/Źródło/;// the projection replaces internal source titles with a trilingual placeholder; such sources stay uncounted and unlinked
const weight=(n:number,language:Language)=>new Intl.NumberFormat(language,{style:'percent',maximumFractionDigits:0}).format(n);
const pairedPhoto=(s:Row)=>['photo-restoration','photo-treatment'].includes(s.ours?.kind||s.kind);
// Start with an unprompted look at the print. A colour interpretation can be
// inspected, but a reader's selection here never records an identification.
const drawingLabel=locales('person-panel.drawingLabel',{ru:'Реконструкция',pl:'Rekonstrukcja',en:'Reconstruction',sv:'Rekonstruktion'});
function PictureQuestion({frame,language,original,open}:{frame:Row;language:Language;original:string;open:(i:number)=>void}){
 const [painted,setPainted]=useState(false);
 const drawing=frame.ours;
 const title=tr(drawing.caption,language);
 const version=drawingLabel[language];
 return <figure className="picture-question">
   <h3>{title}</h3>
   <div role="group" aria-label={title}>
    <button aria-pressed={!painted} onClick={()=>setPainted(false)}>{original}</button>
    <button aria-pressed={painted} onClick={()=>setPainted(true)}>{version}</button>
   </div>
   <button className="question-zoom" onClick={()=>open(painted?1:0)}>
    <img key={String(painted)} src={painted?drawing.asset:frame.asset} alt={painted?version+' · '+title:tr(frame.caption,language)} loading="lazy"/>
   </button>
   <figcaption>{painted?tr(drawing.disclosure,language):tr(frame.caption,language)}
     {!painted&&<small>{frame.credit}</small>}
   </figcaption>
 </figure>;
}
function familyWord(f:Row,language:Language){
 if(typeof f.toldBy!=='string')return '';
 const label=locales('person-panel.familyWord.label',{ru:'Рассказ родного',en:'Told by the family',pl:'Z opowieści rodzinnej',sv:'Berättat av familjen'})[language];
 return [label,f.toldBy].filter(Boolean).join(' · ');
}
function Fact({f,data,labels,subject,language,own,open:openPaper}:{f:Row;data:Row;labels:Row;subject:string;language:Language;own:Paper[];open:(id:string)=>void}){
 const tone=f.scope==='search'?'search':f.status;
 const pics=own.filter(x=>x.thumb&&x.ids.some(sid=>(f.sources||[]).includes(sid)));
 const label=(f.label||'').replace(/\s*из (дерева|экспорта)$/i,'').replace(/^Память семьи$/i,'');const linked=(f.sources||[]).some((sid:string)=>{const s=data.sources[sid];return s&&!PLACEHOLDER.test(s.title||'')&&(s.asset||s.url)});
 return <article className={'fact '+tone}>
  {label&&<h4><i className={'tone '+tone} aria-hidden="true"/>{label}</h4>}
  {typeof f.weight==='number'&&<small className="note">{cardWords(language).reading} · {weight(f.weight,language)}</small>}
  <p>{cited(f.citations,humanText(f.text,language))}</p>
  {familyWord(f,language)&&<p className="note">{familyWord(f,language)}</p>}
  {f.basis&&<p className="note">{proseLinks(translated(f.basis,language))}</p>}
  {pics.length>0&&<div className="fact-pics">{pics.slice(0,4).map(x=><button key={x.id} onClick={()=>openPaper(x.id)} aria-label={x.title}>{/* eslint-disable-next-line @next/next/no-img-element */}<img src={x.thumb} alt="" loading="lazy"/></button>)}</div>}
  {linked&&<div className="source-links">{(f.sources||[]).map((sid:string)=>{const s=data.sources[sid];return s&&!PLACEHOLDER.test(s.title||'')?own.some(x=>x.ids.includes(sid))?<button className="link" key={sid} onClick={()=>openPaper(sid)}>{s.title||labels.source}</button>:<a key={sid} href={s.asset||s.url||undefined}>{s.title||labels.source}</a>:null})}</div>}
  {f.eventKey&&feedbackEnabled()&&<Feedback subject={subject+':fact:'+f.eventKey} language={language} label={labels.correctEvent}/>}
 </article>
}
const COV_WORD:Record<string,string>={found:'covOutFound',read:'covRead','zero-controlled':'covOutZero','zero-uncontrolled':'covOutUnchecked',gap:'covOutGap',unrecorded:'covOutUnrecorded'};
/** "Where we looked": the host's private line on a card, told in plain words; the ledger itself stays in the investigation. */
function Coverage({c,labels,language}:{c:Row;labels:Row;language:Language}){
 const line=[`${labels.covLooked} ${c.searched} ${plural(c.searched,labels.covSources,language)}`,c.found>0?`${labels.covFound} ${c.found}`:''].filter(Boolean).join(' · ');
 return <section className="coverage"><h4>{labels.covTitle}</h4><p>{line}</p>
  {c.sources?.length>0&&<ul className="cov-list">{c.sources.map((s:Row)=><li key={s.id}><b>{s.title}</b><small>{labels[COV_WORD[s.outcome]||'covOutUnrecorded']}</small></li>)}</ul>}
  {c.never?.length>0&&<p>{labels.covNever}: {c.never.map((n:Row)=>n.title).join(' · ')}</p>}
 </section>
}
// The life and the papers lead. Grounds are collected at the end of the card.
export default function PersonPanel({returnTo,data,model,id,spouse,go,labels,language,expanded,setExpanded,me,setMe,openFeed,papers,openPaper,papersOf,ready=true,keeper=false}:{returnTo?:string;ready?:boolean;keeper?:boolean;papers:Paper[];openPaper:(id:string,list:string[])=>void;papersOf:(id:string)=>void;data:Row;model:Model;id:string;spouse?:string;go:(id:string)=>void;labels:Row;language:Language;expanded:boolean;setExpanded:(v:boolean)=>void;me:string;setMe:(id:string)=>void;openFeed?:(id:string,step?:number)=>void}){
 const p=data.people[id];const info=model.info[id];const [lb,setLb]=useState<number|null>(null);const [pick,setPick]=useState(false);const [meQuery,setMeQuery]=useState('');
 const name=model.familyName(id,spouse);
 const home=p.namePresentation?.homeName;
 const atHome={ru:'Дома',pl:'W domu',en:'At home',sv:'Hemma',be:'Дома',uk:'Удома'}[language];
 const root=useRef<HTMLElement>(null);
 // a new person starts at the top of the card, on the desktop column and in the phone sheet alike
 useEffect(()=>{setLb(null);setPick(false);setMeQuery('')},[id]);
 // the phone sheet keeps its scroll offset while folded, so the reset runs again when it opens
 useEffect(()=>{const el=root.current;if(el){el.scrollTop=0;const body=el.querySelector<HTMLElement>('.body');if(body)body.scrollTop=0}},[id,expanded]);
 // who is looking: relations are counted from that person; without a choice they are counted from the two home people
 const rel=me&&model.info[me]?model.relation(me,id):null;
 const kinWord=rel&&rel.kind!=='self'?kinshipTerm(rel,language)?.word:'';
 const askKin=kinWord&&(['ru','pl','be','uk'].includes(language)?genitive(kinWord,language):kinWord);
 const reportedKin=(p.reportedKinship||[]).filter((k:Row)=>k.viewer===me).map((k:Row)=>translated(k.text,language));
 const meNeedle=meQuery.trim().toLocaleLowerCase();
 const meHits=meNeedle?Object.values(model.info).filter(i=>!i.hidden&&model.familyPeople.has(i.id)&&(i.name+' '+i.short).toLocaleLowerCase().includes(meNeedle)).sort((a,b)=>(b.birth??0)-(a.birth??0)).slice(0,8):[];
 const shownName=[info.fullName,p.name,p.namePresentation?.full];
 const facts:Row[]=(p.facts||[]).filter((f:Row)=>f.text&&!shownName.includes(f.text));
 const labelsByEvent={...cardWords(language).events,death:labels.deathEvent};
 const lifeEvents=[...new Set<string>((p.events||[]).flatMap((event:Row)=>{
  const label=(labelsByEvent as Row)[event.type||({BIRT:'birth',DEAT:'death',BAPM:'baptism',BAPTISM:'baptism',BURI:'burial',MARR:'marriage',RESI:'residence'} as Row)[event.tag]];
  if(!label||['hypothesis','conflict','possible','candidate'].includes(event.status)||event.tag==='BIRT'||event.type==='birth')return [];
  const content=[event.tag==='DEAT'||event.type==='death'?'':humanText(event.date,language),translated(event.place,language)].filter(Boolean).join(' · ');
  return content?[label+' · '+content]:[];
 }))];
 // the person's own papers first; a paper that names somebody else and only mentions this person follows
 const own=useMemo(()=>{
  const stem=(pid:string)=>{const n=(model.info[pid]?.givenName||model.info[pid]?.short.split(' ')[0]||'').toLocaleLowerCase();return n.length>4?n.slice(0,-1):n};
  const names=(x:Paper,pid:string)=>{const k=stem(pid);return k.length>2&&x.title.toLocaleLowerCase().includes(k)};
  const rank=(x:Paper)=>names(x,id)?0:x.people.some(o=>o!==id&&names(x,o))?2:1;
  const mine=papers.filter(x=>x.people.includes(id));
  return pictured([0,1,2].flatMap(r=>mine.filter(x=>rank(x)===r)))},[papers,id,model]);const openOwn=(sid:string)=>openPaper(sid,own.map(x=>x.id));
 const photos:Doc[]=useMemo(()=>(p.media||[]).filter((m:Row)=>m.asset&&m.photo&&!pairedPhoto(m))
  .sort((a:Row,b:Row)=>Number(a.type==='grave')-Number(b.type==='grave')).map((m:Row):Doc=>({sid:m.sid,title:m.title||'',reading:translated(m.description,language),asset:m.asset,photo:true,crop:region(m.crop)})),[p,language]);
 // A story may have a simple part first and details after a line of dashes; illustrations are period pictures, not family documents.
 const paired=[...(p.illustrations||[]),...(p.media||[])].filter(s=>pairedPhoto(s)&&(!info.portrait?.pair||s.ours?.asset!==info.portrait.pair.ours?.asset));
 const question=info.pictureQuestion;
 const pics:Doc[]=useMemo(()=>(p.illustrations||[]).filter((s:Row)=>s.asset&&s!==question&&!pairedPhoto(s)).map((s:Row,i:number)=>({sid:'ill:'+i,title:[inLanguage(s.caption,language),s.credit].filter(Boolean).join(' · '),asset:s.asset,photo:true,href:s.url,hrefLabel:labels.storyPicSource})),[p,language,labels,question]);
 const portrait=info.portrait;
 const portraitTitle=tr(portrait?.title,language);
 const original=portrait?.original;
 const lead:Doc[]=portrait&&!photos.some(d=>d.sid===portrait.sid)?[{
  sid:portrait.sid,title:original?[tr(original.caption,language),original.credit].filter(Boolean).join(' · '):portraitTitle,
  asset:original?.asset||portrait.asset,photo:true,crop:original?undefined:portrait.crop
 }]:[];
 const viewer=[...lead,...photos,...pics];
 const questionIndex=viewer.length;
 if(question) viewer.push(
  {sid:'print:'+id,asset:question.asset,title:[tr(question.caption,language),question.credit].filter(Boolean).join(' · '),photo:true},
  {sid:'drawing:'+id,asset:question.ours.asset,originalAsset:question.asset,title:drawingLabel[language]+' · '+tr(question.ours.caption,language),reading:tr(question.ours.disclosure,language),photo:true}
 );
 const openFace=()=>setLb(Math.max(0,viewer.findIndex(d=>d.sid===portrait?.sid)));
 const face=(cls:string)=>portrait?<button className={'card-face '+cls} onClick={openFace} aria-label={original?labels.feedRealTab:labels.photos+': '+portraitTitle}><Face key={portrait.asset} portrait={portrait} alt={info.short}/></button>:question?
  <button className={'card-face face-question '+cls} aria-label={tr(question.ours.caption,language)} onClick={()=>setExpanded(true)}>
    <img src={question.ours.treeIcon||question.ours.asset} alt=""/>
  </button>:null;
 const {slots,extra,versions}=model.parents(id);const origin=(s:Slot)=>s.link?.type==='possible_ancestor';
 const parents=slots.filter(s=>s&&!s.gap&&!s.weak&&!origin(s)) as Slot[];const leads=slots.filter(s=>s&&(s.gap||s.weak||origin(s))) as Slot[];const downs=model.descendantsBelow(id);
 // a possible ancestor across generations nobody has found yet: the recorded number or range of the missing ones
 const gapText=(s:Slot)=>{const lo=s.link?.missing??s.gap??0,hi=s.link?.missing_max??lo;return String(labels.lineGap||'{n}').replace('{n}',hi>lo?`${lo}–${hi}`:String(lo))};
 const linked=leads.filter(s=>s.link&&translated(s.link.basis||s.link.text,language));
 const identities:Row[]=p.probableIdentities||[];
 const possible=identities.filter(x=>data.presentationAliases?.[x.alias]===id);
 const sameAs=identities.filter(x=>x.basis);
 const spouses=model.spouses(id),kids=model.children(id),sibs=model.siblings(id),spouseLink=(s:string)=>model.spouseConnection(id,s),others=data.associations?.filter((a:Row)=>(a.from===id||a.to===id)&&a.type!=='sibling'&&a.type!=='spouse').map((a:Row)=>({id:a.from===id?a.to:a.from,label:a.label,status:a.status}))||[];
 const leading=p.cardPresentation?.leadingKin;
 const defaultParents=parents.map(slot=>slot.id), parentIds:string[]=(leading?.parents??defaultParents).filter((pid:string)=>!versions.some(s=>s.id===pid));
 const spouseIds:string[]=leading?.spouses??spouses;
 const childIds:string[]=(leading?.children??kids).filter((pid:string)=>!model.parents(pid).versions.some(s=>s.id===id));
 const childTies=new Map(childIds.map(pid=>[pid,model.childConnections(pid,id,spouse)]));
 const tentative=(s:Slot)=>s.status==='hypothesis'||!model.firmParent(s);
 const kinHint=(s:Slot)=>[labels.assumption,typeof s.weight==='number'?weight(s.weight,language):''].filter(Boolean).join(' · ');
 const parentReadings=[...parents,...extra,...versions].filter(tentative).map(s=>({relative:s.id,slot:s}));
 const childReadings=[...childTies].flatMap(([pid,ties])=>ties.filter(tentative).map(slot=>({relative:pid,slot})));
 const kinGrounds=[...parentReadings,...childReadings].flatMap(({relative,slot})=>{
  const basis=translated(slot.link?.basis||slot.link?.text,language);
  const sources=[...new Set(slot.sources||[])].filter(sid=>data.sources[sid]?.title&&!PLACEHOLDER.test(data.sources[sid].title));
  return basis||sources.length?[{relative,slot,basis,sources}]:[];
 });
 const alternatives=[...new Set<string>([
  ...defaultParents.filter(pid=>!parentIds.includes(pid)),...spouses.filter(pid=>!spouseIds.includes(pid)),...kids.filter(pid=>!childIds.includes(pid)),
 ])];
 const kin=model.kinship(id).map(k=>kinPhrase(k,labels,language));const {simple,more}=storyParts(storyText(p.story,language));
 const chip=(pid:string,hyp=false,hint='')=>{
  const relative=model.info[pid];
  if(!isListed(relative))return null;
  const dates=lifeLabel(relative,labels,language);
  const line=[dates,hint].filter(Boolean).join(' · ');
  return <button key={pid} className={'chip'+(hyp?' hyp':'')} onClick={()=>go(pid)}>
   <b className={relative.unnamed?'unnamed':undefined}>
    {relative.short}{relative.maidenShown&&<small className="maiden" title={labels.maidenLabel+': '+relative.maidenShown}> ({relative.maidenShown})</small>}
    {relative.story&&<i className="st-dot" title={labels.hasStory} aria-label={labels.hasStory}/>}
   </b>
   {line&&<small>{line}</small>}
  </button>;
 };
 const group=(title:string,items:React.ReactNode[])=>items.some(Boolean)?<section className="group"><h3>{title}</h3><div className="chips">{items}</div></section>:null;
 // chapters of the historical feeds where this person appears: the first chapter of each feed that names them
 const feedHits=((data.feeds||[]) as Feed[]).map(f=>({feed:f,step:f.chapters.findIndex(c=>c.person===id||(c.people||[]).includes(id))})).filter(h=>h.step>=0);
 const tone=model.tone(id);
 const line=[lifeLabel(info,labels,language),placeLabel(info,labels)].filter(Boolean).join(' · ');
 const paras=(t:string)=>t.split(/\n{2,}/).map((x,i)=><p key={i}>{x}</p>);
 // how we know: the confirmation, the combined sources behind a probable link, the card notes and the basis of the dates
 const titles=info.growth.confirmed.map(sid=>data.sources[sid]?.title).filter(Boolean).join(' · ');
 const confirmation=info.confirmation&&info.confirmation.level!=='mention'?confirmationText(titles?{...info.confirmation,basis:{[language]:titles}}:info.confirmation,language):'';
 const connection=translated(p.cardPresentation?.connectionNote,language),dateBasis=translated(p.cardPresentation?.dateBasis,language);
 // how a document spelled the name (the old orthography, the case of the act, Latin): with its document, in "More"
 const writtenForms=new Map<string,Set<string>>();
 const nameForm=(name:string)=>name.normalize('NFC').trim().replace(/\s+/g,' ');
 for(const n of p.names||[]){
  if(!DOCUMENT_NAME_TYPES.includes(n.type)||typeof n.display!=='string')continue;
  const name=nameForm(n.display);
  if(!name||name===info.fullName||name===info.short)continue;
  const sources=writtenForms.get(name)||new Set<string>();
  for(const sid of n.provenance||[])sources.add(sid);
  writtenForms.set(name,sources);
 }
 const writtenNames=[...writtenForms].map(([name,sources])=>[name,[...new Set([...sources]
  .map(sid=>data.sources[sid]?.title).filter(t=>t&&!PLACEHOLDER.test(t)))]] as const);
 const details=facts.filter(f=>{
  const sources=f.text&&!f.eventType&&!f.basis?writtenForms.get(nameForm(f.text)):undefined;
  return !sources||!f.sources?.length||!f.sources.every((sid:string)=>sources.has(sid));
 }).map(f=>f.eventType==='birth'&&f.sources?.some((sid:string)=>data.sources[sid]?.kind==='gedcom')
  ?{...f,label:labels.birthInExport}:f);
 // what was told or read stays on record beside the reading the card tells; what the family declined is not told again
 const amended:Row[]=(p.amendments||[]).filter((a:Row)=>a.state!=='declined');
 const hasEvidence=!!(amended.length||confirmation||kinGrounds.length||connection||dateBasis||linked.length||sameAs.length||writtenNames.length||info.connectorBasis||info.note||info.alt||p.summary);
 const incompleteName=!(p.names||[]).some((n:Row)=>n.given&&n.surname);
 const keepsakes=new Map(((data.feeds||[]) as Feed[]).flatMap(feed=>feed.chapters)
  .flatMap(chapter=>chapter.keepsakes||[]).filter(item=>item.owners.includes(id))
  .map(item=>[item.asset,item] as const));
 // The map's estimated position alone tells no story about this person.
 const kinOnly=ready&&model.clans&&!line&&!simple&&!more&&!p.storyMore&&!own.length&&!viewer.length&&
  !paired.length&&!keepsakes.size&&!feedHits.length&&!p.events?.length&&!details.some(f=>f.status!=='hypothesis');
 if(info.hidden)return <aside ref={root} data-feedback-person={id} data-feedback-person-label={labels.hiddenPerson}
  className={'panel private-panel'+(expanded?' open':'')} aria-live="polite">
  <div className="panel-peek"><button className="peek" onClick={()=>setExpanded(!expanded)} aria-expanded={expanded}>
   <span className="grab" aria-hidden="true"/><span className="who"><strong>{labels.hiddenPerson}</strong>
    {line&&<small>{line}</small>}</span><span className="chev">{expanded?'▾':'▴'}</span>
  </button></div>
  <div className="body">
   <header><h2>{labels.hiddenPerson}</h2>{line&&<p className="life">{line}</p>}</header>
   <p>{labels.hiddenNote}</p>
   {feedbackEnabled()&&<div className="card-actions"><Feedback subject={id} language={language}/></div>}
  </div>
 </aside>;
 const guestNote=model.lineOnly.has(id)?labels.lineOnly:model.unjoined.has(id)?labels.unjoined:
  model.guestAncestor===id?labels.guestStart:kinOnly?labels.kinOnly:'';
 return <aside ref={root} data-feedback-person={id} data-feedback-person-label={name.name} data-ask-kin={askKin||undefined} className={'panel'+(expanded?' open':'')} aria-live="polite">
  <div className={'panel-peek'+(portrait||question?' with-face':'')}>{face('peek-face')}<button className="peek" onClick={()=>setExpanded(!expanded)} aria-expanded={expanded}>
   <span className="grab" aria-hidden="true"/>
   {!portrait&&!question&&<span className={'av'+(tone?.kin?' line-kin':'')} style={tone?{background:tone.color}:undefined}>{name.name.slice(0,1)}</span>}
   <span className="who">
    <strong className={info.unnamed?'unnamed':undefined}>{name.name}</strong>
    {home&&<small className="maiden">{atHome} · {home}</small>}
    {name.maiden&&<small className="maiden" title={labels.maidenLabel}>{name.maiden}</small>}
    {p.disambiguator?.[language]&&<small className="disambiguator">{p.disambiguator[language]}</small>}
    {line&&<small className="card-line">{line}</small>}
    {guestNote&&<small className="guest-note">{guestNote}</small>}
   </span>
   {ready&&(simple||own.length>0)&&<span className="peek-docs" aria-label={[simple?labels.story:'',own.length?labels.docs+' '+own.length:''].filter(Boolean).join(', ')}>{simple&&<i className="st-dot"/>}{own.length>0&&<>▣ {own.length}</>}</span>}
   {!ready&&<span className="peek-docs" aria-hidden="true" style={{visibility:'hidden'}}>▣ 0</span>}
   <span className="chev" aria-hidden="true">{expanded?'▾':'▴'}</span>
  </button></div>
  {returnTo&&<button className="line-back" onClick={()=>go(returnTo)}>← {labels.backToPerson.replace('{name}',model.info[returnTo].short)}</button>}
  <div className="body">
   <header className={portrait?'with-face':undefined}>
    {portrait&&!portrait.pair&&face('header-face')}
    <h2 className={info.unnamed?'unnamed':undefined}>{name.name}</h2>
    {home&&<p className="note">{atHome} · {home}</p>}
    {guestNote&&<p className="note">{guestNote}</p>}
    {name.maiden&&<p className="maiden" title={labels.maidenLabel}>{name.maiden}</p>}
    {p.disambiguator?.[language]&&<p className="note">{p.disambiguator[language]}</p>}
    {line&&<p className="life">{line}</p>}
   </header>
   {ready&&<EpisodeList feeds={data.feeds||[]} language={language} hero={id}/>}
   {name.other.map(surname=><p className="note" key={surname}>{labels.married} {surname}</p>)}
   {portrait?.pair&&<FeedFigure key={portrait.sid} f={portrait.pair} labels={labels} language={language}/>}
   {question&&<PictureQuestion key={id} frame={question} language={language} original={labels.feedRealTab} open={i=>setLb(questionIndex+i)}/>}
   {[...keepsakes.values()].map(item=><KeepsakeFigure key={item.asset} item={item} language={language}/>)}
   {(ready||!keeper)&&<div className="kin">{me&&model.info[me]?<>{reportedKin.length&&rel?.sure!==false?<span>{reportedKin.join(' · ')}</span>:rel?<KinshipExplanation relation={rel} model={model} labels={labels} language={language}/>:null}</>
    :<>{kin.map((k,i)=><span key={i}>{k}</span>)}</>}
   </div>}
   {ready&&<>
   {paired.map((f:Row,i:number)=><FeedFigure key={'photo:'+id+':'+i} f={f as any} labels={labels} language={language}/>)}
   {simple&&<section className="story">
    <h3 className="eyebrow"><i className="st-dot" aria-hidden="true"/>{labels.story}</h3>
    {language!==profile().family.source_language&&!p.story?.[language]&&<small className="note">{labels.feedOriginalText}</small>}
    <div className="story-simple" lang={p.story?.[language]?language:profile().family.source_language}>{paras(simple)}</div>
    {pics.length>0&&<div className="story-pics">{pics.map((d,i)=><button key={d.sid} onClick={()=>setLb(lead.length+photos.length+i)}><figure>{/* eslint-disable-next-line @next/next/no-img-element */}<img src={d.asset} alt={d.title} loading="lazy"/><figcaption>{d.title.split(' · ')[0]}</figcaption></figure></button>)}</div>}
    {feedHits.length>0&&<div className="feed-hits">{feedHits.map(h=><button key={h.feed.id+h.step} onClick={()=>openFeed?.(h.feed.id,h.step)}><small>{labels.feedIn}</small><b>{tr(h.feed.title,language)}</b><span>{tr(h.feed.chapters[h.step].year,language)} · {tr(h.feed.chapters[h.step].title,language)}</span></button>)}</div>}
   </section>}
   {photos.length>0&&<section className="group card-photos"><h3>{labels.photos}</h3><div className="strip">{photos.map((d,i)=><button key={d.sid} className="thumb" onClick={()=>setLb(lead.length+i)}>{d.crop?<Face portrait={{sid:d.sid,asset:d.asset,title:d.title,crop:d.crop,subjects:1}} face={false} alt={d.title}/>:/* eslint-disable-next-line @next/next/no-img-element */<img src={d.asset} alt={d.title} loading="lazy"/>}<span>{d.title}</span></button>)}</div></section>}
   {own.length>0&&<section className="group card-papers"><h3>{labels.docs}</h3><div className="paper-grid">{own.slice(0,4).map(x=><PaperTile key={x.id} paper={x} who={id} open={()=>openOwn(x.id)}/>)}</div>{own.length>4&&<button className="wide-btn" onClick={()=>papersOf(id)}>{labels.papersAll}: {own.length}</button>}</section>}
   {profile().guest?.research.labels&&(['versions','coverage','facts'] as const).map(section=>{
    const research=profile().guest!.research;
    return research[section]?.some(row=>row.people.includes(id))&&<a key={section} className="wide-btn" href={'#view=research&section='+section}>{research.labels![language][section]} →</a>
   })}
   {lifeEvents.length>0&&<section className="group"><h3>{labels.life}</h3><ul className="life-list">{lifeEvents.map(text=><li key={text}>{text}</li>)}</ul></section>}
   </>}
   {/* Kinship is in the opening tree. Keep its links usable while the papers arrive. */}
   {group(labels.parents,parentIds.map(pid=>{
    const slot=parents.find(s=>s.id===pid)||extra.find(s=>s.id===pid), probable=slot&&tentative(slot);
    return chip(pid,probable,probable?kinHint(slot):'');
   }))}
   {group(labels.lineLeadsTo,leads.filter(s=>!s.weak).map(s=>chip(s.id,model.connectionLevel(s)===3,gapText(s))))}
   {group(labels.lineDown,downs.map(d=>chip(d.id,model.connectionLevel(d.slot)>1,origin(d.slot)||d.slot.gap?gapText(d.slot):'')))}
   {group(labels.spouses,spouseIds.map(pid=>chip(pid,model.connectionLevel(spouseLink(pid))===3)))}
   {group(labels.children,childIds.map(pid=>{
    const probable=childTies.get(pid)?.find(tentative);
    return chip(pid,!!probable,probable?kinHint(probable):'');
   }))}
   {group(labels.siblings,sibs.map(s=>chip(s)))}
   {!ready&&<div aria-busy="true" style={{height:'100vh'}}>{labels.opening}</div>}
   {ready&&<>
   {!profile().guest&&<div className="kin kin-viewer"><small>{me&&model.info[me]&&<>{labels.meFrom}: {model.info[me].short} · </>}<button className="link" onClick={()=>setPick(!pick)}>{labels.whoLooks}</button>{me&&model.info[me]&&<> · <button className="link" onClick={()=>setMe('')}>{labels.meReset}</button></>}</small>
    {pick&&<div className="me-pick"><p>{labels.meHint}</p><input autoFocus aria-label={labels.meSearch} placeholder={labels.meSearch} value={meQuery} onChange={e=>setMeQuery(e.target.value)}/>{meHits.map(i=><button key={i.id} className="chip" onClick={()=>{setMe(i.id);setPick(false);setMeQuery('')}}><b className={i.unnamed?'unnamed':undefined}>{i.short}</b>{(data.people[i.id]?.disambiguator?.[language]||i.life)&&<small>{[data.people[i.id]?.disambiguator?.[language],lifeLabel(i,labels,language)].filter(Boolean).join(' · ')}</small>}</button>)}</div>}
   </div>}
   {feedbackEnabled()&&<section className="group ask"><p>{labels.know}</p>
    <div className="card-actions">
     <Feedback subject={id} language={language}/>
     {(info.readerName||incompleteName)&&<Feedback subject={id} language={language} kind="name_person" label={labels.correctName} finding={name.name}/>}
     {info.place&&<Feedback subject={id} language={language} label={cardWords(language).place} finding={info.place}/>}
    </div>
   </section>}
   {(hasEvidence||more||p.storyMore||possible.length>0||alternatives.length>0||extra.length>0||versions.length>0||leads.some(s=>s.weak)||others.length>0||model.secondWay(id)||p.coverage?.searched>0||details.length>0||p.retiredFacts?.length>0)&&<details key={id} className="evidence card-more"><summary>{labels.more}</summary>
    {language!==profile().family.source_language&&((p.originalFacts||[]).some((f:Row)=>f.text&&!f.text[language])||
     (p.storyMore&&!p.storyMore[language]))&&<small className="note">{labels.feedOriginalText}</small>}
    {more&&paras(more)}{p.storyMore&&paras(storyText(p.storyMore,language))}
    {group(labels.otherVersions,[...alternatives.map(pid=>chip(pid,true)),...[...extra,...versions].map(s=>chip(s.id,true))])}
    {group(labels.lineMaybe,leads.filter(s=>s.weak).map(s=>chip(s.id,true,s.gap?gapText(s):'')))}
    {group(labels.otherLinks,others.map((o:Row)=>chip(o.id,o.status==='hypothesis',o.label)))}
    <SecondWay model={model} id={id} labels={labels} go={go}/>
   {possible.map(x=>{
    const card=x.card||{}, ids=new Set([...(card.papers||[]),...(card.media||[]).map((m:Row)=>m.sourceSid||m.sid||m.asset)]);
    const names=[...new Set([translated(x.name,language),...(card.names||[])].filter(Boolean))];
    const summary=translated(card.summary,language);
    const related=pictured(papers.filter(paper=>paper.ids.some(sid=>ids.has(sid)))), openRelated=(sid:string)=>openPaper(sid,related.map(paper=>paper.id));
    const born=card.birth&&humanText(/^\d{4}$/.test(card.birth)?'ABT '+card.birth:card.birth,language);
    const died=card.death&&humanText(card.death,language);
    const dates=born&&died?`${born} – ${died}`:born||(died?`${labels.deathEvent.toLowerCase()} ${died}`:'');
    const milestones=(card.events||[]).map((e:Row)=>{
     const kind=e.type||({BAPTISM:'baptism',MARR:'marriage'} as Row)[e.tag];
     return [labels.placeRoles?.[kind],humanText(e.date,language),translated(e.place,language)].filter(Boolean).join(' ');
    }).filter(Boolean);
    return <section className="group possible-identity" key={x.alias}><h3>{labels.sameAs}</h3>
     {names.length>0&&<p>{names.join(' · ')}</p>}
     {summary&&<div>{paras(summary)}</div>}
     {dates&&<p>{dates}</p>}
     {milestones.map((text:string,i:number)=><p key={i}>{text}</p>)}
     {related.length>0&&<div className="paper-grid">{related.map(paper=><PaperTile key={paper.id} paper={paper} open={()=>openRelated(paper.id)}/>)}</div>}
     {card.facts?.map((f:Row,i:number)=><Fact key={i} f={f} data={data} labels={labels} subject={x.alias} language={language} own={related} open={openRelated}/>)}
    </section>;
   })}

    {hasEvidence&&<section><h4>{labels.evidence}</h4>
    {confirmation&&<p>{confirmation}</p>}
    {p.summary&&<p>{translated(p.summary,language)}</p>}
    {info.note&&<p>{info.note}</p>}
    {info.alt&&<p>{labels.variants} · {info.alt}</p>}
    {translated(info.connectorBasis,language)&&<p>{translated(info.connectorBasis,language)}</p>}
    {p.surnameDisplay?.origin==='derived-from-children'&&<p>{labels.surnameFromChildren} {(p.surnameDisplay.children||[]).map((pid:string)=>model.info[pid]?.short).filter(Boolean).join(', ')}.</p>}
    {p.surnameDisplay?.written?.length>0&&<p>{labels.writtenSurname} · {p.surnameDisplay.written.join(' · ')}</p>}
    {writtenNames.length>0&&<p className="written-names"><b>{labels.writtenName}</b>{writtenNames.map(([name,titles])=><span key={name}><br/>{name}{titles.length>0&&<small> · {titles.join(' · ')}</small>}</span>)}</p>}
    {kinGrounds.map(({relative,slot,basis,sources})=><p key={'kin:'+relative+':'+slot.id}>
     <b>{model.info[relative]?.short}{relative!==slot.id&&slot.id!==id?' · '+model.info[slot.id]?.short:''}</b>
     {basis&&<><br/>{proseLinks(basis)}</>}
     {sources.length>0&&<><br/>{sources.map((sid,i)=>{
      const source=data.sources[sid], paper=papers.find(paper=>paper.ids.includes(sid));
      return <span key={sid}>{i>0?' · ':''}{paper?<button className="link" onClick={()=>openPaper(paper.id,[])}>{source.title}</button>
       :source.asset||source.url?<a href={source.asset||source.url} target="_blank" rel="noreferrer">{source.title}</a>:source.title}</span>;
     })}</>}
    </p>)}
    {connection&&<p><b>{labels.connection}</b><br/>{connection}</p>}
    {linked.map(s=><p key={'link:'+s.id}><b>{s.main&&s.gap?labels.mainLine:s.main?labels.mainLine+' · '+labels.assumption:s.weak?labels.lineMaybe:s.gap?labels.lineLeadsTo:labels.assumption}: {model.info[s.id]?.short}</b><br/>{proseLinks(translated(s.link!.basis||s.link!.text,language))} {typeof s.link!.weight==='number'&&weight(s.link!.weight,language)}</p>)}
    {amended.map((a:Row)=><p className="amendment" key={'amend:'+a.id}>{a.original&&<><b>{labels.amendRead}</b><br/>{translated(a.original,language)}<br/></>}<b>{a.state==='confirmed'?labels.amendYes:labels.amendThink}</b><br/>{[['birth','death'].includes(a.field)?lifeFactText(translated(a.value,language),language):translated(a.value,language),translated(a.basis,language)].filter(Boolean).map(x=>String(x).replace(/[.]$/,'')).join('. ')}</p>)}
    {sameAs.map((x:Row)=><p key={'same:'+x.alias}><b>{labels.sameAs}: {translated(x.name,language)}</b><br/>{proseLinks(translated(x.basis,language))} {typeof x.weight==='number'&&weight(x.weight,language)}</p>)}
    {dateBasis&&<p><b>{labels.dateBasis}</b><br/>{dateBasis}</p>}
    </section>}
    {details.map((f:Row,i:number)=><Fact key={'detail'+i} f={f} data={data} labels={labels} subject={id} language={language} own={own} open={openOwn}/>)}{(p.retiredFacts||[]).map((f:Row,i:number)=><article className="fact" key={'retired'+i}><p><s>{humanText(f.text,language)}</s></p>{f.retiredBecause&&<p className="note">{translated(f.retiredBecause,language)}</p>}</article>)}
    {p.coverage?.searched>0&&<Coverage c={p.coverage} labels={labels} language={language}/>}
   </details>}
   <OwnerNotes id={id} language={language} stale={p.storyTranslationsStale}/>
   </>}
  </div>
  {/* the viewer lives on the body: inside the phone sheet it would be clipped and sit under the tab bar */}
  {lb!==null&&typeof document!=='undefined'&&createPortal(<Lightbox docs={viewer} index={lb} setIndex={setLb} onClose={()=>setLb(null)} labels={labels}/>,document.body)}
 </aside>
}
