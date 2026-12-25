'use client';
import {useEffect,useState,type ImgHTMLAttributes} from 'react';
/**
 * A print photographed at an angle is shown standing straight. The house straightens its working copy before a portrait
 * is made and records the turn in the restoration's recipe (`straighten_deg`, degrees counter-clockwise; the drawing
 * skill, "Восстановление снимка"). The stored original stays as it is - its checksum is the proof of what the family
 * holds - so the reader turns it for the eye: the whole print on a transparent ground, nothing cut to hide the corners.
 * A picture with no recorded turn is shown as it is.
 */
const turns=new Map<string,number>();
let pending:unknown;
// The tree need not walk every page and every paper before showing a name.
export function registerTurns(data:any){
 turns.clear();
 // A family that comes in parts brings them listed: not every part is here yet.
 if(data?.parts)for(const [asset,deg] of Object.entries<number>(data.parts.turns))turns.set(asset,deg);
 else pending=data;
}
/** Every original whose recipe records a turn, wherever in the family's data the recipe stands. */
function readTurns(data:unknown){
 const seen=new Set<object>();
 const walk=(o:any)=>{if(!o||typeof o!=='object'||seen.has(o))return;seen.add(o);if(Array.isArray(o)){o.forEach(walk);return}
  const r=o.recipe,deg=Number(r?.straighten_deg);if(typeof r?.original_asset==='string'&&deg&&Number.isFinite(deg))turns.set(r.original_asset,deg);
  for(const v of Object.values(o))walk(v)};
 walk(data);
}
export function turnOf(src?:string){
 if(!src)return 0;
 if(pending){readTurns(pending);pending=undefined}
 return turns.get(src)||0;
}
const made=new Map<string,Promise<string>>();
function turned(src:string,deg:number){
 const key=deg+'|'+src;let p=made.get(key);if(p)return p;
 p=new Promise<string>((done,fail)=>{const img=new Image();img.decoding='async';
  img.onload=()=>{const a=deg*Math.PI/180,w=img.naturalWidth,h=img.naturalHeight,c=Math.abs(Math.cos(a)),s=Math.abs(Math.sin(a));
   const canvas=document.createElement('canvas');canvas.width=Math.ceil(w*c+h*s);canvas.height=Math.ceil(w*s+h*c);
   const ctx=canvas.getContext('2d');if(!ctx){fail(new Error('no canvas'));return}
   ctx.imageSmoothingQuality='high';ctx.translate(canvas.width/2,canvas.height/2);ctx.rotate(-a);ctx.drawImage(img,-w/2,-h/2);
   canvas.toBlob(b=>b?done(URL.createObjectURL(b)):fail(new Error('no blob')),'image/png')};
  img.onerror=fail;img.src=src});
 made.set(key,p);return p;
}
/** The address to show a picture by: itself, or its upright copy once made (undefined meanwhile, never the leaning print). */
export function useUpright(src?:string){
 const deg=turnOf(src);const [ready,setReady]=useState<{src:string;url:string}>();
 useEffect(()=>{if(!src||!deg)return;let live=true;turned(src,deg).then(url=>{if(live)setReady({src,url})},()=>{if(live)setReady({src,url:src})});return()=>{live=false}},[src,deg]);
 return !deg?src:ready?.src===src?ready.url:undefined;
}
/** An <img> that stands a turned print upright. */
export function Upright({src,className,...rest}:ImgHTMLAttributes<HTMLImageElement>&{src:string}){
 const url=useUpright(src);
 // eslint-disable-next-line @next/next/no-img-element, jsx-a11y/alt-text
 return <img {...rest} src={url} className={[className,turnOf(src)?'upright':''].filter(Boolean).join(' ')||undefined}/>;
}
