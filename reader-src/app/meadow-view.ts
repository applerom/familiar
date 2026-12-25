import {grass,flatGrass,type Field,type Ink,type Light} from './meadow-grass';
import {landscape} from './meadow-light';

export function view(stage:HTMLElement,paint:(c:Ink,f:Field,now:number)=>boolean,advance:(f:Field,now:number)=>void,detail:(c:Ink,f:Field)=>void){
 const [back,gl,flat,front]=stage.querySelectorAll<HTMLCanvasElement>(':scope > canvas');
 // Leave only the grass on the GPU command queue, also on wide displays.
 const ink:CanvasRenderingContext2DSettings={willReadFrequently:true};
 const c=front.getContext('2d',ink)!,base=back.getContext('2d',{alpha:false,...ink})!;
 const hay=flat.getContext('2d',ink)!;
 let gpu:ReturnType<typeof grass>,simple:ReturnType<typeof flatGrass>|undefined;
 function restore(){
  try{gpu=grass(gl)}catch{gpu=undefined}
  background=undefined;queue();
 }
 const reduced=matchMedia('(prefers-reduced-motion: reduce)');
 const f:Field={w:1,h:1,walk:0,sweep:0,light:'rose',side:0,dew:1,still:reduced.matches,quality:0,time:0};
 let frame=0,last=0,slow=0,fast=0,background:Light|undefined;
 try{gpu=grass(gl)}catch{}
 function queue(){
  if(!frame&&!document.hidden)frame=requestAnimationFrame(draw);
 }
 function lost(e:Event){e.preventDefault();gpu=undefined;gl.hidden=true;background=undefined;queue()}
 function draw(now:number){
  frame=0;
  if(document.hidden)return;
  f.still=reduced.matches;
  f.time=now*.001;
  const dt=last?now-last:0;last=now;
  if(dt>21&&dt<500){slow+=3;fast=0}
  else if(dt<18.5){slow=Math.max(slow-.28,0);fast++}
  if(slow>=16&&f.quality<4){f.quality++;slow=0}
  if(fast>360&&f.quality>0){f.quality--;fast=0}
  advance(f,now);
  if(background!==f.light){
   background=f.light;landscape(base,f.w,f.h,background);
   detail(base,f);
   gl.hidden=!gpu||f.light==='gold';flat.hidden=!!gpu||f.light==='gold';
   simple=!gpu&&f.light!=='gold'?flatGrass(hay,f.w,f.h,f.light):undefined;
  }
  if(f.light!=='gold'){
   if(gpu)gpu.paint(f);else simple?.(f);
  }
  {
   const pixel=Math.min(devicePixelRatio,1.42,Math.sqrt(2100000/(f.w*f.h)))*[1,.76,.76,.66,.55][f.quality];
   const width=Math.max(1,Math.round(f.w*pixel));
   if(front.width!==width){
    front.width=width;front.height=Math.max(1,Math.round(f.h*pixel));
    c.setTransform(pixel,0,0,pixel,0,0);
   }
  }
  c.clearRect(0,0,f.w,f.h);
  if(paint(c,f,now))queue();else last=0;
 }
 function resize(){
  f.w=Math.max(1,stage.clientWidth);f.h=Math.max(1,stage.clientHeight);
  const pixel=Math.min(devicePixelRatio,2,Math.sqrt(2100000/(f.w*f.h)));
  for(const canvas of [front,back,flat]){
   const k=canvas===flat?1:canvas===front?Math.min(pixel,1.42):pixel;
   canvas.width=Math.round(f.w*k);canvas.height=Math.round(f.h*k);
   canvas.getContext('2d')!.setTransform(k,0,0,k,0,0);
  }
  background=undefined;queue();
 }
 // A device reset may also discard a 2D layer independently of WebGL.
 for(const layer of [front,back,flat])layer.addEventListener('contextrestored',resize);
 const observer=new ResizeObserver(resize);observer.observe(stage);
 gl.addEventListener('webglcontextlost',lost);gl.addEventListener('webglcontextrestored',restore);
 document.addEventListener('visibilitychange',queue);
 reduced.addEventListener('change',queue);
 return {queue,f,free(){
  cancelAnimationFrame(frame);observer.disconnect();gpu?.free();
  for(const layer of [front,back,flat])layer.removeEventListener('contextrestored',resize);
  gl.removeEventListener('webglcontextrestored',restore);
  gl.removeEventListener('webglcontextlost',lost);document.removeEventListener('visibilitychange',queue);
  reduced.removeEventListener('change',queue);
 }};
}
