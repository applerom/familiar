export const sites={
 house:[-7,6],chapel:[-3.85,1.05],mill:[-8.65,-2.62],bog:[-5.3,-7.2],kiln:[.4,-7.55],
 ferry:[3.35,1.1],fair:[9,1.65],hall:[.15,7.15],wood:[-.15,3.8],raft:[4.4,-3.85]
} as const;
export type Site=keyof typeof sites;
export const names=Object.keys(sites) as Site[];
export const roads:[Site,Site][]=[['house','chapel'],['chapel','mill'],['chapel','ferry'],['chapel','hall'],
 ['hall','ferry'],['ferry','fair'],['mill','bog'],['bog','kiln'],['kiln','raft'],['house','wood'],['wood','raft']];
export type Run={day:number;at:Site;left:number;limit:number;bread:number;coin:number;seen:Site[];jobs:Site[];
 beads:boolean;shoe:boolean;paid:boolean;boat:boolean;secret:boolean;trail:boolean;scares:number;ending:''|'sea'|'home';hard:boolean};
export function dawn(hard=false):Run{
 return {day:0,at:'house',limit:4,left:4,bread:hard?1:2,coin:1,seen:['house'],jobs:[],
  beads:false,shoe:false,paid:false,boat:false,secret:false,trail:false,scares:0,ending:'',hard};
}
export function delay(s:Run){return s.day===3&&!s.ending}
export function status(s:Run){
 if(s.ending&&s.at==='house')return 'won';
 if(delay(s)&&(!s.secret||s.limit-s.left>=2)||s.day===3&&!s.left)return 'lost';
 return '';
}
export function sleep(s:Run):Run{
 const home=s.at==='house',food=home||s.bread>0;
 const limit=Math.max(1,(s.ending==='sea'?2:s.shoe?5:4)-(food?0:2));
 return {...s,day:s.day+1,limit,left:limit,bread:home?2:Math.max(0,s.bread-1),
  ending:s.day===2&&s.at==='ferry'&&s.secret&&!s.ending?'home':s.ending};
}
export const fare=(s:Run,to:Site)=>!s.paid&&s.at==='ferry'&&to==='fair'?1:0;
export function visible(s:Run,id:Site){return id!=='wood'&&id!=='raft'||s.secret}
export function linked(s:Run,a:Site,b:Site){
 if(!visible(s,b))return false;
 if(s.boat&&s.ending==='sea'&&a==='raft'&&b==='house')return true;
 if(a==='raft'&&b==='wood'&&!s.trail)return false;
 return roads.some(([i,j])=>i===a&&j===b||j===a&&i===b);
}
export function route(s:Run,to:Site){
 const queue:Site[][]=[[s.at]],visited=new Set<Site>([s.at]);
 for(const path of queue){
  const a=path[path.length-1];if(a===to)return path;
  for(const b of names)if(!visited.has(b)&&linked(s,a,b)){visited.add(b);queue.push([...path,b])}
 }
 return [];
}
export function arrive(s:Run,at:Site):Run{
 const cost=fare(s,at);
 const boat=s.boat||at==='house'&&s.beads;
 return {...s,at,boat,secret:s.secret||boat||at==='kiln'&&s.seen.includes('fair'),
  coin:s.coin-cost,paid:s.paid||!!cost,left:s.left-1,bread:at==='house'?2:s.bread,
  ending:delay(s)&&at==='ferry'&&s.limit-s.left<2?'home':s.ending,
  seen:s.seen.includes(at)?s.seen:[...s.seen,at]};
}
export type Act='work'|'loaf'|'buy'|'shoe'|'sea'|'home'|'trail';
export function actions(s:Run):Act[]{
 const a:Act[]=[];
 if(['fair','mill','kiln'].includes(s.at)&&!s.jobs.includes(s.at))a.push('work');
 if(s.bread<2&&['fair','mill','kiln'].includes(s.at))a.push('loaf');
 if(s.at==='mill'&&!s.beads)a.push('buy');
 if(s.at==='hall'&&!s.shoe&&s.ending!=='sea')a.push('shoe');
 if(s.at==='raft'&&!s.ending&&s.day<3)a.push('sea','home');
 if(s.at==='wood'&&!s.trail)a.push('trail');
 return a;
}
export function enabled(s:Run,a:Act){
 return a==='work'?s.left>0:a==='loaf'?s.coin>0:a==='buy'?s.coin>=4:a==='shoe'?s.coin>=2:
  a==='trail'?s.scares===0||s.left>0:true;
}
export function act(s:Run,a:Act):Run{
 switch(a){
  case 'work':return {...s,left:s.left-1,jobs:[...s.jobs,s.at],coin:s.coin+2};
  case 'loaf':return {...s,bread:s.bread+1,coin:s.coin-1};
  case 'buy':return {...s,coin:s.coin-4,beads:true};
  case 'shoe':return {...s,coin:s.coin-2,shoe:true};
  case 'sea':return {...s,ending:'sea',left:Math.min(2,s.left)};
  case 'home':return {...s,ending:'home'};
  case 'trail':return {...s,trail:true};
 }
}
export const grove={player:22,wolf:2};
export const tree=(i:number,hard:boolean)=>i===3||(hard&&(i===9||i===11||i===15));
export function stepWolf(board:typeof grove,d:number,hard:boolean){
 const shift=(i:number)=>i+d<0||i+d>=25||Math.abs(i%5-(i+d)%5)>1||tree(i+d,hard)?i:i+d;
 const player=shift(board.player);
 if(player===board.player)return board;
 const wolf=shift(board.wolf);
 return Math.abs(wolf%5-player%5)+Math.abs(Math.floor(wolf/5)-Math.floor(player/5))<=1?null:{player,wolf};
}
// Checkpoint recovery explores the same routes, prices and deadlines as play.
export function canFinish(start:Run){
 const visited=new Set<string>();
 function visit(s:Run):boolean{
  const result=status(s);if(result)return result==='won';
  const k=[s.at,s.day,s.left,s.limit,s.bread,s.coin,+s.paid,+s.beads,+s.boat,+s.shoe,+s.secret,+s.trail,
   s.ending,+s.seen.includes('fair'),[...s.jobs].sort().join('/')].join(',');
  if(visited.has(k))return false;
  visited.add(k);
  if(s.ending&&route(s,'house').length-1<=s.left)return true;
  const options=actions(s);
  if(options.some(a=>enabled(s,a)&&visit(act(s,a))))return true;
  if(options.includes('sea'))return false;
  if(s.left&&names.some(id=>linked(s,s.at,id)&&!(s.at==='wood'&&id==='raft'&&!s.trail)&&fare(s,id)<=s.coin&&visit(arrive(s,id))))return true;
  return s.day<3&&visit(sleep(s));
 }
 return visit(start);
}
