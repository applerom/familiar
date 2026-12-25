'use client';
import {Upright} from '../upright';
import {useCallback,useEffect,useRef,useState} from 'react';
import {useZoomPan} from './use-zoom-pan';
import type {Row} from './model';
import type {Region} from './portrait';

export type Sheet={asset:string;box:Region;read?:string};
export type Doc={sid:string;sourceSid?:string;title:string;reading?:string;asset:string;originalAsset?:string;photo:boolean;view?:'fullPage'|'detail';kind?:number;href?:string;hrefLabel?:string;crop?:Region;mark?:Region};

export function markedReading(text:string){
 return text.split(/\*\*(.+?)\*\*/gs).map((word,index)=>index%2?<mark key={index}>{word}</mark>:word);
}

/** Full-screen viewer for scans and photos: zoom with wheel, pinch or buttons. */
export default function Lightbox({docs,index,setIndex,onClose,labels,onDetails}:{docs:Doc[];index:number;setIndex:(i:number)=>void;onClose:()=>void;labels:Row;onDetails?:()=>void}){
 const box=useRef<HTMLDivElement>(null);
 const content=useRef({w:1,h:1});
 const [natural,setNatural]=useState<{sid:string;w:number;h:number}>();
 const doc=docs[index],crop=doc.crop,mark=doc.mark;
 const {t,setT,moving,zoomBy}=useZoomPan(box,{min:mark ? .02 : .2,max:8,content,margin:100});
 const ready=natural?.sid===doc.sid;
 const focused=useRef(true);
 const fit=useCallback((onMark=focused.current)=>{
  const stage=box.current;
  if(!stage)return;
  const {w,h}=content.current;
  const W=stage.clientWidth,H=stage.clientHeight;
  const full=Math.min(W/w,H/h,1.6);
  if(!full)return;
  const k=onMark&&mark?Math.max(full,Math.min(.84*W/(mark[2]*w),.55*H/(mark[3]*h),5*full,3)):full;
  const x=onMark&&mark?mark[0]+mark[2]/2:.5;
  const y=onMark&&mark?mark[1]+mark[3]/2:.5;
  focused.current=onMark;
  setT({k,x:W/2-w*k*x,y:H/2-h*k*y});
 },[mark,setT]);
 const loaded=(image:HTMLImageElement)=>{
  const w=image.naturalWidth,h=image.naturalHeight;
  content.current=crop?{w:crop[2]*w,h:crop[3]*h}:{w,h};
  setNatural({sid:doc.sid,w,h});
  fit(true);
 };
 useEffect(()=>{
  const key=(event:KeyboardEvent)=>{
   if(event.key==='Escape'){event.preventDefault();event.stopImmediatePropagation();onClose()}
   else if(event.key==='ArrowRight'&&index<docs.length-1)setIndex(index+1);
   else if(event.key==='ArrowLeft'&&index>0)setIndex(index-1);
  };
  addEventListener('keydown',key,true);
  return()=>removeEventListener('keydown',key,true);
 },[index,docs.length,onClose,setIndex]);
 useEffect(()=>{
  const stage=box.current;
  if(!stage)return;
  const observer=new ResizeObserver(()=>fit());
  observer.observe(stage);
  return()=>observer.disconnect();
 },[fit]);
 const transform='translate('+t.x+'px,'+t.y+'px) scale('+t.k+')';
 return <div className="lightbox" role="dialog" aria-modal="true" aria-label={doc.title}>
  <div className="lb-head"><div>{(docs.length>1||doc.hrefLabel&&!mark)&&<small>{index+1} / {docs.length}{doc.hrefLabel?' · '+labels.storyPic:''}</small>}<p>{doc.title}</p></div><button autoFocus={!!mark} onClick={onClose} aria-label={labels.close}>×</button></div>
  <div ref={box} className={'lb-stage'+(moving?' moving':'')} onDoubleClick={()=>fit()}>
   {crop?<div key={doc.sid} className={'lb-crop'+(ready?' ready':'')} style={{width:ready?crop[2]*natural.w:0,height:ready?crop[3]*natural.h:0,transform}}>
    <img src={doc.asset} alt={doc.title} draggable={false} className="ready" style={ready?{left:-crop[0]*natural.w,top:-crop[1]*natural.h,width:natural.w,height:natural.h}:undefined} onLoad={e=>loaded(e.currentTarget)}/>
   </div>:<>
    <Upright key={doc.sid} src={doc.asset} alt={doc.title} draggable={false} className={ready?'ready':''} style={{transform}} onLoad={e=>loaded(e.currentTarget)}/>
    {mark&&ready&&<span className="lb-mark" aria-hidden="true" style={{
      left:t.x+t.k*mark[0]*natural.w,top:t.y+t.k*mark[1]*natural.h,
      width:t.k*mark[2]*natural.w,height:t.k*mark[3]*natural.h
    }}/>}
   </>}
  </div>
  {doc.reading&&<p className="lb-reading">{mark?markedReading(doc.reading):doc.reading}</p>}
  <div className="lb-foot">
   <div className="lb-tools">
    {(!mark||docs.length>1)&&<button onClick={()=>setIndex(index-1)} disabled={index===0} aria-label={labels.prev}>‹</button>}
    <button onClick={()=>zoomBy(1/1.4)} aria-label={labels.zoomOut}>−</button>
    <button onClick={()=>zoomBy(1.4)} aria-label={labels.zoomIn}>+</button>
    <button onClick={()=>fit(!mark)} aria-label={mark?labels.fullPage:labels.recenter} title={mark?labels.fullPage:undefined}>⤢</button>
    {mark&&<button onClick={()=>fit(true)} aria-label={labels.detail} title={labels.detail}>⌖</button>}
    {(!mark||docs.length>1)&&<button onClick={()=>setIndex(index+1)} disabled={index>=docs.length-1} aria-label={labels.next}>›</button>}
   </div>
   {onDetails?<button className="lb-details" onClick={onDetails}>{labels.feedOpenDoc}</button>
    :<a href={doc.href||doc.originalAsset||doc.asset} target="_blank" rel="noreferrer">{doc.hrefLabel||labels.openOriginal}{'\u00a0↗'}</a>}
  </div>
 </div>
}
