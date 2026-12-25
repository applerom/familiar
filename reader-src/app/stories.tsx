import {locales} from './languages';
'use client';
import {useMemo,useState} from 'react';
import {EpisodeList} from './episodes';
import {inLanguage,profile} from './reader-profile';
import {isPerson,kinPhrase,lifeLabel,lineTitle,placeLabel,type Model,type Row} from './tree/model';
import {plural,type Language} from './i18n';
import {FeedCovers,type Feed} from './feed';
import type {Paper} from './papers';
const GRAVE=/памятник|могил|надгроб|grave|nagrob|· документ$/i;
/** The simple, child-first part of a story: the text before the `---` line, or the whole story. */
export function storyText(story:any,language:string){return inLanguage(story,language)}
export function storyParts(text:string){
 const divider=/\r?\n-{3,}\r?\n/.exec(text);
 return divider?{simple:text.slice(0,divider.index).trim(),more:text.slice(divider.index+divider[0].length).trim()}:{simple:text.trim(),more:''};
}
/** The picture that opens a story: a period picture, a family photograph, else the readable crop of the person's own record. */
export function storyPicture(p:Row):{asset:string;kind:'period'|'photo'|'record'}|null{
 const ill=(p.illustrations||[]).find((s:Row)=>s.asset);if(ill)return {asset:ill.asset,kind:'period'};
 const photo=(p.media||[]).find((m:Row)=>m.photo&&m.asset&&m.type!=='grave'&&!GRAVE.test(m.title||''));if(photo)return {asset:photo.asset,kind:'photo'};
 const crop=(p.media||[]).find((m:Row)=>!m.photo&&m.asset&&m.originalAsset&&m.originalAsset!==m.asset);if(crop)return {asset:crop.asset,kind:'record'};
 return null;
}
type Announcement=({person:string}|{paper:string}|{feed:string;chapter?:string})&{expires?:number};
type Update={text:string;open:()=>void;target:string};
type NewsKind='chapter'|'person'|'paper';
type Destination={kind:NewsKind|'feed';title:string;open:()=>void;target:string;feed?:Feed};

export function storyUpdates(data:Row,model:Model,papers:Paper[],labels:Row,language:Language,
 go:(id:string,details:boolean)=>void,openFeed:(id:string,step?:number)=>void,openPaper:(id:string)=>void):Update[]{
 const updates:Update[]=[],seen=new Set<string>(),lines=new Set<string>();
 const wording=labels.whatsNewLabels;
 const paperOf=new Map<string,Paper>();for(const p of papers)for(const id of p.ids)if(!paperOf.has(id))paperOf.set(id,p);
 const destination=(row:Announcement):Destination|undefined=>{
  if('person' in row){
   const person=model.info[row.person];
   if(isPerson(person)&&!person.connector&&!person.unnamed&&person.short.trim())
    return {kind:'person',title:person.short,target:JSON.stringify(['person',row.person]),open:()=>go(row.person,true)};
   return;
  }
  if('paper' in row){
   const paper=paperOf.get(row.paper);
   if(paper?.title.trim())
    return {kind:'paper',title:paper.title,target:JSON.stringify(['paper',paper.id]),open:()=>openPaper(paper.id)};
   return;
  }
  const feed=(data.feeds as Feed[]|undefined)?.find(f=>f.id===row.feed);
  if(!feed?.chapters.length)return;
  const step=row.chapter?feed.chapters.findIndex(c=>c.id===row.chapter):0;
  if(step<0)return;
  const title=inLanguage(row.chapter?feed.chapters[step].title:feed.title,language);
  if(title.trim())return {kind:row.chapter?'chapter':'feed',title,feed,
   target:JSON.stringify(['chapter',feed.id,feed.chapters[step].id]),open:()=>openFeed(feed.id,step)};
 };
 const add=(item:Destination,text:string)=>{
  const line=text.normalize().replace(/\s+/g,' ');
  if(updates.length===3||seen.has(item.target)||lines.has(line))return false;
  seen.add(item.target);
  lines.add(line);
  updates.push({text,open:item.open,target:item.target});
  return true;
 };
 const groups=new Map<NewsKind,Map<number,Destination[]>>();
 const now=Date.now();
 for(const row of (data.announcements||[]) as Announcement[]){
  if(row.expires!==undefined&&row.expires<=now)continue;
  const item=destination(row);
  if(!item)continue;
  if(row.expires===undefined){
   add(item,wording[item.kind]+' — '+item.title);
  }else if(item.kind!=='feed'){
   const days=groups.get(item.kind)||groups.set(item.kind,new Map()).get(item.kind)!;
   (days.get(row.expires)||days.set(row.expires,[]).get(row.expires)!).push(item);
  }
 }
 for(const kind of ['chapter','person','paper'] as const){
  if(updates.length===3)break;
  const days=groups.get(kind);
  if(!days)continue;
  for(const [,items] of [...days].sort(([a],[b])=>b-a)){
   const unseen=items.filter(item=>!seen.has(item.target));
   if(!unseen.length)continue;
   const first=unseen[0];
   if(unseen.length===1){
    if(add(first,wording[kind]+' — '+first.title))break;
    continue;
   }
   const count=unseen.length;
   const amount=count+' '+plural(count,labels.whatsNewForms[kind],language);
   const title=first.feed&&unseen.every(item=>item.feed===first.feed)
    ?inLanguage(first.feed.title,language):kind==='chapter'?'':first.title;
   if(add(first,title?amount+' — '+title:amount))break;
  }
 }
 return updates;
}
/** One page with every story: grouped by the four ancestor lines, oldest first, each with its picture and a first taste of the text. */
export default function Stories({data,model,go,labels,language,openFeed,updates}:{data:Row;model:Model;go:(id:string,details?:boolean)=>void;labels:Row;language:Language;openFeed:(id:string)=>void;updates:Update[]}){
 const groups=useMemo(()=>{
  const by=new Map<number,string[]>();
  for(const [id,i] of Object.entries(model.info)){if(!i.story||!isPerson(i))continue;const tone=model.tone(id);const key=tone?tone.line:-1;(by.get(key)||by.set(key,[]).get(key)!).push(id)}
  const byYear=(a:string,b:string)=>(model.info[a].birth??9999)-(model.info[b].birth??9999)||model.info[a].short.localeCompare(model.info[b].short,language);
  const out=model.clanLines.map((l,idx)=>({key:idx,color:l.color,title:lineTitle(l,model,labels),people:(by.get(idx)||[]).sort(byYear)})).filter(g=>g.people.length);
  const rest=(by.get(-1)||[]).sort(byYear);if(rest.length)out.push({key:-1,color:'#9fb09c',title:labels.othersGroup,people:rest});
  return out},[model,labels,language]);
 // a long line of stories folds: the first few by birth, the rest one tap away
 const [unfolded,setUnfolded]=useState<Set<number>>(new Set());const FOLD=4;
 const card=(id:string)=>{const p=data.people[id];const i=model.info[id];const pic=storyPicture(p);const {simple}=storyParts(storyText(p.story,language));const tone=model.tone(id);const kin=model.kinship(id).map(k=>kinPhrase(k,labels,language))[0];
  const line=[lifeLabel(i,labels,language),placeLabel(i,labels)].filter(Boolean).join(' · ');
  return <button key={id} className={'story-card'+(pic?' pic-'+pic.kind:'')} onClick={()=>go(id,true)}>
   {pic&&/* eslint-disable-next-line @next/next/no-img-element */<img src={pic.asset} alt="" loading="lazy"/>}
   <span className="story-text"><strong>{!pic&&<span className="av" style={tone?{borderColor:tone.color}:undefined} aria-hidden="true">{i.short.slice(0,1)}</span>}{i.short}</strong>{(line||kin)&&<small>{[line,kin].filter(Boolean).join(' · ')}</small>}<p>{simple}</p><em>{labels.readStory} →</em></span>
  </button>};
 return <section className="page stories">
  <h1>{labels.storiesTitle}</h1>
  {profile().guest&&data.feeds?.length>0&&<p className="guest-preface">{locales("stories.Stories",{
   ru:'Это рассказы нашей семьи. То, что мы считаем вероятным, здесь звучит уверенно. Что известно из документов и что мы предполагаем, можно посмотреть под каждой главой в «Подробнее» и в разделе «Ход работы».',
   pl:'To opowieści naszej rodziny. To, co uważamy za prawdopodobne, opowiadamy z przekonaniem. Pod każdym rozdziałem i w części „Badania” wyjaśniamy, co wiemy z dokumentów, a co jest hipotezą.',
   en:'These are our family stories. We tell what we think likely with confidence. The notes under each chapter and the Research section show what comes from records and what remains a hypothesis.',
   sv:'Det här är vår familjs berättelser. Vi berättar med säkerhet om det vi tror är troligt. Under varje kapitel och i avsnittet Forskning kan du se vad som är belagt och vad som är en hypotes.'
  })[language]}</p>}
  {updates.length>0&&<section className="whats-new"><h2>{labels.whatsNew}</h2>{updates.map(u=><button key={u.target} className="update" onClick={u.open}><b>{u.text}</b><span aria-hidden="true">→</span></button>)}</section>}
  <EpisodeList feeds={data.feeds||[]} language={language}/>
  <FeedCovers feeds={(data.feeds||[]).filter((f:Feed)=>f.chapters?.length)} labels={labels} language={language} open={openFeed}/>
  {groups.map(g=><section key={g.key} className="story-line" style={{'--b':g.color} as React.CSSProperties}><h2><i aria-hidden="true"/>{g.title}</h2><div className="story-grid">{(unfolded.has(g.key)?g.people:g.people.slice(0,FOLD)).map(card)}</div>
   {g.people.length>FOLD+1&&!unfolded.has(g.key)&&<button className="more wide story-unfold" onClick={()=>setUnfolded(new Set([...unfolded,g.key]))}>{labels.showAll}: {g.people.length}</button>}</section>)}
 </section>
}
