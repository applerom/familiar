import {memo,useId} from 'react';

// A story shelf and an open game can show the same print at once.
export function Liner(){
 return <g>
  <path fill="#172f39" d="M4 36h17l3 2h117l3-3h26l-15 17H17Z"/>
  <path fill="#ac4930" d="M14 48h145l-4 5H18Z"/>
  <path fill="#fff1cd" d="M24 37v-5h11v-6h15v-4h52v5h31v5h10v5Z"/>
  <path stroke="#0f3942" strokeWidth="2" strokeDasharray="2 2" d="M29 34h109M38 29h90M47 25h54"/>
  <path stroke="#ffc878" strokeWidth="1.5" strokeDasharray="1 3" d="M21 42h136"/>
  {[55,81].map(x=><g key={x} transform={'translate('+x+' 0) skewX(9)'}><path fill="#d2873d" d="M0 9h12v14H0z"/><path fill="#203841" d="M0 7h12v5H0z"/></g>)}
  <path d="M30 33V2m110 32V7M8 36 30 5l110 8 27 23M30 7l19 20m91-17-20 19" fill="none" stroke="#284551" strokeWidth=".8"/>
  <path d="M30 2h13l-4 2 4 2H30Z" fill="#b24231"/>
 </g>;
}

export function Coat({colour='#ab4831'}:{colour?:string}){
 return <g stroke="#402e23" strokeWidth="1.1" strokeLinejoin="round">
  <path d="M22 8 6 16 0 52l10 3 8-24-6 44q20 6 43 0l-7-44 9 24 10-3-7-36-16-8Z" fill={colour}/>
  <path d="M22 8 33 31 44 8l-3-4H25Z" fill="#f3d09b"/>
  <path d="M23 6 16 15l8 3-4 4 14 12 13-12-5-4 9-3-8-9-10 21Z" fill="#f8e6bf"/>
  <path d="M33 31v46M17 52l12-3m11 0 11 3" fill="none"/>
  {[35,45,55,65].map(y=><circle key={y} cx="37" cy={y} r="1.8" fill="#ffcf77"/>)}
 </g>;
}

export const Vista=memo(function Vista({sea}:{sea:boolean}){
 const sky=useId(),dots=useId();
 return <svg className="voyage-print" preserveAspectRatio="xMidYMid slice" viewBox="0 0 400 170" aria-hidden="true">
  <defs>
   <linearGradient id={sky} x2="0" y2="1"><stop stopColor={sea?'#67a6ac':'#294960'}/><stop offset="1" stopColor={sea?'#ffcd90':'#eec78f'}/></linearGradient>
   <pattern id={dots} width="3" height="3" patternUnits="userSpaceOnUse"><circle cx=".8" cy=".8" r=".65" fill="#493b30" opacity=".21"/></pattern>
  </defs>
  <path fill={'url(#'+sky+')'} d="M0 0h400v170H0z"/>
  <circle cx={sea?75:197} cy="64" r={sea?36:20} fill="#ffebba"/>
  <path d="M0 113V72h16V53h11v19h5v-8h14v22h8V60h13v-8l6-14 6 14v8h2v16h19v10h13v-4h9v18h36v-9h19v10h38V84h22v-6h12v11h24V64h17v24h30V71h21V50h9v21h8V59h16V33h8v41h18v51H0Z" fill="#315965" opacity=".58"/>
  {sea?<><path fill="#f8e3bf" opacity=".85" d="M0 27h39q7-11 20-5 19-17 42 5h20l15 5H0ZM256 38h21q10-12 24-7 12-17 32-7 19-5 26 10h41v6H250Z"/>
    <path d="M198 60q34-30 70-12t132-1v22q-36 8-86-3t-116-1Z" fill="#395460" opacity=".6"/>
    <path d="M0 115h400v56H0Z" fill="#246171"/>
    <path d="M0 123h95m215-3h90m-160 11 94 1M9 150h113m16-13h164m4 10h92m-194 12h83" stroke="#83b5af" strokeWidth="3" strokeLinecap="round"/>
    <path d="m93 124 146 4 115-4-26 7 28 3-154 2 20-4H109Z" fill="#fff2d6"/>
    <g transform="translate(52 32) scale(1.75)"><Liner/></g>
    <path d="M153 24q6-3 11 2 3-6 10-5m6-11q4-1 8 2 3-4 9-4" stroke="#25434d" fill="none" strokeWidth="2"/>
   </>:<>
    {Array.from({length:43},(_,i)=><circle key={i} cx={(i*137)%400} cy={i*i*31%117} r={i%3*.55+1} fill="#fff8dc"/>)}
    <path d="M0 0h109v115h-8V0m205 0v115h-9V0M107 48h194" stroke="#3b3832" strokeWidth="7" fill="#724638"/>
    <path d="M0 117h400v53H0z" fill="#99633c"/><path d="M0 147h400M0 124h400" stroke="#d79e60" strokeWidth="2"/>
    <g transform="translate(52 15) scale(1.28)"><Coat/></g>
    <g transform="translate(144 51)" fill="#1c3439" stroke="#1c3439">
     <rect x="0" y="65" width="161" height="10" rx="4"/><circle cx="131" cy="27" r="25" strokeWidth="6" fill="none"/>
     <path d="M29 17h74q21 0 19 24v24H89q11-31-10-31H42v12H25V19Z"/>
     <path d="M32 46v17m-7 0h15m20-47v-9" strokeWidth="2"/><path d="M54 8h13v9H54Z" fill="#c05839"/>
     <path d="M33 25h65q15 0 12 29" fill="none" stroke="#d1a153" strokeWidth="2"/><circle cx="103" cy="54" r="3" fill="#e5b46d"/>
    </g>
    {[0,1,2].map(i=><g key={i} transform={'translate('+(313+22*i)+' '+(94-13*(i%2))+')'}><path d="M0 0h21v4h-3v26h3v4H0v-4h3V4H0Z" fill="#ddae6d"/><path d="M1 4h19v26H1Z" fill={['#be5438','#456a68','#ecc083'][i]}/></g>)}
    <path fill="#e8b666" d="m45 149 259-14 14 5-240 18Z"/><path d="m61 151 228-12" stroke="#5b452f" strokeWidth="4" strokeDasharray="1 6"/>
   </>}
  <rect width="400" height="170" fill={'url(#'+dots+')'}/>
 </svg>;
});

export function KiteSky(){
 const sun=useId();
 return <svg className="voyage-print" preserveAspectRatio="xMidYMid slice" viewBox="0 0 400 170" aria-hidden="true">
  <defs><linearGradient id={sun} x2="0" y2="1"><stop stopColor="#5caaaf"/><stop offset="1" stopColor="#fff0b0"/></linearGradient></defs>
  <rect width="400" height="170" fill={'url(#'+sun+')'}/>
  <circle cx="314" cy="68" r="44" fill="#ffebae"/>
  <path d="M0 56h18q3-14 18-11 13-27 41-4 19-4 24 10l42 6-84 3H0ZM198 91l31-5q23-19 42 1l60 5-80 4Z" fill="#ffefd3" opacity=".8"/>
  <path d="M0 107Q97 125 210 105T400 81v89H0" fill="#598473"/>
  <path d="M0 108q106-16 214 21t186-21v62H0" fill="#88a05e"/>
  {[0,1,2].map(n=><g key={n} transform={'translate('+(254+52*n)+' '+(90-9*(n%2))+')'}>
    <path d="M0 30 18 2l26 28v23H0Z" fill="#fff1bc"/>
    <path d="M-5 30 18 0h26l22 30H40L17 7 1 30Z" fill="#933e31"/>
    <path d="M40 30h25v23H40zM10 31h9v12h-9zM26 31h8v12h-8z" fill="#50392e"/>
  </g>)}
  <path d="M0 134Q109 92 190 135t210-6v41H0Z" fill="#d2a049"/>
  <path d="M0 154q105-31 209 1t191-7v22H0Z" fill="#eac46f"/>
  <g stroke="#225553" strokeWidth="1.5"><path d="M143 52Q121 108 224 151" fill="none"/>
   <path d="M132 9 93 47l56 46 27-66Z" fill="#ca482d"/><path d="M132 9 149 93 93 47l83-20Z" fill="#f3a347"/>
   <path d="M144 86Q101 68 90 91T23 101" fill="none" strokeWidth="2"/>
   {[0,1,2].map(n=><path key={n} d="M-6-6 8 6V-6L-6 6Z" fill="#d74825" transform={'translate('+(108-n*27)+' '+[79,100,107][n]+')'}/>)}
  </g>
  <path d="M-5 166q50-22 98 0m200-3q69-20 112-8" stroke="#f8d987" strokeWidth="3" fill="none"/>
 </svg>;
}

export default function Cover({kind}:{kind:string}){
 return kind==='flax'?<KiteSky/>:<Vista sea={kind==='crossing'}/>;
}
