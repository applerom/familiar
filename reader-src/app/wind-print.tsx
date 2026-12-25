import {memo} from 'react';

// A little cut-paper theatre. All the drawing stays in place while the camera,
// joints and loose objects move. No per-frame React tree or raster textures.
export const Horizon=memo(function Horizon({storm}:{storm:boolean}){
 return <>
  <defs>
   <linearGradient id="tide" x2="0" y2="1"><stop stopColor={storm?'#2d495e':'#559faa'}/><stop offset=".58" stopColor={storm?'#eda870':'#f9d199'}/><stop offset="1" stopColor="#f79666"/></linearGradient>
   <linearGradient id="wash" x2="0" y2="1"><stop stopColor="#498f95"/><stop offset="1" stopColor="#123d54"/></linearGradient>
   <linearGradient id="timber" x2="0" y2="1"><stop stopColor="#f5bd77"/><stop offset="1" stopColor="#a65235"/></linearGradient>
   <pattern id="foaming" width="216" height="48" patternUnits="userSpaceOnUse">
    <path d="M0 16h26l28-7-10 6 36 2 48-5-7 4 26 1 36-8-7 7h40v3H0Z" fill="#b5ded2" opacity=".8"/>
    <path d="M26 26h52m-9 5h38m48 9h43m-46-12h-23" stroke="#77aeb2" strokeWidth="2"/>
   </pattern>
   <g id="gull"><path d="M-19 2q8-11 19 0Q7-10 23-5 9-5 1 7L-1 6Q-10-4-19 2" fill="#fffae7"/></g>
  </defs>
  <path fill="url(#tide)" d="M0 0h520v221H0z"/>
  <circle cx="414" cy="111" r="52" fill="#ffdf92"/><circle cx="414" cy="111" r="43" fill="#fff2c4"/>
  <path d="M0 63h22q12-23 32-19 17-44 51-9 33-5 43 23l70 6-84 6H0ZM265 120l75-8q14-13 31-4 19-16 46 3l90 5-174 8ZM128 150l40-4q22-23 40-6l82 7-43 4Z" fill="#fff0d3" opacity=".66"/>
  <path d="M0 193h520v108H0z" fill="url(#wash)"/>
  <path d="m368 193 92 1-27 4 32 2-87 5 17 2-40 8 100-4-9 5-62 6h30l-26 8 48-4-23 9h-29l12-5-42-8 9-6h-24l39-13-24-1 33-5Z" fill="#ffdc99" opacity=".84"/>
  <path id="foam" d="M-216 196h950v100h-950Z" fill="url(#foaming)"/>
  <g id="flock"><use href="#gull" x="257" y="52"/><use href="#gull" x="299" y="81"/><use href="#gull" x="233" y="91"/></g>
 </>;
});

export const Deck=memo(function Deck({end}:{end:number}){
 return <>
  <defs>
   <pattern id="sea-rail" width="85" height="84" patternUnits="userSpaceOnUse">
    <path stroke="#fff1cd" strokeWidth="3" d="M4 0v84M0 15h85M0 32h85M0 49h85"/>
    <path stroke="#174254" strokeWidth="2" d="M7 0v84M0 17h85M0 34h85M0 51h85"/>
   </pattern>
   <pattern id="planks" width="152" height="24" patternUnits="userSpaceOnUse">
    <path stroke="#81492c" d="M0 1h152M0 13h152M26 1v12m88 0v12"/>
    <path stroke="#ffdaa3" d="M0 2h152M0 14h152"/><path stroke="#8c4f39" strokeDasharray="2 4" strokeWidth="2" d="M22 7h10m77 12h10"/>
   </pattern>
   <g id="lifebuoy">
    <circle r="28" fill="none" stroke="#745130" strokeWidth="2"/><circle r="22" fill="none" stroke="#fff4d7" strokeWidth="12"/>
    <circle r="22" fill="none" stroke="#c94328" strokeWidth="12" strokeDasharray="18 16.56"/>
    <path d="M-29 0h11m36 0h11M0 18v11M0-29v11" stroke="#936141" strokeWidth="3"/>
   </g>
   <g id="vent">
    <path d="M-14 0v-92q0-34 34-34v41Q11-85 11-71V0" fill="#e1c49b" stroke="#6b4a36" strokeWidth="2"/>
    <path d="M-7-6v-87q0-19 16-23" stroke="#fff0c8" strokeWidth="7" fill="none"/>
    <ellipse cx="22" cy="-106" rx="14" ry="25" fill="#792d27" stroke="#c04b2b" strokeWidth="6"/>
    <path fill="#294454" d="M-19-20h35V0h-35Z"/>
   </g>
   <g id="mast">
    <path d="M-193 279 1 0l178 279M-133 277 2 81l120 195" stroke="#32424a" strokeWidth="2" fill="none"/>
    <path fill="#a2623d" d="M-10 280-4 0H6l6 280Z"/><path stroke="#f8c47e" strokeWidth="4" d="M-2 0v280"/>
    <path d="M-49 61h103M-12 75h25M-12 220h25" stroke="#223b42" strokeWidth="7"/>
    <path d="M6 22q20-12 45 0t52-1L70 39l26 14q-21 7-42-4T6 51Z" fill="#ce472b"/>
   </g>
  </defs>
  <path d={'M0 222h'+end+'v63H0Z'} fill="url(#sea-rail)"/>
  <path d={'M0 222h'+end} stroke="#713e2e" strokeWidth="6"/>
  <path d={'M0 219h'+end} stroke="#ffd99d" strokeWidth="2"/>
  {[202,824,1438,1841].map(x=><use key={x} href="#lifebuoy" x={x} y="242"/>)}
  <use href="#mast" x="459"/><use href="#mast" x="1555"/>
  <use href="#vent" x="38" y="282"/><use href="#vent" x="730" y="282"/><use href="#vent" x="1693" y="282"/>
  <g transform="translate(960 0)">
   <path d="M48 143V0h80v146Z" fill="#c76636"/><path d="M48 51V0h80v51Z" fill="#1e3741"/><path d="M63 0v132" stroke="#ffe0a2" strokeOpacity=".4" strokeWidth="15"/>
   <path d="M8 121h225v170H8Z" fill="#fbdb9e"/><path d="M8 206h225v80H8Z" fill="#347275"/><path d="M0 113h241v14H0Z" fill="#9b4a33"/>
   {[42,104,166].map(n=><g key={n}><circle cx={n} cy="161" r="22" fill="#193948" stroke="#ad7448" strokeWidth="5"/><path d={'M'+(n-15)+' 161q4-16 18-14'} stroke="#addcd4" fill="none" strokeWidth="4"/></g>)}
   <use href="#lifebuoy" x="163" y="214"/>
  </g>
  <path d={'M0 282h'+end+'v70H0Z'} fill="url(#timber)"/><path d={'M0 282h'+end+'v70H0Z'} fill="url(#planks)"/>
  <path stroke="#502f26" strokeWidth="4" d={'M0 282h'+end}/>
  <path d={'M0 327h'+end+'v24H0Z'} fill="#193744"/><path stroke="#f7cf92" strokeDasharray="3 14" strokeWidth="3" d={'M0 338h'+end}/>
 </>;
});

export function Trunk({x,y,w,h}:{x:number;y:number;w:number;h:number}){
 return <g transform={'translate('+x+' '+y+')'}>
  <rect x="-1" y="0" width={w+2} height={h} rx="6" fill={x%3?'#9a4b30':'#386563'} stroke="#402e29" strokeWidth="2.5"/>
  <path stroke="#54372c" strokeWidth="4" d={'M0 12h'+w}/>
  {[12,w-15].map(n=><g key={n}><rect x={n} y="0" width="6" height={h} fill="#673628"/><rect x={n-1} y="9" width="8" height="10" rx="1" fill="#ffd585"/></g>)}
  <path stroke="#f4b474" strokeWidth="3" d={'M3 2h'+(w-6)}/><path d={'M'+(w/2-9)+' 17v-6h18v6'} stroke="#412d29" strokeWidth="4" fill="none"/>
  <path fill="#e4bd80" d={'M'+(w/2-6)+' 22l13-3 2 8-13 3Z'}/>
 </g>;
}
export function Note(){
 return <g>
  <circle r="25" fill="#fff7bf" opacity=".38"/><path d="M-27 0h-17m32-16-16-10m23 46-9 10" stroke="#fffbcf" strokeWidth="3" strokeLinecap="round"/>
  <rect x="-21" y="-13" width="42" height="26" rx="3" fill="#ffe991" stroke="#fffbe0" strokeWidth="3"/>
  <rect x="-19" y="-11" width="38" height="22" rx="2" fill="#4a8f69" stroke="#143f39" strokeWidth="2"/>
  <circle r="10" fill="#ffeba8"/><text x="0" y="6" textAnchor="middle" fontSize="18" fontFamily="Georgia" fontWeight="bold" fill="#1b4540">5</text>
 </g>;
}
export function Traveller({role,coat}:{role:number;coat?:string}){
 const colour=coat||(role?'#226376':'#be482a'),shade=role?'#183d4b':'#813325';
 return <g stroke="#29232a" strokeLinejoin="round" strokeWidth="1.5">
  <g id={coat?undefined:"far-arm"}><path d="M0-48 18-35 22-24" stroke={shade} strokeWidth="10" fill="none"/><circle cx="22" cy="-23" r="5" fill="#f3b77f"/></g>
  {[0,1].map(i=><g id={coat?undefined:'boot'+i} key={i}>
    <path d="M-7-29 6-30 4-6-4-5Z" fill={i?'#293b4a':'#1a2636'}/>
    <path d="M-5-9 4-9 6-5q10 0 9 5H-5Z" fill="#402a27"/>
  </g>)}
  <path fill={colour} d="M-12-47Q-8-55 4-55L13-48 16-25-15-23Z"/>
  <path d="M4-51 8-26m-21-5 12-1" fill="none"/><path d="M7-41v2m1 4v2" stroke="#ffeeae" strokeWidth="3"/>
  <path d="M-8-53q-22 4-37-4l6 7-6 2q21 6 40 1" fill="#f3ae36"/>
  <path d="M-9-67Q-7-78 11-72L13-63l4 4-4 2Q14-45-4-51L-10-59Z" fill="#f7bc84"/>
  <path d="M-11-55q-10-18 7-20l15 4-1 5-10 1-4 10Z" fill="#422e27"/>
  <path d="M-15-66q-2-15 18-13 9 1 13 9l-6 1-23 5Z" fill={shade}/>
  <path d="m-11-66 26-5 6 3-27 4Z" fill="#283641"/><circle cx="9" cy="-62" r="1.6" fill="#24222a" stroke="none"/>
  <path d="m8-54 4-1" fill="none"/><path d="M-10-54 7-50l-2 6-17-5Z" fill="#ffc553"/>
  <g id={coat?undefined:"near-arm"}><path d="M-5-45-14-35-8-23" stroke={shade} strokeWidth="11" fill="none"/><circle cx="-7" cy="-22" r="5" fill="#fac78e"/></g>
 </g>;
}
