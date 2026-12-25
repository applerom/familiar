import {locales} from '../languages';
import {useMemo} from 'react';
import {isPerson,type Model} from './model';
import {treeSpouse} from './layout';
import type {Language} from '../i18n';
import './thread.css';

type Hop = {id:string; kind:'down'|'up'|'mate'|'side'};

// The guest's own ancestor anchors kinship. Each clan head anchors navigation.
// Grow the paths together, through unnamed relatives too. A marriage between
// clans must not pull either spouse towards the other spouse's nearer head.
function directions(model:Model, roots:string[], mode:'tree'|'personal'|'clan'='tree') {
  const next = new Map<string, Hop>();
  const seen = new Map(roots.map(id=>[id,id])), queue = [...roots];
  for (const at of queue) {
    const reach = (other:string, kind:Hop['kind']) => {
      if (seen.has(other) || !model.info[other] || model.info[other].placeholder || !model.inTree.has(other)) return;
      const root=seen.get(at)!;
      const lines=mode==='clan' && model.clans?.[other];
      if(lines && lines.length && !lines.includes(root))return;
      seen.set(other,root); next.set(other, {id:at, kind}); queue.push(other);
    };
    model.parents(at).slots.forEach(slot => slot && reach(slot.id, 'down'));
    model.children(at).forEach(child => reach(child, 'up'));
    model.spouses(at).forEach(mate => reach(mate, 'mate'));
    if (mode!=='tree') {
      model.descendantsBelow(at).forEach(child => reach(child.id,'up'));
      model.parents(at).extra.forEach(slot => reach(slot.id,'down'));
      // When the parents are known, follow their drawn branches between siblings.
      for (const other of model.siblings(at)) {
        if (!seen.has(other) && !model.parents(other).slots.some(p=>p && model.parents(at).slots.some(q=>q?.id===p.id)))
          reach(other,'side');
      }
    }
  }
  return next;
}

export function treeDirections(model:Model) {
  return model.clans ? directions(model,model.clanLines.map(l=>l.id),'clan') : directions(model,model.homes);
}

export function clanSteps(model:Model, homeward:Map<string,Hop>, id:string, spouse?:string) {
  const mate=treeSpouse(model,id,spouse);
  // A spouse already beside the centre costs no extra turn.
  const first=homeward.get(id);
  const at=first?.kind==='mate' && first.id===mate ? first.id : id;
  let up=homeward.get(at);
  while(up && model.info[up.id].knot)up=homeward.get(up.id);
  const roots=model.clanLines, i=roots.findIndex(l=>l.id===at);
  const across=i>=0 && roots.length>1 ? roots[(i+1)%roots.length] : undefined;
  const children=model.children(id).filter(child=>isPerson(model.info[child]) && child!==up?.id);
  return {up,across,children};
}

type View = {id:string; spouse?:string; want:number|null};
export type ClanTurn = {from:View; out:boolean; crossed:boolean};

// One inverse turn restores the exact couple and row count, including a
// crossing between peers. Continuing out at the last head must not loop.
export function clanTurn(clan:ReturnType<typeof clanSteps>, from:View, trail:ClanTurn[],
                         range:{max:number;turns:number[]}, level:number, out:boolean, hit?:string) {
  const last=trail.at(-1);
  if(last && last.out!==out)return {to:last.from,trail:trail.slice(0,-1)};
  const visit=(to:View,crossed=false)=>({to,trail:[...trail,{from,out,crossed}]});
  if(out){
    if(level<range.max)return visit({...from,want:range.turns.find(n=>n>level)??range.max});
    if(clan.up){
      const {id,kind}=clan.up;
      return visit({id,want:Math.max(1,level+(kind==='up'?-1:kind==='down'?1:0))});
    }
    if(clan.across && !last?.crossed)return visit({id:clan.across.id,want:null},true);
  }else{
    if(hit && clan.children.includes(hit))return visit({id:hit,want:null});
    if(level>1)return visit({...from,want:range.turns.findLast(n=>n<level)??1});
    if(clan.children.length)return visit({id:clan.children[0],want:null});
  }
}

export function useThread(model:Model, center:string, me?:string) {
  const homeward = useMemo(() => treeDirections(model), [model]);
  const personal = me && model.familyPeople.has(me) ? me : '';
  const fallback = !model.clans && !personal && !homeward.has(center) && !model.homes.includes(center);
  const steps = useMemo(() => personal || fallback ?
    directions(model,personal ? [personal] : model.homes,'personal') : homeward, [model,homeward,personal,fallback]);
  const thread = useMemo(() => {
    const order = new Map<string, number>();
    const walk:Hop[] = [];
    for (let hop = steps.get(center); hop; hop = steps.get(hop.id)) {
      if (!order.size) order.set(center,0);
      order.set(hop.id,order.size);
      if (isPerson(model.info[hop.id])) walk.push(hop);
    }
    return {walk,order};
  }, [steps,center,model]);
  return {homeward,thread};
}

export type Thread = ReturnType<typeof useThread>['thread'];

// With a shared stem, only the child and one of its parents can light it.
// The two parents are also in ids, but the path between them belongs to their ring.
export function threadStep(order:Map<string,number>, [first,...others]:string[]) {
  const a = order.get(first);
  if (a === undefined) return;
  for (const other of others) {
    const b = order.get(other);
    if (b !== undefined && Math.abs(a-b) === 1) return Math.min(a,b);
  }
}

const words = locales('thread.words',{
  ru:['Путь ко мне','К началу дерева','Дальше','Закрыть путь','Отдельная ветвь','К дереву'],
  en:['Path to me','Path home','Next','Close path','Separate branch','Home tree'],
  pl:['Droga do mnie','Do początku drzewa','Dalej','Zamknij drogę','Osobna gałąź','Do drzewa'],
  sv:['Vägen till mig','Till trädets början','Nästa','Stäng vägen','Egen gren','Till trädet']
});

export function ThreadBar({thread,model,me,language,active,toggle,go,branch}:{
  thread:Thread;model:Model;me?:string;language:Language;active:boolean;toggle:()=>void;go:(id:string)=>void;branch:boolean
}) {
  const [mine,home,next,close,separate,back]=words[language];
  if (branch) return <button className="thread-bar" onClick={()=>go(model.homes[0])}>← {back} · {separate}</button>;
  if (!thread.walk.length) return null;
  const name=(id:string)=>model.info[id].givenName||model.info[id].short;
  const first=thread.walk[0].id, last=thread.walk.at(-1)!.id;
  const title=last===me?mine:home;
  return <div className={'thread-bar'+(active?' lit':'')}>
    {active?<><button className="thread-next" onClick={()=>go(first)}>
      <span>{title} · {thread.walk.length}</span>
      <strong>{next} → {name(first)}</strong>
    </button><button aria-label={close} onClick={toggle}>×</button></>
    :<button className="thread-start" onClick={toggle}>
      <svg viewBox="0 0 24 24" width="21" height="21" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8">
        <circle cx="5" cy="5" r="3"/><path d="M8 5h8a3.5 3.5 0 0 1 0 7H8a3.5 3.5 0 0 0 0 7h8m-3-3 3 3-3 3"/>
      </svg>{title} · {thread.walk.length}
    </button>}
  </div>;
}
