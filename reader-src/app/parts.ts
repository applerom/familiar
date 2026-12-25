import type {Row} from './tree/model';
/** The family's data comes in parts (reader/parts.py): the tree first, then the cards and papers, then the feeds. */
export type Parts={graph:string;cards:string[];feeds:Record<string,string>;papers:boolean;keepers:string[];turns:Record<string,number>};
export type Later={cards:Promise<void>;feed:(id:string)=>Promise<void>;drawn:()=>void};

/** Reuse the real tree, layout and gestures from the first tap. No row here is joined into the full graph. */
export function unpack({tiles,parents,pairs,ties,graph,translations,...head}:Row,lang:string){
 const people:Row={},cardStatuses:Row={};
 for(const [i,[id,name,sex,birth,death,extra={}]] of tiles.entries()){
  if(head.clans&&typeof name==='object'){people[id]={id,...name};continue}
  const {birthKind,deathKind,guess,forms,original,memory,...flags}=extra;
  if(original||memory)cardStatuses[id]={in_original_tree:original,family_memory:memory};
  const namePresentation:Row={...forms,byLanguage:{[lang]:name}};
  for(const key of Object.keys(translations))if(translations[key][i])namePresentation.byLanguage[key]=translations[key][i];
  people[id]={id,name,sex,...flags,namePresentation,cardPresentation:{birth,death,birthKind,deathKind},
   birthGuess:guess?{exact:guess,year:Math.round(guess)}:undefined};
 }
 const links=(rows:any[],a:string,b:string)=>rows.map(([i,j,status,weight,flags])=>({
  [a]:tiles[i][0],[b]:tiles[j][0],status,weight:weight??undefined,...flags}));
 return {...head,people,cardStatuses,sources:{},edges:links(parents,'parent','child'),families:links(pairs,'husband','wife'),
  associations:links(ties,'from','to')};
}

/** Puts the later fields of a row beside the first ones, in place: the tree's model keeps the rows it was made from. */
export function join(first:any,later:any):any{
 if(Array.isArray(first)&&Array.isArray(later)){later.forEach((row,i)=>{first[i]=join(first[i],row)});return first}
 if(first&&later&&typeof first==='object'&&typeof later==='object'){for(const [key,value] of Object.entries(later))first[key]=key in first?join(first[key],value):value;return first}
 return later;
}
/** Feeds and papers arrive as whole lists, in their own order, in place of what stood for them. */
export function joinCards(data:Row,part:Row){
 const {graph:_,feeds,sources,...rows}=part;
 join(data,rows);
 if(feeds)data.feeds=feeds;
 if(sources)data.sources=sources;
}
const pause=(ms:number)=>new Promise<void>(done=>{
 const go=()=>{clearTimeout(timer);removeEventListener('online',go);done()};
 const timer=setTimeout(go,ms);addEventListener('online',go);
});
const RELOADED='familiar-parts-reloaded';
/** A new edition was put out while this page was opening: its parts do not belong to the tree already read. */
function reopen(graph:string):Promise<never>{
 try{if(sessionStorage.getItem(RELOADED)!==graph){sessionStorage.setItem(RELOADED,graph);location.reload()}}catch{}
 return new Promise(()=>{});
}
export async function readPart(url:URL,graph:string){
 for(let wait=1000;;wait=Math.min(30000,wait*2)){
  try{
   const response=await fetch(url);
   if(response.status===404)return reopen(graph);
   if(response.ok){
    const part=await response.json() as Row;
    return (part.parts?.graph??part.graph)===graph?part:reopen(graph);
   }
  }catch{}
  await pause(wait);
 }
}
export function readLater(data:Row,base:URL,pending?:Promise<Row[]>):Later{
 const parts:Parts=data.parts;
 let drawn=()=>{};
 const tree=new Promise<void>(done=>{drawn=done});
 const read=async(name:string)=>{await tree;return readPart(new URL(name,base),parts.graph)};
 const cards=tree.then(()=>pending??Promise.all(parts.cards.map(read))).then(list=>{for(const part of list)joinCards(data,part)});
 const bodies=new Map<string,Promise<void>>();
 const feed=(id:string)=>{
  const name=parts.feeds[id];
  if(!name)return cards;
  let body=bodies.get(id);
  if(!body)bodies.set(id,body=Promise.all([read(name),cards]).then(([part])=>{
   join((data.feeds as Row[]).find(f=>f.id===id)!.chapters,part.chapters);
  }));
  return body;
 };
 return {cards,feed,drawn};
}
