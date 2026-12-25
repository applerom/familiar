import {locales} from './languages';
import {lazy,Suspense} from 'react';
import {inLanguage} from './reader-profile';
import {isPerson,type Model,type Row} from './tree/model';
import type {Chapter,Feed} from './feed';
import type {Language} from './i18n';
import './episodes.css';

import type {Calendar} from './meadow-rhythm';

type Role={name:Row;to:Row;street?:string};
export type Episode={kind:'crossing'|'tailor'|'flax'|'valley'|'meadow';meadow?:Calendar;lines?:Record<string,Row>;title:Row;hero:string;year:number;intro:Row;end:Row;
 roles:Role[];port?:Row;arrival?:Row;depart?:string;land?:string};

const Cover=lazy(()=>import('./voyage-print'));
const words=locales('episodes.words',{
 ru:['Играть','Семья','Вернуться к рассказу','Ветвь'],
 pl:['Zagraj','Rodzina','Wróć do opowieści','Gałąź'],
 en:['Play','Family','Return to the story','Branch'],
 sv:['Spela','Familjen','Till berättelsen','Gren']
});
export function getEpisode(c:Chapter) {
 const ep=c?.game?.episode;
 if(!ep||!Number.isInteger(ep.year))return;
 if(ep.kind==='meadow'){
  const m=ep.meadow;
  return m&&Number.isInteger(m.from)&&Number.isInteger(m.through)&&m.from<=m.through&&Array.isArray(m.voices)&&ep.lines?.title?ep:undefined;
 }
 if(!c.people?.includes(ep.hero))return;
 if(ep.kind==='valley')return ep.lines?.hero&&ep.lines.sister&&ep.lines.wife?ep:undefined;
 if(ep.roles?.length!==2)return;
 if (ep.kind==='flax' || ep.kind==='tailor' || (ep.kind==='crossing' && ep.roles.every(r=>r.street)
     && ep.depart && ep.land && Date.parse(ep.land)-Date.parse(ep.depart)===864000000)) return ep;
}
export function episodes(feed:Feed) {
 return feed.chapters.flatMap((c,i)=>{
  const ep=getEpisode(c);
  return ep?[{ep,i,href:'#feed='+encodeURIComponent(feed.id)+'&step='+(i+1)+'&play=1'}]:[];
 });
}
export function EpisodeList({feeds,language,hero,step}:{feeds:Feed[];language:Language;hero?:string;step?:number}) {
 const options=feeds.flatMap(episodes).filter(({ep,i})=>(!hero||ep.hero===hero)&&(step===undefined||step===i));
 const shelf=!hero&&step===undefined;
 return options.length?<div className={'episode-links'+(shelf?' play-shelf':'')}>{options.map(({ep,href})=>
  <a key={href} href={href} className={'episode-'+ep.kind}>
   {shelf?<span className="episode-art"><Suspense fallback={null}>{ep.kind==='meadow'?<span className="episode-reeds"/>:ep.kind==='valley'?<span className="episode-rider"/>:<Cover kind={ep.kind}/>}</Suspense></span>:<span aria-hidden="true">▶</span>}
   <span>{shelf&&'▶ '}{words[language][0]} · {ep.year}
    <strong>{inLanguage(ep.title,language)}</strong></span></a>)}</div>:null;
}

export function treeLink(model:Model,id:string,year:number,feed:string,step:number,from?:number) {
 const q=new URLSearchParams({person:id,year:String(year),story:feed,page:String(step+1)});
 if(from)q.set('from',String(from));
 if(!model.familyPeople.has(id))q.set('branch',id);
 return '#'+q;
}
export function ChapterTime({c,feed,step,model,language}:{c:Chapter;feed:string;step:number;model:Model;language:Language}) {
 const year=inLanguage(c.year,language).trim();
 const span=/^(\d{4})(?:\s*[-–—]\s*(\d{4}))?$/.exec(year);
 if(!span)return null;
 const first=+span[1],last=+(span[2]||span[1]);
 if(!first || first>last || last>new Date().getFullYear())return null;
 const people=[c.person,...c.people||[]].filter((p):p is string=>!!p&&isPerson(model.info[p]));
 const id=getEpisode(c)?.hero||people.find(p=>model.familyPeople.has(p))||people[0];
 return id?<a className="chapter-time" href={treeLink(model,id,last,feed,step,first<last?first:undefined)}>
   {model.familyPeople.has(id)?words[language][1]:words[language][3]} · {year} →</a>:null;
}
export function storyLink(q:URLSearchParams,feeds:Feed[],language:Language) {
 const f=feeds.find(f=>f.id===q.get('story')),step=Number(q.get('page'))-1,c=f?.chapters[step];
 return f&&c?<a className="tree-reading" href={'#feed='+encodeURIComponent(f.id)+'&step='+(step+1)}
   title={words[language][2]}>← {inLanguage(c.year,language)} · {inLanguage(c.title,language)}</a>:null;
}

export function chapterHash(feed: string, step: number) {
 return '#feed='+encodeURIComponent(feed)+'&step='+(step+1);
}
