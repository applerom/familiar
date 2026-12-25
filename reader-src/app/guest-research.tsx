import {useEffect,useState} from 'react';
import type {Research,ResearchEntry} from './reader-profile';
import type {Model} from './tree/model';
import {translations,type Language} from './i18n';
import {profile} from './reader-profile';
import Feedback from './tree/feedback';
import {proseLinks} from './prose-links';

export function cited(citations:ResearchEntry['citations'],text?:string){
 return text&&proseLinks(text,value=>citations?value.split(/(\b\d+\b)/).map((part,i)=>citations[part]?
  <a key={i} href={citations[part]} target="_blank" rel="noopener noreferrer">{part} ↗</a>:part):value);
}

export function GuestResearch({research,model,go,language}:{research:Research;model:Model;go:(id:string,details:boolean)=>void;language:Language}){
 const sections=(['versions','coverage','facts'] as const).filter(key=>research[key]?.length);
 const current=()=>sections.find(key=>key===new URLSearchParams(location.hash.slice(1)).get('section'))||sections[0];
 const [section,select]=useState(current);
 const address=()=>new URLSearchParams(location.hash.slice(1)).get('entry');
 const [entry,focus]=useState(address);
 useEffect(()=>{
  const change=()=>{select(current());focus(address())};
  addEventListener('hashchange',change);
  return()=>removeEventListener('hashchange',change);
 },[research]);
 const labels=research.labels![language];
 return <section className="page guest-research" data-section={section}>
  <h1>{labels.title}</h1>
  <nav className="chips">{sections.map(key=><a key={key} href={'#view=research&section='+key} className="chip" aria-current={key===section?'page':undefined}>{labels[key]}</a>)}</nav>
  {language!==profile().family.source_language&&<p className="note">{translations[language].feedOriginalText}</p>}
  {research[section]?.map((row,i)=>entry!==null&&section==='versions'&&research.versions?.[Number(entry)]&&String(i)!==entry?null:<article key={section+i}>
   <small>{[row.year,row.years,row.status,row.weight].filter(Boolean).join(' · ')}</small>
   <h2>{cited(row.citations,row.question||row.source||row.title)}</h2>
   <p>{cited(row.citations,row.hypothesis||row.outcome||row.text)}</p>
   {row.note&&<p>{cited(row.citations,row.note)}</p>}
   <div className="chips">{row.people.map(id=><button key={id} className="chip" onClick={()=>go(id,true)}>{model.info[id].short}</button>)}</div>
   <Feedback language={language} finding={row.question||row.source||row.title}/>
  </article>)}
 </section>
}
