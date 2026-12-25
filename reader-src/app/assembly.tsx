'use client';
import {locales} from './languages';
import {useEffect,useRef,useState} from 'react';
import type {Picture} from './feed';
import type {Language} from './i18n';
import {inLanguage} from './reader-profile';
import type {Row} from './tree/model';

type Part={label:Row;place:Row;picture:Picture;alternate?:Picture;group?:string;
 rect:[number,number,number,number];at:[number,number]};
export type Assembly={title:Row;ask:Row;after:Row;ground:Picture;parts:Part[];compare?:Row;difference?:Row};

const words=locales('assembly.words',{
 ru:{show:'Посмотреть готовый рисунок',retry:'Попробуй другое место.'},
 pl:{show:'Zobacz gotowy rysunek',retry:'Spróbuj w innym miejscu.'},
 en:{show:'See the finished picture',retry:'Try another spot.'},
 sv:{show:'Se den färdiga bilden',retry:'Prova en annan plats.'}
});

export function AssemblyCard({assembly,language,labels}:{assembly:Assembly;language:Language;labels:Row}){
 const {parts,ground}=assembly;
 const [placed,setPlaced]=useState<number[]>([]);
 const [wrong,setWrong]=useState<number|null>(null);
 const [skip,setSkip]=useState(false);
 const [compare,setCompare]=useState(false);
 const heading=useRef<HTMLHeadingElement>(null);
 const focusOnFinish=useRef(false);
 const current=parts.findIndex((_,index)=>!placed.includes(index));
 const finished=skip||current===-1;
 const text=(value?:Row)=>inLanguage(value,language);
 const part=parts[current];
 const {show,retry}=words[language];
 useEffect(()=>{
  if(finished&&focusOnFinish.current)heading.current?.focus();
  focusOnFinish.current=false;
 },[finished]);
 const place=(index:number,keyboard:boolean)=>{
  if(placed.includes(index))return;
  if(index!==current&&(!part.group||part.group!==parts[index].group)){
   setWrong(index);
   return;
  }
  setWrong(null);
  focusOnFinish.current=keyboard;
  setPlaced([...placed,index]);
 };
 const restart=()=>{
  setPlaced([]);
  setWrong(null);
  setSkip(false);
  setCompare(false);
  heading.current?.focus();
 };
 return <section className="assembly">
  <h3 ref={heading} tabIndex={-1}>{text(assembly.title)}</h3>
  {!finished&&<p>{text(assembly.ask)}</p>}
  <div className={'assembly-layout'+(finished?' complete':'')}>
   {!finished&&<div className="assembly-piece" aria-live="polite">
    <img src={part.picture.asset} alt=""/><strong>{text(part.label)}</strong>
   </div>}
   <div className="assembly-board" role={finished?'img':undefined} aria-label={finished?text(compare?assembly.compare:assembly.title):undefined}>
    <img className="assembly-ground" src={ground.asset} alt="" width={ground.width} height={ground.height}/>
    {parts.map(({rect:[x,y,w,h],picture,alternate},index)=>(finished||placed.includes(index))&&
     <img className="assembly-layer" key={index} alt="" src={(compare&&alternate?alternate:picture).asset}
      style={{left:x+'%',top:y+'%',width:w+'%',height:h+'%'}}/>)}
    {!finished&&parts.map(({at:[x,y],place:label},index)=>
     <button type="button" className={'assembly-slot'+(wrong===index?' wrong':'')}
      key={index} aria-label={text(label)} aria-disabled={placed.includes(index)||undefined}
      tabIndex={placed.includes(index)?-1:0}
      style={{left:x+'%',top:y+'%'}} onClick={event=>place(index,event.detail===0)}/>)}
   </div>
  </div>
  {!finished?<div className="assembly-actions">
   <p role="status">{wrong!==null&&retry}</p>
   <button type="button" onClick={event=>{focusOnFinish.current=event.detail===0;setSkip(true)}}>{show}</button>
  </div>:<>
   {assembly.compare&&<div className="assembly-actions">
    <button type="button" aria-pressed={!compare} onClick={()=>setCompare(false)}>{text(assembly.title)}</button>
    <button type="button" aria-pressed={compare} onClick={()=>setCompare(true)}>{text(assembly.compare)}</button>
   </div>}
   <p role="status">{text(compare?assembly.difference:assembly.after)}</p>
   <div className="assembly-actions"><button type="button" onClick={restart}>{labels.playAgain}</button></div>
  </>}
 </section>;
}
