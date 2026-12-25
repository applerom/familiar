import {random,type Ink,type Light} from './meadow-grass';

export function wash(c:Ink,y:number,end:number,...colors:string[]){
 const g=c.createLinearGradient(0,y,0,end);
 colors.forEach((v,i)=>g.addColorStop(i/(colors.length-1),v));
 return g;
}
export function dot(c:Ink,x:number,y:number,r:number,col:string,ry=r){
 c.fillStyle=col;c.beginPath();c.ellipse(x,y,r,ry,0,0,6.284);c.fill();
}
export function glow(c:Ink,x:number,y:number,r:number,col:string){
 const g=c.createRadialGradient(x,y,0,x,y,r);g.addColorStop(0,col);g.addColorStop(1,col.slice(0,7)+'00');
 c.fillStyle=g;c.fillRect(x-r,y-r,2*r,2*r);
}
export function shape(c:Ink,path:string,fill:string|CanvasGradient,stroke?:string,width=1){
 const p=new Path2D(path);c.fillStyle=fill;c.fill(p);
 if(stroke){c.lineWidth=width;c.strokeStyle=stroke;c.stroke(p)}
}
export function line(c:Ink,x:number,y:number,u:number,v:number,width:number,color:string){
 c.strokeStyle=color;c.lineWidth=width;c.beginPath();c.moveTo(x,y);c.lineTo(u,v);c.stroke();
}
export function paper(c:Ink,w:number,h:number){
 const tile=document.createElement('canvas');tile.width=tile.height=192;
 const g=tile.getContext('2d')!,im=g.createImageData(192,192),r=random(192);
 for(let i=0;i<im.data.length;i+=4){
  const k=r()*255;im.data.set([k,k,k,27],i);
 }
 g.putImageData(im,0,0);
 c.save();c.globalCompositeOperation='overlay';c.fillStyle=c.createPattern(tile,'repeat')!;c.fillRect(0,0,w,h);c.restore();
}

// Pigment and the distant silhouettes stay on a separate, static plane.
export function landscape(c:Ink,w:number,h:number,light:Light){
 const r=random(71),fog=light==='fog',gold=light==='gold',yard=light==='yard';
 const x=w*(gold?.51:.647),y=h*(gold?.303:.314),scale=Math.min(w*1.35,h);
 const sky=fog?['#384e63','#8597a8','#bdc6c6','#edefdf','#bdccbf']:
  yard?['#194969','#377fa2','#9bc6c1','#ffeac2','#e1b481']:
  gold?['#404463','#ab6256','#ff9e50','#ffed95','#d88438']:
  ['#353858','#83668a','#db828b','#ffae79','#fff0ad'];
 c.fillStyle=wash(c,0,h*.385,...sky);c.fillRect(0,0,w,h);
 // Thin streaks collect into long, torn clouds.
 for(let k=0;k<37;k++){
  const cx=r()*w,cy=r()*h*.34,rad=(.025+r()*.24)*scale;
  const col=k%3===0?'#472e5660':yard?'#fff5ce80':'#ffce9c62';
  c.globalAlpha=fog?.056:.14;
  for(let i=0;i<39;i++){
   const off=r()-.5;
   dot(c,cx+off*rad*2,cy+off*scale*.019+r()*scale*.015,rad*(r()*.47+.06),col,(.5+r()*scale*.008)*(yard?2:1));
  }
 }
 c.globalAlpha=1;
 if(!fog){
  glow(c,x,y,scale*.37,'#ffc471b0');glow(c,x,y,scale*.149,'#fff396c7');
  glow(c,x,y,scale*.057,'#ffffceb8');dot(c,x,y,scale*(gold?.058:.032),'#ffffdf');
 }
 for(let layer=0;layer<4;layer++){
  const base=h*(.365+layer*.015);
  const color=(fog?['#b0bcbc','#95a7aa','#96a5a2','#778f90']:
   yard?['#b3a78a','#929a81','#66765b','#465741']:
   ['#d58f79','#ae7270','#805767','#454052'])[layer];
  c.fillStyle=color;
  let last=0;
  for(let j=0;j<w+4;j+=2){
   last=last*.89+r()*.0019;
   const d=(j-x)/w;
   const z=base-(.014*Math.sin(10*d+layer*2)+last+.093*d*d)*scale;
   c.fillRect(j,z,3,h*.465-z);
   if(layer>0&&r()<.43)dot(c,j,z,scale*(.001+r()*.006),color,scale*(.001+r()*.011));
  }
  c.fillStyle=wash(c,base-.034*scale,base+.008*scale,'#ffd9a900',fog?'#dddcdcbf':'#ffc48984');
  c.fillRect(0,base-.04*scale,w,.051*scale);
 }
 c.fillStyle=wash(c,h*.41,h*.94,...(fog?['#afbcb2','#63786b','#213d44']:['#b79958','#736b39','#192d2c']));c.fillRect(0,h*.41,w,h*.65);
 if(!yard){
  // Backwater catches the same light in the gaps between low banks.
  c.save();c.scale(w,h);
  shape(c,'M0 .371 Q.42 .361 .81 .374 Q.77 .381 .27 .384 Q.63 .388 1 .383 L1 .403 Q.4 .396 0 .424 L0 .4 Q.3 .393 .52 .393 Q-.03 .39 .106 .38 L.53 .376 Q.3 .37 0 .378Z',wash(c,.367,.423,fog?'#deded5':'#ffdba2',fog?'#8faaa9':'#ae7980'));
  c.restore();
  for(let i=0;i<310;i++){
   c.fillStyle=r()<.5?'#ffedb85a':'#55395e36';
   c.fillRect(r()*w,h*(.368+r()*.047),r()*w*.055,.23+r()*.8);
  }
  if(!fog){
   willow(c,r,w*.87,h*.396,scale*.106,'#3e3644','#56415572');
   willow(c,r,w*.975,h*.402,scale*.143,'#383344','#4c405469');
   willow(c,r,w*.095,h*.423,scale*.233,'#262539','#3531468c');
   willow(c,r,-.025*w,h*.434,scale*.284,'#242536','#3030449c');
   glow(c,x,y+h*.047,scale*.233,'#ffb15689');
   dot(c,x,y,scale*(gold?.058:.032),'#fffee0');
   for(let i=0;i<53;i++){
    c.fillStyle='#ffeda5';c.fillRect(x+(r()-.5)*scale*.13,h*(.37+r()*.027),r()*8,r()*1.4);
   }
   for(let i=0;i<6;i++){
    const a=w*.34+scale*(i*.024+r()*.015),b=h*.25+scale*(.013*Math.sin(i)+r()*.016);
    c.save();c.translate(a,b);c.scale(scale*.0008,scale*.0008);
    shape(c,'M-11 -4 Q-4 -5 0 0 Q4 -8 12 -7 Q4 -6 0 3 Q-5 -3 -11 -4','#4e3543');c.restore();
   }
  }
 }
 c.fillStyle=wash(c,h*.345,h*.47,'#ffeeb500',fog?'#dce4de99':yard?'#fff2c300':'#ffcd8a28',fog?'#c5cfae88':'#fff0ae00');
 c.fillRect(0,h*.345,w,.15*h);
 paper(c,w,h);
}

// Old pollards with broken branches and drooping leaves.
export function willow(c:Ink,r:()=>number,left:number,foot:number,size:number,tint:string,leaf:string){
 c.save();c.translate(left,foot);c.scale(size/100,size/100);
 shape(c,'M-12 1Q-1 -5 -8 -34L-24 -56L-3 -38Q4 -55 -13 -78L-1 -67L2 -91Q4 -63 6 -51L30 -82L12 -51L5 -32Q-3 -6 15 1Z',tint);
 for(let j=0;j<20;j++){
  const x0=r()*64-32,y0=-56-r()*36+Math.abs(x0)*.35;
  line(c,0,-36,x0,y0,1+r(),tint);
  for(let i=0;i<22;i++){
   const a=x0+24*r()-12,b=y0+21*r()-13;
   dot(c,a,b,r()*6+2,leaf,3+r()*8);
   for(let v=0;v<6;v++)dot(c,a+r()*13-5,b+r()*18-8,.4+r()*2,leaf,.8+r()*3);
   if(r()<.59){
    const hanging=r()*32+8;
    line(c,a,b,a-2,b+hanging,.55,tint);
    for(let m=0;m<8;m++)dot(c,a+r()*5-3,b+r()*hanging,.36+r(),leaf,.8+r()*3);
   }
  }
 }
 c.restore();
}
