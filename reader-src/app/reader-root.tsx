'use client';
import {useCallback,useEffect,useState} from 'react';
import Family from './family';
import {loadMessage,loadReader,siteURL} from './reader-profile';
type Loaded=Awaited<ReturnType<typeof loadReader>>;
// A desk script on this page reads the family from here, once the tree is drawn, instead of asking for it again.
let share=(_:Loaded)=>{};
(window as any).familiarReader=new Promise<Loaded>(done=>{share=done});
export default function ReaderRoot(){
 const [loaded,setLoaded]=useState<Loaded>();const [error,setError]=useState('');
 useEffect(()=>{const url=new URLSearchParams(location.search).get('profile')||siteURL('reader-profile.json');const target=new URL(url,location.href);if(target.origin!==location.origin){setError(loadMessage('host','Reader profile must use this host'));return}loadReader(url,true).then(setLoaded).catch(e=>setError(String(e)))},[]);
 const onDrawn=useCallback(async()=>{
  if(!loaded)return;
  for(const tag of document.querySelectorAll<HTMLElement>('[data-reader-later]')){
   const path=tag.dataset.readerLater!;
   if(tag.tagName==='LINK'){const link=tag as HTMLLinkElement;link.rel='stylesheet';link.href=path}
   else{const script=document.createElement('script');script.src=path;script.async=false;tag.replaceWith(script)}
   delete tag.dataset.readerLater;
  }
  if('full' in loaded&&loaded.full){
   const all=await loaded.full();
   // Replacing a moving tree interrupts the slide and delays the next tap.
   // Keep the already usable kinship links until this transition settles.
   const motion=document.querySelector('.tree-canvas')?.getAnimations?.({subtree:true})||[];
   await Promise.allSettled(motion.filter(a=>'transitionProperty' in a).map(a=>a.finished));
   const show=()=>{setLoaded(all);all.later.drawn();share(all)};
   if(window.requestIdleCallback)window.requestIdleCallback(show,{timeout:500});else requestAnimationFrame(show);
  }else{loaded.later?.drawn();share(loaded)}
 },[loaded]);
 if(!loaded)return <main className="loading">{error||'…'}</main>;
 return <Family initialData={loaded.data} signedInViewer={loaded.viewer} drawing={'full' in loaded} later={'later' in loaded?loaded.later:undefined} onDrawn={onDrawn}/>;
}
