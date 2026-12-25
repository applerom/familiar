import {locales} from '../languages';
import {buildModel,isPerson,type Model,type Row} from './model';
import type {Feed} from '../feed';

/** Only the starting household contributes partners. A sibling is a leaf, never another root. */
export function myLines(all:Model, viewer:string, data:Row, labels:Row){
 if(!isPerson(all.info[viewer]))return;
 const ancestors=new Set([viewer,...all.spouses(viewer)]);
 for(const id of ancestors){
  const {slots,extra}=all.parents(id);
  for(const parent of [...slots,...extra])if(parent)ancestors.add(parent.id);
 }
 const ids=new Set(ancestors);
 for(const id of ancestors)for(const other of all.siblings(id))ids.add(other);
 // The household's own children belong here with their partners, and so do the grandchildren.
 const below=new Set([viewer,...all.spouses(viewer)]);
 for(const id of below)for(const child of all.children(id)){
  below.add(child);ids.add(child);
  for(const partner of all.spouses(child))ids.add(partner);
 }
 // A pair the tree knows through a common child remains a pair when that child is outside the picture.
 const pairs=all.spouses(viewer).map(id=>({id,link:all.spouseConnection(viewer,id)}));
 const people=Object.fromEntries(Object.entries(data.people).filter(([id])=>ids.has(id)));
 return buildModel({...data,root:viewer,people},labels,pairs);
}

/** A feed is one story: it stands on the shelf whole or not at all. Leaving out the pages about other people broke it in the middle. */
export function myStories(feeds:Feed[], ids:Set<string>):Feed[]{
 return feeds.filter(feed=>[feed.sign_at,...feed.people||[],
  ...feed.chapters.flatMap(c=>[c.person,...c.people||[],...(c.keepsakes||[]).flatMap(k=>k.owners||[])])].some(id=>id&&ids.has(id)));
}

export const lineWords=locales('my-lines.lineWords',{
 ru:['Мои','Все','Другие люди'],pl:['Moi','Wszyscy','Inne osoby'],
 en:['Mine','Everyone','Other people'],sv:['Mina','Alla','Andra personer']
});
