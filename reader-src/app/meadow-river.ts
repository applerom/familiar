import {type Field,type Ink,clamp,random} from './meadow-grass';
import {wash,dot,line,glow,shape} from './meadow-light';
import {type Calendar,type Voice,lastYear} from './meadow-rhythm';

export function rows(cal:Calendar){
 const far=cal.voices.filter(v=>!v.summer);
 return [...far,undefined,...cal.voices.filter(v=>v.summer)];
}
export function bank(cal:Calendar,i:number){
 const own=cal.voices.filter(v=>!v.summer).length;
 return i<own?.433+.16*i/Math.max(1,own-1):.725+(i-own)*.074;
}
export function point(cal:Calendar,k:number){return .057+.886*k/(cal.through-cal.from+1)}
export function yearAt(cal:Calendar,x:number){
 return cal.from+Math.min(cal.through-cal.from,Math.floor(clamp((x-.057)/.886)*(cal.through-cal.from+1)));
}
function bend(x:number){return -.016*Math.sin(x*5+.71)+.011*Math.sin(x*10)}
export function nearest(cal:Calendar,x:number,y:number){
 const list=rows(cal);
 let best=-1,d=.063;
 for(let i=0;i<list.length;i++){
  const [a,b]=limits(cal,list[i]);
  if(x<a-.014||x>b+.014)continue;
  const delta=Math.abs(bank(cal,i)+bend(x)-y);
  if(delta<d){best=i;d=delta}
 }
 return best;
}
function interval(cal:Calendar,voice?:Voice){
 let start=0,end=cal.through-cal.from+1;
 if(voice?.summer)start=voice.summer-cal.from+.5;
 if(voice?.until){
  const y=lastYear(voice);
  const fraction=(Date.parse(voice.until)-Date.UTC(y,0,1))/(Date.UTC(y+1,0,1)-Date.UTC(y,0,1));
  end=y-cal.from+fraction;
 }
 return [Math.max(0,start),Math.min(end,cal.through-cal.from+1)];
}
export function limits(cal:Calendar,voice?:Voice){
 return interval(cal,voice).map(k=>point(cal,k));
}
// A stroke leaves a fan of stems. The first vector advances along the
// lane and the second spans it. The same fans turn away into perspective
// when the mower looks back. The player's pressure changes their curl.
function hay(c:Ink,r:()=>number,x:number,y:number,dx:number,dy:number,nx:number,ny:number,
 own:boolean,curl:number,distant=false){
 const colors=distant?
  (own?['#273638ac','#a59560','#dccc83','#f1e8b3','#faf6ce']:['#162635ba','#52605a','#868866','#a5ab82','#dadcb1']):
  (own?['#402926bb','#b1712f','#eaae44','#ffda64','#fff4ac']:['#352329b5','#844b22','#ba7c29','#e7ab41','#ffdb78']);
 const weight=distant?.86:Math.min(1.55,.65+Math.abs(dx)*.025);
 const count=distant?Math.min(8,Math.ceil(dy*2)):Math.max(1,Math.min(13,Math.round(dx*.53)));
 for(let j=0;j<colors.length;j++){
  c.strokeStyle=colors[j];c.lineWidth=weight*[2.4,2,1.52,1,.62][j];c.beginPath();
  const drift=.12+curl*.44;
  for(let i=0;i<count;i++){
   const a=r(),b=r(),u=.91-a*.83-j*.055,v=.51-.28*b+(r()-.5)*.4;
   const tip=u-.29-r()*.63,top=-.47+.41*a+.14*b-r()*.31;
   const hook=u+.25+drift+r()*.39;
   c.moveTo(x+dx*u+nx*v,y+dy*u+ny*v);
   const lean=.05+r()*.32;
   c.quadraticCurveTo(x+dx*hook-nx*lean,y+dy*hook-ny*lean,x+dx*tip+nx*top,y+dy*tip+ny*top);
  }
  c.stroke();
 }
}

export function rearView(cal:Calendar,strokes:number[]){
 const image=document.createElement('canvas'),g=image.getContext('2d',{willReadFrequently:true})!;
 let count=-1,pressure=-1;
 return (c:Ink,f:Field)=>{
  const {w,h}=f,n=strokes.length;
  if(count!==n||pressure!==strokes[n-1]||image.width!==w||image.height!==h){
   image.width=w;image.height=h;
   count=n;pressure=strokes[n-1];
   const r=random(629),lanes=rows(cal);
   g.fillStyle=wash(g,h*.41,h,'#abb6ac00','#516d62','#334e4c','#1d383e');g.fillRect(0,h*.41,w,h*.59);
   for(const color of ['#172f3e99','#8290568c','#dbd69787']){
    g.beginPath();g.strokeStyle=color;
    for(let i=0;i<3200;i++){
     const x=r()*w,d=r(),y=(.46+.63*d)*h;
     g.moveTo(x,y);g.lineTo(x+h*d*(r()-.67)*.07,y-h*d*.09*r());
    }
    g.stroke();
   }
   const total=Math.max(n,13);
   for(const [i,voice] of lanes.entries()){
    const [a,b]=interval(cal,voice),end=Math.min(n,b);
    const off=(i+.5)/lanes.length-.5;
    const plot=(k:number)=>{
     const depth=Math.max(0,1-(n-k)/total)**1.53;
     const x=w*(.47+off*(.29+depth*.82)+.018*Math.sin(k*.21));
     return [x,h*(.453+depth*.549),w*(.035+.115*depth)*(voice?.summer?.58:voice?.until?.86:1)];
    };
    for(let k=a;k<end;k++){
     const [x,y,width]=plot(k),[xx,yy]=plot(Math.min(end,k+1));
     hay(g,r,x,y,xx-x,yy-y,-width,0,!voice,voice?.42:strokes[Math.floor(k)],true);
    }
    if(b<n&&b>a){
     const [x,y]=plot(b);
     glow(g,x,y,w*.031,'#ffec9abd');
    }
   }
   g.fillStyle=wash(g,h*.423,h*.627,'#d9e3dd00','#d9e3dd60','#c7d5d300');g.fillRect(0,h*.423,w,h*.21);
  }
  c.drawImage(image,0,0);
 };
}

export function river(c:Ink,w:number,h:number,cal:Calendar,help:boolean,strokes:number[]){
 const r=random(84),m=Math.min(w,h);
 c.fillStyle=wash(c,.371*h,h,'#ffc25200','#85643b','#544834','#284140','#1b2b35');
 c.fillRect(0,.37*h,w,h*.63);
 // Water catches long, level streaks of light.
 function ribbon(y:number,x1:number,x2:number,span:number,colors:string[]){
  for(let n=0;n<colors.length;n++){
   c.fillStyle=colors[n];
   c.beginPath();
   const v=n===0?0:(n-1)/(colors.length-1)*span-span*.39,thick=n===0?span*.51:span*.101;
   for(const side of [1,-1]){
    for(let i=0;i<=82;i++){
     const x=x1+(x2-x1)*(side>0?i:82-i)/82;
     c.lineTo(x*w,h*(y+bend(x)+v+side*thick+.005*r()));
    }
   }
   c.fill();
  }
  for(const color of ['#ffedad75','#162b344a']){
   c.lineWidth=.92;c.strokeStyle=color;c.beginPath();
   for(let i=0;i<(x2-x1)*1280;i++){
    const x=x1+r()*(x2-x1),v=(r()-.5)*span,top=(y+bend(x)+v)*h;
    c.moveTo(x*w,top);
    c.lineTo(x*w-(r()*.018+.003)*m,top);
   }
   c.stroke();
  }
 }
 for(const color of ['#40242e48','#dca14343','#49332065']){
  c.strokeStyle=color;c.lineWidth=1.2;c.beginPath();
  for(let i=0;i<2640;i++){
   const x=r()*w,y=h*(.41+r()*.56);
   c.moveTo(x,y);c.lineTo(x-m*r()*.019,y+m*r()*.032);
  }
  c.stroke();
 }
 // Long shadows run out from the willows along the banks.
 for(const x of [.02,.12,.87,.96]){
  const g=wash(c,.4*h,.74*h,'#2c233a81','#33253d00');
  c.fillStyle=g;c.beginPath();c.moveTo(w*x,h*.4);c.lineTo(w*(x+x-.61),h*.84);c.lineTo(w*(x+x-.45),h*.84);c.fill();
 }
 ribbon(.661,0,1,.046,['#f0ab54','#354154','#4b5662','#92766a','#344853','#162f3d']);
 const list=rows(cal);
 for(const [i,v] of list.entries()){
  const [a,b]=limits(cal,v),y=bank(cal,i),width=v?.summer?.028:v?.until?.038:.049;
  const [start,end]=interval(cal,v);
  for(let k=start;k<end;k++){
   const x=point(cal,k),next=point(cal,Math.min(end,k+1));
   const u=v?.28+r()*.49:strokes[k]??.5;
   hay(c,r,x*w,h*(y+bend(x)),(next-x)*w,(bend(next)-bend(x))*h,0,h*width*(.8+.41*r()),!v,u);
  }
  if(!v){
   // The snath laid down beside the last cut identifies our own row.
   c.save();c.translate((b-.012)*w,h*(y+bend(b)+.01));
   c.scale(m/437,m/437);c.rotate(-.48);
   line(c,0,0,0,46,3.8,'#49262b');line(c,-1,0,-1,46,1.3,'#eaa959');
   shape(c,'M1 17C13 15 13 25 1 23L1 21C9 23 9 17 1 19Z','#693622');
   shape(c,'M2 2Q-22 1 -42 10Q-27 -4 1 -3Z','#fff2c0','#55323a',1);
   c.restore();
  }
  if(v){
   const x=v.summer?a:b,top=h*(y+bend(x));
   glow(c,x*w,top,m*.057,'#ffb749b0');
   dot(c,x*w,top,m*.009,'#fff2a1');
  }
 }
 if(help){
  for(let i=0;i<16;i++){
   const x=.023*i;
   hay(c,r,x*w,h*(.867+bend(x)),w*.023,0,0,h*.014,false,.17,true);
  }
 }
 glow(c,w*.48,h*.39,h*.4,'#ffcc6d62');
}

export function marker(c:Ink,w:number,h:number,cal:Calendar,year:number,index:number){
 const x=point(cal,year-cal.from+.5),y=bend(x);
 line(c,x*w,h*.386,x*w,h*.861,1.5,'#fff4c69c');
 for(const [i,v] of rows(cal).entries()){
  const [a,b]=limits(cal,v);
  if((x<a||x>b)&&!(v&&lastYear(v)===year))continue;
  const u=w*Math.min(b,x),top=h*(bank(cal,i)+y);
  glow(c,u,top,i===index?42:19,'#fffabc99');
  dot(c,u,top,i===index?6:3,'#fffbe2');
 }
}
