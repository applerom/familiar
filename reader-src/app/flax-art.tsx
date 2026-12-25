import {memo,useId,type ReactNode} from 'react';

const repeat=(n:number,draw:(i:number)=>ReactNode)=>Array.from({length:n},(_,i)=>draw(i));
const cream='#fff3c9',ink='#153e43',red='#d64626',gold='#ffbc40';
export function Spark({x,y,r=1}:{x:number;y:number;r?:number}){
 return <path transform={`translate(${x} ${y}) scale(${r})`} d="M0-12Q1-1 9 0 1 1 0 12-1 1-9 0-1-1 0-12" fill="#ffffdd"/>;
}

export function Kite({role}:{role:number}){
 return <g strokeLinejoin="round">
  <path d="M0-45 38-9 0 53-38-9Z" stroke="#743829" strokeWidth="4" fill={role?'#ffbf35':'#ec4622'}/>
  <path d="M0-45 38-9H0ZM0 53-38-9H0Z" fill={role?'#e98a20':'#b7251e'}/>
  <path d="M0-45 38-9 0 53-38-9ZM-38-9H38M0-45V53" fill="none" stroke={cream} strokeWidth="1.6"/>
  <path d="M-25-13 0-36 25-13M-24 0 0 40 24 0" fill="none" stroke={cream} strokeDasharray="2 4" strokeWidth="2"/>
  {role?<g>{repeat(12,i=><path key={i} transform={`translate(0 -5) rotate(${30*i})`} d="M-2-14 0-23 2-14Z" fill={cream}/>)}
    <circle cy="-5" r="13" fill={cream}/><circle cy="-5" r="8" fill={gold}/></g>:
   <path fill={cream} d="M-31-12Q-15-13-6-4L-1-14 4-16 8-20 7-14 4-11 5-6Q16-18 29-20L15-8 9 2 2 4 9 19-1 11-11 23-6 3-13 1-21-7Z"/>}
  {[-1,1].map(s=><path key={s} transform={`scale(${s} 1)`} fill={role?red:gold} d="M36-10Q47-7 48 5L42 2 39 8Z"/>)}
 </g>;
}

function Children({flying,role}:{flying:boolean;role:number}){
 return <g>
  <g transform="translate(0 0)">
   <path fill="#693828" d="M-23 17Q-30 27-23 34-32 40-24 46-31 50-25 57L-19 59Q-12 53-17 47-8 43-14 35-6 29-10 22Z"/>
   <path fill={red} d="M-22 55-32 51-32 61-23 58-17 63-14 55Z"/>
   <path d="M-10 27Q-22 29-20 54L-30 89 23 89 13 51Q31 39 14 29Z" fill={cream}/>
   <path fill="#137274" d="M-19 32-12 28Q-4 42 13 29L18 36 13 52 28 87H-28L-14 51Z"/>
   <path d="M-16 53H15M-24 77H23" stroke={red} strokeWidth="5"/>
   <path d="M-22 71H20M-24 81H24" stroke={gold} strokeDasharray="3 3" strokeWidth="2"/>
   <path d="M-3 39 2 44-3 49-8 44Z" fill={gold}/>
   <g transform="rotate(8)">
    <path d="M-31 20Q-34-18-9-24 18-31 26-3L20 21-4 30Z" fill="#972f24"/>
    <path d="M-30 20Q-32-14-13-22 7-32 23-11L-6 4Z" fill={red}/>
    <path d="M-27 4Q-13-18 13-16" stroke={gold} strokeWidth="3" strokeDasharray="3 4" fill="none"/>
    <path d="M-21 4Q-13-19 16-11L22 4Q29 7 22 10 24 24 6 26-15 25-14 15-23 15-21 4" fill="#ffbc86"/>
    <path d="M-22 6Q-15-20 12-15L22-6Q8-9 0-1L9-9Q-4-7-13 10Z" fill="#603429"/>
    <path d="M-17 15-28 25-12 24-7 33-4 22Z" fill="#e24b24"/>
    <circle cx="7" cy="5" r="2.4" fill="#3c2922"/><circle cx="20" cy="3" r="1.7" fill="#3c2922"/>
    <ellipse cx="0" cy="12" rx="5" ry="3" fill="#f6835f"/>
    <path d="M9 15Q14 19 18 13" stroke="#813625" strokeWidth="2" fill="none"/>
   </g>
   <path d="M-17 38Q-10 60 17 51" fill="none" stroke="#f8d7a1" strokeWidth="13" strokeLinecap="round"/>
   <path d="M3 46 8 58" stroke={red} strokeWidth="5"/><circle cx="18" cy="51" r="7" fill="#ffb479"/>
  </g>
  <g transform="translate(57 21)">
   <path d="M-15 76-13 44 14 44 19 78 7 78 1 54-3 76Z" fill="#552f25"/>
   <path d="M-20 48Q-20 19-9 18H9Q20 21 21 50Z" fill="#e6992e"/>
   <path d="M-13 20 2 29 9 19M-17 42 20 44" fill="none" stroke="#9e3823" strokeWidth="4"/>
   <g transform={flying?'rotate(-13)':'rotate(-5)'}>
    <path d="M-20-4Q-19-22 4-20 23-17 18 5 15 23-7 20-20 19-19 7-25 5-20 2Z" fill="#ffbb80"/>
    <path d="M-24-3Q-24-22-9-21L-15-28-3-24Q13-27 21-13L26-15 20-6Q23 3 14 12L11 1 4-7 4 0-6-7-15-2-12-9Z" fill="#814229"/>
    <circle cx="-14" cy="2" r="1.8" fill="#352a23"/><circle cx="-3" cy="3" r="2.1" fill="#352a23"/>
    <ellipse cx="4" cy="9" rx="5" ry="3" fill="#f5865e"/>
    <path d="M-15 10-4 11Q-9 21-15 10" fill="#913c2a"/>
   </g>
   <path d={flying?'M-12 26-33 10M13 26 37 6':'M-12 26-28 35M14 27 31 26'} stroke="#ffc34e" strokeWidth="12" strokeLinecap="round"/>
   {!flying&&<g transform="translate(42 14) scale(.66) rotate(15)"><Kite role={role}/></g>}
   <circle cx={flying?-33:-28} cy={flying?10:35} r="6" fill="#ffb67c"/><circle cx={flying?37:31} cy={flying?6:26} r="6" fill="#ffb67c"/>
  </g>
 </g>;
}

function Mill(){
 return <g transform="translate(80 82)">
  <path d="M-14 0 15 0 21 43-20 43Z" fill="#ffda91"/>
  <path d="M-14 1 0 4 2 43-20 43Z" fill="#bf7044"/>
  <path d="M-21 1 0-19 20 1Z" fill="#8f3828"/><path d="M-17 1H18" stroke={ink} strokeWidth="4"/>
  <path d="M-9 43V26Q-1 19 4 26V43M7 11h5v9H7Z" fill="#653b2e"/>
  <g className="fx-sails">{repeat(4,i=><g key={i} transform={`rotate(${i*90+27})`}>
   <path d="M0-8V-45H10V-13Z" fill={cream} stroke="#764530"/>
   <path d="M0 0V-49" stroke="#643e2a" strokeWidth="2.7"/>
   <path d="M1-36H10M1-27H10M1-19H10" stroke="#bc9456"/>
  </g>)}<circle r="4" fill={ink}/></g>
 </g>;
}

export const Meadow=memo(function Meadow({weather,role,flight=false}:{weather:string;role:number;flight?:boolean}){
 const id=useId(),rain=weather==='rain',dew=weather==='dew',autumn=flight||weather==='dry';
 return <>
  <defs>
   <linearGradient id={id} x2="0" y2="1">
    <stop stopColor={rain?'#20435a':dew?'#1a4a60':'#087985'}/>
    <stop offset=".56" stopColor={rain?'#76adae':dew?'#9ccccc':'#7fcdb7'}/>
    <stop offset="1" stopColor={rain?'#d1d8bb':dew?'#ffc68a':'#ffe696'}/>
   </linearGradient>
   <linearGradient id={id+'g'} x2=".2" y2="1"><stop stopColor="#64852e"/><stop offset="1" stopColor="#083f40"/></linearGradient>
  </defs>
  <g transform={flight?'translate(0 148)':'translate(0 0)'}>
   <rect x="0" y={flight?-148:0} width="400" height={flight?270:128} fill={`url(#${id})`}/>
   <g transform={flight?'translate(25 -85)':'translate(0 0)'}>
    <circle cx="185" cy="58" r="56" fill="#fff394" opacity=".14"/>
    <circle cx="185" cy="58" r="42" fill="#ffdb72" opacity=".3"/>
    <circle cx="185" cy="58" r="32" fill={rain?'#cedbb8':'#ffe881'}/>
    <circle cx="185" cy="58" r="27" fill="#fff6bb"/>
   </g>
   <g className="fx-cloud" fill={rain?'#547684':'#fffad7'} opacity={rain?1:.82}>
    <path d="M-20 39Q-2 23 17 26 39 4 66 23 87 22 96 33L138 38ZM197 69Q224 52 246 58 262 42 279 51L328 68Z"/>
    <path d="M253 27Q281 20 291 21 323-10 349 16 370 10 390 20L426 26ZM-25 60H55L-25 52Z"/>
   </g>
   <path fill="#3b8477" d="M0 103Q59 80 119 105 170 74 226 91 339 51 400 85V134H0Z"/>
   {repeat(25,i=><path key={i} d={`M${i*17} 115q-9 ${-24-i%4*6} 4 ${-24-i%4*6}t9 29Z`} fill={autumn?['#b95829','#d7802e','#7b713b','#9b4531'][i%4]:'#286463'}/>)}
   {[125,170,363,29].map((x,i)=><g key={x} transform={`translate(${x} ${104-i%2*4})`}>
    <path d="M-15 2H18V21H-15Z" fill="#ffd88b"/><path d="M-21 3-10-10H11L23 3Z" fill="#ad4325"/>
    <path d="M-9 9h6v7h-6ZM5 8h6v13H5Z" fill={ink}/>
   </g>)}
   <Mill/>
   <path d="M0 129Q89 104 233 127L400 105V217H0Z" fill="#e3a238"/>
   <path d="M0 149 155 116 38 149M80 151 166 116 115 151M172 117 159 149H205Z" fill="#ffcf58"/>
   <path d="M0 131Q145 166 283 130L400 115V330H0Z" fill={`url(#${id}g)`}/>
   <path d="M-10 205Q115 120 366 165L415 154V327H0Z" fill="#07474b" opacity=".45"/>
   <g transform={flight?'translate(244 95) scale(.8)':'translate(247 74)'}>
    <Children role={role} flying={flight}/>
   </g>
   {repeat(103,i=><path key={i} transform={`translate(${(i*67+i*i*31)%401} ${154+(i*53+i*i*17)%161}) rotate(${i%57-28})`} fill={['#9aba50','#569155','#288065','#caba53'][i%4]} opacity=".6" d="M0 2Q-8-7-13-6L-2-2 2-14 3-4 12-7Z"/>)}
   {repeat(18,i=><g key={i} transform={`translate(${i%2?386-i*2:i*3} ${165+(i*47)%155}) rotate(${i*79}) scale(${.5+i%4*.25})`}>
    <path d="M0 0Q-12-13 1-8 11-15 8-4 18 4 6 6 2 15-2 7-14 10-9 0Z" fill={i%3?'#fb5526':cream}/><circle r="3" fill={i%3?ink:gold}/>
   </g>)}
  </g>
  {autumn&&<g className="fx-leaves">
   {[6,37,113,165,350,380].map((x,i)=><g key={i} transform={`translate(${x} ${(flight?205:85)+(i*47)%55}) rotate(${i*73})`}>
    <path d="M-10 3Q-3-7 9-4 5 5-10 3" fill={i%2?'#e96123':'#ffd659'}/>
    <path d="M-12 5 2-1" stroke="#98441e" fill="none"/>
   </g>)}
  </g>}
  {rain&&<g className="fx-rain" stroke="#e1fff9" strokeWidth="1.7" opacity=".6">{repeat(52,i=><path key={i} d={`M${(i*53)%452} ${(i*137)%400-70}l-9 20`}/>)}</g>}
 </>;
});


export function Guide({x,y,angle=0}:{x:number;y:number;angle?:number}){
 return <g transform={`translate(${x} ${y}) rotate(${angle})`}>
  <g className="fx-nudge">
   <circle r="19" fill="#a83119" stroke={cream} strokeWidth="2.5"/>
   <path d="M0 10V-9M-8-1 0-10 8-1" stroke={cream} strokeWidth="4" fill="none" strokeLinecap="round" strokeLinejoin="round"/>
  </g>
 </g>;
}

// All field work uses the same flax. Origin is the root, seed heads point up.
export const Sheaf=memo(function Sheaf({laid=false,retted=0}:{laid?:boolean;retted?:number}){
 const colour=[['#d18a28','#ffd25c','#ffe390'],['#b87c34','#deb264','#f6d692'],['#88654a','#c99565','#f5cd96'],['#695346','#a4836b','#cfae88']][Math.min(3,retted)];
 return <g>
  {repeat(11,i=>{
   const dx=i*7-35,h=99+(i*29+i*i*5)%48,b=i*3-15;
   return <g key={i}>
    <path d={`M${b} 2 Q${b} -55 ${dx} ${-h}`} fill="none" stroke={colour[i%3]} strokeWidth="3.1"/>
    <path d={`M${b} 0q${i%3-2} 7 ${i%5*2-4} 21m2-11-6 7m6-12 5 7`} stroke="#e9b574" fill="none" strokeWidth="1.25"/>
    <g transform={`translate(${dx} ${-h}) rotate(${dx/3})`}>
     <path d="M0 22-9 4M0 11 8-4" stroke={colour[i%3]} fill="none" strokeWidth="2"/>
     <path d="M0 46Q-12 35-11 24L1 41 11 28Q10 39 0 46" fill={i%2&&!laid?'#acbc45':colour[0]}/>
     <path d="M0-8Q-12 4 0 5 10 5 0-8M-10-2Q-19 8-10 9-2 8-10-2M9-10Q1 0 9 0 17 0 9-10" fill={colour[(i+2)%3]} stroke="#915325" strokeWidth="1"/>
     <path d="M0-5-1 2M8-7 8-4" stroke="#fff1a7" strokeWidth="1.3"/>
     {!laid&&i===3&&<g transform="translate(-2 -2)">
      {repeat(5,j=><ellipse key={j} cy="-6" rx="5" ry="7" transform={`rotate(${j*72})`} fill="#659ade" stroke="#bbecff"/>)}
      <circle r="3" fill={cream}/>
     </g>}
    </g>
   </g>;
  })}
 </g>;
});

export function Harvest({picked,index,pull,drift}:{picked:number[];index:number;pull:number;drift:number}){
 return <>
  {[68,195,322].map((x,i)=>picked.includes(i)?null:<g key={i} transform={`translate(${x} 286)`}>
   <ellipse rx="44" ry="10" fill="#082e2b" opacity=".65"/>
   <g transform={i===index?`translate(${drift} ${-pull}) rotate(${drift*.25})`:''}>
    <g transform={`rotate(${i*5-4}) scale(1 ${[1,.9,.95][i]})`}><g className="fx-sway"><Sheaf/></g></g>
   </g>
   <path d="M-39 1-24-11-24-5-13-15-9-6 1-13 9-5 25-16 20-7 41-13Q32 37-30 24Z" fill="#266748"/>
   {index<0&&<Guide x={0} y={-65}/>}
  </g>)}
  {picked.map((i,n)=><g key={i} transform={`translate(${125+n*3} ${299-10*n}) rotate(${90-n*4}) scale(.42 1.07)`}>
   <g className="fx-pluck"><Sheaf laid/></g>
  </g>)}
 </>;
}

export function Spread({side,wet,turn,drying,dried,index,pull}:{side:number;wet:number[];turn:number;drying:boolean;dried:number[];index:number;pull:number}){
 const tone=Math.round((wet[0]+wet[1])/2);
 return <>
  {[0,1,2].map(i=>{
   const dry=dried.includes(i),x=82+i*118;
   return <g key={i} transform={dry?`translate(${x} 289)`:`translate(86 ${181+48*i-(index===i?pull:0)}) rotate(90) scale(.49 1.56)`}>
    <g key={dry?'dry':side} className={dry?'fx-lift':'fx-flip'} >
     <g transform={`scale(${dry?.84:1} ${dry?.87:Math.cos(turn*Math.PI)})`}>
      <Sheaf laid retted={dry?1:tone}/>
      {!dry&&repeat(5,j=><g key={j} transform={`translate(${(j*17+i*23)%45-22} ${-12-j*25}) rotate(-90) scale(.62 1.85)`}>
       <path d="M0-9Q-11 5 0 6 11 6 0-9" fill="#70cfda" stroke="#fff8d8" strokeWidth="1.4"/>
       <circle cx="-2" cy="1" r="1.8" fill="white"/>
      </g>)}
     </g>
    </g>
    {dry&&<><path d="M-24-63Q0-55 23-63" stroke="#ac4123" strokeWidth="8" fill="none"/><Spark x={18} y={-103}/></>}
   </g>;
  })}
  {drying?index<0&&dried.length<3&&<Guide x={200} y={211}/>:wet.every(w=>w>0)&&(wet.every(w=>w>=2)||wet.some(w=>w>3))?null:<>
   <g transform="translate(48 222)">
    <path d="M0-23Q-32 0 0 23M0-23 0-8M0-23-15-25" stroke={cream} fill="none" strokeWidth="4" strokeLinecap="round"/>
   </g>
   <Guide x={200} y={232} angle={90}/>
  </>}
 </>;
}

function Chips({n,x,y}:{n:number;x:number;y:number}){
 return n?<g key={n} transform={`translate(${x} ${y})`}>{repeat(14,i=><g key={i} transform={`rotate(${i*26})`}>
  <path className="fx-chip" d={`M0 0l${i%4+3} ${i%2*9+5}-5 3Z`} fill={i%2?cream:gold}/>
 </g>)}</g>:null;
}
export function Tools({scutch,n,travel}:{scutch:boolean;n:number;travel:number}){
 return <g>
  <ellipse cx="198" cy="296" rx="166" ry="16" fill="#0b302d" opacity=".58"/>
  {scutch?<g>
   <path d="M64 294 81 127 180 119 188 295Z" fill="#793c24"/>
   <path d="M74 291 91 133 181 126 186 291Z" fill="#ba6836"/>
   <path d="M91 133 81 127 167 119 181 126Z" fill="#ffc36a"/>
   <path d="M103 252 106 155 116 245M143 179 143 254M157 242 164 153" fill="none" stroke="#934425" strokeWidth="3"/>
   {repeat(29,i=><path key={i} d={`M${98+i*2.7} 132Q${121+i*3} 91 ${148+i*2} 146T${178+i*2+Math.sin(i)*16} ${274+(i*13)%26}`} fill="none" stroke={i%3?(i%4<n?'#fff0c8':'#e0ad58'):'#c68942'} strokeWidth="3.5"/>)}
   {repeat(16,i=>i%4>=n?<path key={i} transform={`translate(${156+i*19%62} ${166+i*31%94}) rotate(${i*31%44-17})`} d="M-2-9 2-3 3 12-1 10Z" fill="#92502a"/>:null)}
   <g transform={`translate(315 ${134+travel*122}) rotate(${travel*-36+18})`}>
    <g key={n} className={n?'fx-swipe':''}>
     <path fill="#8f4425" d="M33 3Q44 13 32 19L-5 17-11 29-134 25-159-5-20-9-4 4Z"/>
     <path fill="#de8f43" d="M34-3Q42 2 34 10L-6 8-16 19-137 15-159-5-24-16-5-3Z"/>
     <path d="M-154-4-24-13-7-2M-126 5-33 2" stroke="#ffd988" strokeWidth="3" fill="none"/>
    </g>
   </g>
   <Chips n={n} x={209} y={233}/>
   {travel===0&&n<4&&<Guide x={301} y={217} angle={180}/>}
  </g>:<g>
   {[72,272].map(x=><g key={x} transform={`translate(${x} 217)`}>
    <path d="M-27 79-6 0H19L38 79H19L7 38-8 79Z" fill="#793b23"/>
    <path d="M-25 79-7 3H4L-10 79ZM10 3 22 3 41 79 29 79Z" fill="#cb7837"/>
   </g>)}
   <path d="M39 192 306 192 292 211 44 211Z" fill="#d58039"/>
   <path d="M44 199H302L291 220H44Z" fill="#572e24"/>
   <g transform={`translate(${179+n*11} 208) rotate(-17)`}>
    {repeat(22,i=><path key={i} d={`M${i*4-44} ${-90-i*13%18}l-5 77 9 23 -4 ${61+i*7%22}`} fill="none" stroke={i%3?'#ffc861':'#fff2c0'} strokeWidth="3"/>)}
   </g>
   <path d="M36 211H294L304 220V244H36Z" fill="#833f25"/>
   <path d="M36 211H294V236H36Z" fill="#ca7333"/>
   <path d="M41 214H285M64 227 155 224 93 231M191 225Q220 231 249 225" stroke="#ffb965" fill="none" strokeWidth="2"/>
   <g transform={`translate(53 200) rotate(${-25+travel*25})`}>
    <g key={n} className={n?'fx-whack':''}>
     <path d="M-13 9V-17H231L242-9H309Q327 2 309 11H-11Z" fill="#783821"/>
     <path d="M-12 2V-24H228L242-14H311Q321-7 311 1H236L227 5Z" fill="#de8840"/>
     <path d="M-10-21H226L242-12H309M17-6Q90-16 163-9L93-6" fill="none" stroke="#ffc46f" strokeWidth="3"/>
     <path d="M228-22 239-13V1L228 6Z" fill="#874124"/>
    </g>
    <circle r="9" fill={ink}/><circle r="4" fill="#bba079"/>
   </g>
   <Chips n={n} x={185} y={204}/>
   {travel===0&&n<4&&<Guide x={333} y={168} angle={180}/>}
  </g>}
  {repeat(n*6,i=><path key={i} transform={`translate(${93+i*53%212} ${288+i*5%23}) rotate(${i*37})`} d="M0-6 4-5 2 9Z" fill={i%2?gold:'#c58036'}/>)}
 </g>;
}

export function Spindle({turns}:{turns:number}){
 return <>
  <path d="M71 314 84 78" stroke="#8f4926" strokeWidth="10"/>
  <path d="M73 314 86 78" stroke="#de9246" strokeWidth="4"/>
  {repeat(32,i=><path key={i} d={`M${48+i*2} ${213+(i*37)%57}Q${62+i*2} 177 ${47+i*2.5} 143T${84+(i*11)%25} ${66+i%7*4}`} stroke={i%2?'#ffe9b6':'#ebbb79'} fill="none" strokeWidth="5"/>)}
  <path d="M47 132Q85 146 124 133L122 153Q80 166 48 151Z" fill={red}/>
  <path d="M49 140Q82 157 123 143" stroke={cream} fill="none" strokeWidth="4" strokeDasharray="4 5"/>
  {repeat(8,i=><path key={i} d={`M${54+i*8} ${201+i*5}Q129 ${206+i*4} 216 162`} fill="none" stroke={i%2?'#e1ab64':cream} strokeWidth="2"/>)}
  <g transform="translate(247 197) rotate(21)">
   <path d="M-4-83 0-95 5-81 4 90 0 119-5 90Z" fill="#854425" stroke="#ffc364" strokeWidth="2"/>
   <ellipse cy="41" rx="51" ry="15" fill="#5b3022"/>
   <ellipse cy="34" rx="51" ry="16" fill="#e07b2a" stroke="#ffa94d" strokeWidth="3"/>
   <path d="M-44 35Q0 55 44 35" stroke={cream} strokeWidth="5" strokeDasharray="6 6" strokeDashoffset={turns*18} fill="none"/>
   <g className="fx-spindle-thread" style={{transform:`scaleX(${.3+Math.min(1,turns/6)})`}}>
    <path d="M0-60Q-54 39 0 38 54 37 0-60" fill="#e3ac68"/>
    {repeat(12,i=><path key={i} d={`M${-9-Math.sin(i*.22)*14} ${i*6-40}q16 8 ${18+Math.sin(i*.22)*28} -4`} stroke={i%2?cream:'#fcd791'} strokeWidth="4" fill="none"/>)}
   </g>
  </g>
  <path d="M215 163 275 120 258 151" stroke={cream} strokeWidth="3" fill="none"/>
  <g transform="translate(247 197)">
   <circle r="87" stroke="#fff2b0" strokeWidth="2" strokeDasharray="3 7" fill="none"/>
   <g className="fx-turn" style={{transform:`rotate(${turns*180}deg)`}}>
    <path d="M-86-13A87 87 0 0 1 77-41" fill="none" stroke={cream} strokeWidth="5" strokeLinecap="round"/>
    <path d="M83-25 60-40 85-53Z" fill={cream}/>
    <circle cx="87" r="14" fill={red} stroke={cream} strokeWidth="4"/>
   </g>
  </g>
 </>;
}



// The open barn looks back onto the same mill.
export const Barn=memo(function Barn(){
 const id=useId();
 return <>
  <defs>
   <linearGradient id={id} x2=".2" y2="1"><stop stopColor="#0d3439"/><stop offset="1" stopColor="#276365"/></linearGradient>
   <linearGradient id={id+'w'} x2=".2" y2="1"><stop stopColor="#7bc7b5"/><stop offset="1" stopColor="#ffe196"/></linearGradient>
  </defs>
  <rect width="400" height="320" fill={`url(#${id})`}/>
  {repeat(12,i=><g key={i} transform={`translate(${i*35} 0)`}>
   <path d="M0 0V242" stroke="#092e32" strokeWidth="3" opacity=".8"/>
   <path d={`M3 0V217M15 ${i*13}q-18 25 0 64t0 42M27 ${i*17}q-11 60 0 101`} fill="none" stroke="#478178" opacity=".36"/>
  </g>)}
  <path d="M0 246 400 231V320H0Z" fill="#163d40"/>
  <path d="M0 265 400 248M0 293 400 275M0 320 400 304" stroke="#102e30" strokeWidth="3"/>
  <path d="M0 244 400 230M0 267 400 250M0 295 400 277" stroke="#37716a" strokeWidth="2"/>
  <path d="M0 0H400V16L0 33ZM0 197 164 0H191L0 235Z" fill="#4d3426"/>
  <path d="M0 28 400 12M0 222 185 0" stroke="#a66336" strokeWidth="5"/>
  <g transform="translate(48 25) scale(.8)">
   <path d="M-8-7H178V137H-8Z" fill="#7e4327" stroke="#bc7942" strokeWidth="4"/>
   <path d="M0 0H170V126H0Z" fill={`url(#${id}w)`}/>
   <circle cx="127" cy="40" r="28" fill="#fffbc6"/>
   <path d="M0 87Q42 55 95 92L170 65V125H0Z" fill="#54977a"/>
   <path d="M0 99Q83 104 170 83V126H0Z" fill="#f3b740"/>
   <g transform="translate(-20 -14) scale(1.12)"><Mill/></g>
   <path d="M0 0V127H170V0ZM4 6H166V122H4Z" fillRule="evenodd" fill="#5c3628"/>
   <path d="M0 122H170M2 3H167" stroke="#ffc275" strokeWidth="3"/>
   <path d="M-19 129H194V140H-19Z" fill="#cb7e42"/>
   <path d="M-19 129H194" stroke="#ffc479" strokeWidth="4"/>
  </g>
  <path d="M52 29 179 28 392 296 289 320 49 121Z" fill="#fff9bd" opacity=".1"/>
  <path d="M55 30 80 28 300 290 280 293Z" fill="#fff9bd" opacity=".12"/>
  {repeat(32,i=><circle key={i} cx={110+i*71%190} cy={38+i*47%171} r={i%3*.55+.6} fill="#ffdb8d" opacity=".54"/>)}
  <g transform="translate(355 19)">
   <path d="M-2-2Q-22 8-7 21" stroke="#fff1ba" fill="none" strokeWidth="3"/>
   {repeat(14,i=><path key={i} d={`M-8 12Q${-17-i*2.7} 60 ${-21-i*1.6} ${115+i*23%29}`} fill="none" stroke={i%3?'#c98642':'#efb462'} strokeWidth="3"/>)}
   <path d="M-38 62-14 68M-39 67-15 73" fill="none" stroke={red} strokeWidth="4"/>
  </g>
  {repeat(8,i=><g key={i} transform={`translate(${234+i*12} 12) rotate(${i%2*13-6})`}>
   <path d={`M0 0v${i*13%43+12}`} stroke="#b48b49" strokeWidth="1.5"/>
   <path transform={`translate(0 ${i*13%43+12})`} d="M0-2Q-12 11 2 25 8 20 5 1Z" fill={i%2?'#e2582c':'#ac3f23'}/>
  </g>)}
 </>;
});
