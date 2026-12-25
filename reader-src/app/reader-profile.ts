import {languageNames,localWords,type Language} from './languages';
import {readLater,readPart,unpack} from './parts';
export type ResearchEntry={people:string[];citations?:Record<string,string>;year?:number;question?:string;hypothesis?:string;weight?:string;status?:string;note?:string;source?:string;years?:string;outcome?:string;title?:string;text?:string};
export type Research={labels?:Record<Language,Record<string,string>>;versions?:ResearchEntry[];coverage?:ResearchEntry[];facts?:ResearchEntry[]};
export type ReaderProfile={schema_version:1;guest?:{edition:string;graph:string;research:Research};family:{id:string;title:string|Partial<Record<Language,string>>;source_language:Language;languages:Language[];fictional:boolean};data:string;opening?:string;shared_viewer?:string;reader_names?:Partial<Record<Language,Record<string,string>>>;legacy_storage?:boolean;host?:{feedback?:'disabled'|'api'}};
let active:ReaderProfile|undefined;
let account='';
/** A text row in the reader's language; untranslated text falls back to the family's main language. */
export function inLanguage(x:any,lang:string):string{if(typeof x==='string')return x;if(!x||typeof x!=='object')return '';const main=active?.family.source_language||'';return x[lang]||(main&&x[main])||x.en||x.ru||Object.values(x).find((v):v is string=>typeof v==='string'&&!!v)||''}
export function profile(){if(!active)throw Error('Reader profile is not loaded');return active}
/** Private delivery is labelled by the engine, in the family's language pack. */
export function privateNotice(){return typeof document==='undefined'?'':document.getElementById('host-private-notice')?.textContent||''}
export function feedbackEnabled(){const p=profile();return !document.querySelector('meta[name="familiar-static-demo"]')&&(!!document.getElementById('desk-footer')||!p.family.fictional&&(p.host?.feedback==='api'||(p.host?.feedback===undefined&&p.legacy_storage===true)))}
export function siteURL(path:string){return new URL(path,new URL(/* @vite-ignore */ '../',import.meta.url)).href}
const keys=['family-me','family-language','reader-feed-mode','reader-play-mute','reader-chest'];
export function storageKey(key:string){const p=profile();return `familiar:${encodeURIComponent(p.family.id)}:${p.family.fictional?'fictional':'private'}:${account?account+':':''}${key}`}
export const readerStorage={getItem:(key:string)=>localStorage.getItem(storageKey(key)),setItem:(key:string,value:string)=>localStorage.setItem(storageKey(key),value),removeItem:(key:string)=>localStorage.removeItem(storageKey(key))};
export function loadMessage(key:string,text:string){
 let lang=document.documentElement.lang||navigator.language.split('-')[0];
 try{if(active)lang=readerStorage.getItem('family-language')||active.family.source_language}catch{}
 return localWords('errors.'+key,text,lang as Language);
}
export async function loadProfile(url=siteURL('reader-profile.json')){
 const response=await fetch(url);if(!response.ok)throw Error(loadMessage('unavailable','Reader profile unavailable'));const p=await response.json() as ReaderProfile;
 if(p.schema_version!==1||!p.family?.id||!p.family.title||!p.family.languages?.length||!p.family.languages.includes(p.family.source_language)||p.family.languages.some(l=>!Object.hasOwn(languageNames,l))||!p.data||p.family.fictional&&p.legacy_storage)throw Error(loadMessage('invalid','Invalid reader profile'));
 active=p;return p;
}
export async function loadReader(url=siteURL('reader-profile.json'),first=false){
 const p=await loadProfile(url);
 const identity=await (window as any).familiarDeskIdentity;
 account='';
 if(identity?.sub){account=identity.sub;try{if(readerStorage.getItem('desk-login')!==identity.login){readerStorage.setItem('family-me',identity.person||'');readerStorage.setItem('desk-login',identity.login)}}catch{}}
 if(p.legacy_storage)try{for(const key of keys){const old=localStorage.getItem(key);if(old!==null&&readerStorage.getItem(key)===null)readerStorage.setItem(key,old)}}catch{}
 const from=new URL(p.data,new URL(url,location.href));
 const viewer=identity?.person||p.shared_viewer||'';
 if(first&&p.opening){
  // Fetch the family around its root first, unless this account belongs to a separate branch.
  const start=new URL(p.opening,new URL(url,location.href));
  const r=await fetch(start);if(!r.ok)throw Error(loadMessage('data','Reader data unavailable'));
  const head=await r.json();
  if(p.guest&&head.graph!==p.guest.graph)throw Error(loadMessage('changed','Edition changed. Reload the page.'));
  const data:Record<string,any>=unpack(head,p.family.source_language);
  const more=async()=>{
   if(!head.more)return;
   const extra=unpack(await readPart(new URL(head.more,start),head.graph),p.family.source_language);
   return {...data,people:{...data.people,...extra.people},cardStatuses:{...data.cardStatuses,...extra.cardStatuses},edges:data.edges.concat(extra.edges),
    families:data.families.concat(extra.families),associations:data.associations.concat(extra.associations)};
  };
  const full=async()=>{
   // The tree is already on screen. Start its detail files in the same trip.
   const tree=readPart(from,head.graph);
   const cards=Promise.all(head.parts.cards.map((name:string)=>readPart(new URL(name,from),head.graph)));
   const [whole]=await Promise.all([tree,cards]);
   return {profile:p,viewer,data:whole,later:readLater(whole,from,cards)};
  };
  const target=new URLSearchParams(location.hash.slice(1)).get('person');
  if([viewer,target].some(pid=>{
   if(!pid)return false;
   const id=data.identityAliases?.[pid]||pid;
   return !data.people[data.presentationAliases?.[id]||id];
  })){
   const complete=await more();
   if(complete)return {profile:p,viewer,data:complete,full};
  }
  return {profile:p,viewer,data,full};
 }
 const r=await fetch(from);if(!r.ok)throw Error(loadMessage('data','Reader data unavailable'));const x=await r.json() as Record<string,any>;
 if(!x.people||typeof x.people!=='object'||Array.isArray(x.people))throw Error(loadMessage('graph','Invalid reader graph'));
 const data:Record<string,any>={edges:[],families:[],sources:{},cardStatuses:{},feeds:[],associations:[],...x};
 return {profile:p,viewer,data,later:data.parts?readLater(data,from):undefined};
}
