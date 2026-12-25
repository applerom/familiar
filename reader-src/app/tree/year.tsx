import {locales} from '../languages';
import {createContext,useContext,useLayoutEffect,useMemo,useRef,useState,type ReactNode} from 'react';
import {plural,type Language} from '../i18n';
import {isPerson,type Info,type Model} from './model';
import type {Layout} from './layout';
import './year.css';

const words:Record<Language,{year:string;period:string;from:string;to:string;all:string;short:string;prev:string;next:string;born:string;age:[string,string,string]}> = locales('year.words',{
  ru:{year:'Год',period:'Период',from:'Первый год',to:'Последний год',all:'Все годы',short:'Все',prev:'На год раньше',next:'На год позже',born:'Рождение',age:['год','года','лет']},
  pl:{year:'Rok',period:'Okres',from:'Pierwszy rok',to:'Ostatni rok',all:'Wszystkie lata',short:'Całość',prev:'Rok wcześniej',next:'Rok później',born:'Narodziny',age:['rok','lata','lat']},
  en:{year:'Year',period:'Period',from:'First year',to:'Last year',all:'All years',short:'All',prev:'Previous year',next:'Next year',born:'Birth',age:['year','years','years']},
  sv:{year:'År',period:'Period',from:'Första året',to:'Sista året',all:'Alla år',short:'Alla',prev:'Föregående år',next:'Nästa år',born:'Födelse',age:['år','år','år']},
});

// Only years the card itself can give us. Neither a layout guess nor a mention is a birthday.
export function lifetime(p:Info) {
  const birth = !p.birthUnclear && p.birthKind !== 'withheld' ? p.birth : undefined;
  const death = !p.deathUnclear && p.deathKind === 'source' ? p.death : undefined;
  const approx = p.approx || p.birthKind !== 'source';
  const open = !p.death && p.deathKind !== 'withheld';
  const until = death ?? (open && p.living ? new Date().getFullYear() : (open && p.marriedThrough) || birth);
  return {birth,death,approx,until};
}
type Life = ReturnType<typeof lifetime>;

// Age reached in this calendar year. Show the event itself at either end.
// An open life with no evidence of survival contributes only its birth.
export function yearLabel({birth,death,approx,until}:Life, year:number, lang:Language) {
  if (death === year) return '† ' + year;
  if (!birth || year < birth || !until || year > until) return '';
  const n = year - birth;
  if (!n) return approx ? '≈'+year : words[lang].born;
  return (approx ? '≈' : '') + n + ' ' + plural(n,words[lang].age,lang);
}

// The selected years include both endpoints. A lone death is a point, too.
export function overlaps({birth,death,until}:Life, year:number, from=year) {
  return (birth !== undefined && until !== undefined && birth <= year && until >= from)
    || (death !== undefined && death >= from && death <= year);
}

// React owns entry and exit. Native input updates just the ruler and drawing.
// Native change, a step, or a finished edit commits the choice to the caller.
type Paint = (year:number,from?:number)=>void;
type OnTime = (year?:number,from?:number)=>void;
class Clock {
  private listeners = new Set<Paint>();
  private savedYear:number;
  private savedFrom?:number;
  constructor(public year:number, public from?:number) {
    this.savedYear = year;
    this.savedFrom = from;
  }
  seek(year:number,from?:number) {
    if (year === this.year && from === this.from) return;
    this.year = year;
    this.from = from;
    for (const paint of this.listeners) paint(year,from);
  }
  commit(onTime?:OnTime) {
    if (this.year === this.savedYear && this.from === this.savedFrom) return;
    this.savedYear = this.year;
    this.savedFrom = this.from;
    onTime?.(this.year,this.from);
  }
  listen(paint:Paint) {
    this.listeners.add(paint);
    paint(this.year,this.from);
    return () => { this.listeners.delete(paint); };
  }
}
const Time = createContext<{clock:Clock|null;change:(clock:Clock|null)=>void;onTime?:OnTime}>({clock:null,change:()=>{}});
export function TreeTime({children,initialYear,initialFrom,onTime}:{
  children:ReactNode;initialYear?:number;initialFrom?:number;onTime?:OnTime
}) {
  const [clock,setClock] = useState<Clock|null>(()=>{
    const valid = (y?:number):y is number => y !== undefined && Number.isInteger(y) && y > 0 && y <= new Date().getFullYear();
    if (!valid(initialYear)) return null;
    return new Clock(initialYear,valid(initialFrom) && initialFrom <= initialYear ? initialFrom : undefined);
  });
  const change = (next:Clock|null)=>{
    setClock(next);
    onTime?.(next?.year,next?.from);
  };
  return <Time.Provider value={{clock,change,onTime}}>{children}</Time.Provider>;
}
export const useClock = () => useContext(Time).clock;

function scale(model:Model, ids:Set<string>, center:string) {
  const events = new Set<number>();
  const now = new Date().getFullYear();
  for (const id of ids) {
    const p = model.info[id];
    if (!isPerson(p)) continue;
    const {birth,death} = lifetime(p);
    if (birth && birth <= now) events.add(birth);
    if (death && death <= now) events.add(death);
  }
  const years = [...events].sort((a,b)=>a-b);
  // Start among the children of the selected household when possible.
  const children = model.children(center).filter(id=>ids.has(id)).map(id=>lifetime(model.info[id]));
  const child = children.find(c=>c.birth && c.until && c.until > c.birth);
  const own = lifetime(model.info[center]);
  const person = child ?? own;
  const start = person.birth && person.until
    ? Math.max(person.birth,Math.min(person.birth+7,person.until-(person.death ? 1 : 0)))
    : own.death ?? years.at(-1);
  return {years,now,start};
}

export function YearBar({model,ids,center,language}:{model:Model;ids:Set<string>;center:string;language:Language}) {
  const {clock,change} = useContext(Time);
  const {years,now,start} = useMemo(()=>scale(model,ids,center),[model,ids,center]);
  const label = words[language];
  const open = useRef<HTMLButtonElement>(null);
  const restore = useRef(false);
  // Keep the ruler fixed throughout a drag, even if a different branch opened it.
  const min = useMemo(()=>Math.min(years[0] ?? now,clock?.from ?? clock?.year ?? now),[clock,years,now]);
  useLayoutEffect(()=>{
    if (!clock && restore.current) {
      open.current?.focus({preventScroll:true});
      restore.current = false;
    }
  },[clock]);
  if (!clock) return start && min < now ? <button className="year-open" data-pan-ignore
    ref={open} onClick={()=>change(new Clock(Math.min(now,Math.max(min,start))))}>
    <svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true">
      <rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 2v6m10-6v6M3 11h18M7 15h4"/>
    </svg>{label.year}</button> : null;
  return <Ruler clock={clock} years={years} min={min} now={now} label={label}
    close={()=>{restore.current = true;change(null)}}/>;
}

function Ruler({clock,years,min:earliest,now,label,close}:{
  clock:Clock;years:number[];min:number;now:number;label:typeof words.ru;close:()=>void
}) {
  const {onTime} = useContext(Time);
  const [typedMin,setTypedMin] = useState(now);
  const min = Math.min(typedMin,earliest);
  const [period,setPeriod] = useState(clock.from !== undefined);
  const first = useRef<HTMLInputElement>(null), last = useRef<HTMLInputElement>(null);
  const left = useRef<HTMLInputElement>(null), right = useRef<HTMLInputElement>(null);
  const prev = useRef<HTMLButtonElement>(null), next = useRef<HTMLButtonElement>(null);
  const band = useRef<HTMLDivElement>(null);
  const update = (value:number,lower:boolean)=>{
    if (lower) clock.seek(clock.year,Math.min(clock.year,Math.max(min,value)));
    else clock.seek(Math.min(now,Math.max(clock.from ?? min,value)),clock.from);
  };
  useLayoutEffect(()=>{
    right.current!.focus({preventScroll:true});
    // A long name can make the folded card taller than the reserved strip.
    const tree = right.current!.closest<HTMLElement>('.tree-main');
    const card = tree?.parentElement?.querySelector<HTMLElement>('.panel-peek');
    if (!tree || !card) return;
    const observer = new ResizeObserver(([entry])=>{
      tree.style.setProperty('--year-card-height',entry.contentRect.height+'px');
    });
    observer.observe(card);
    return ()=>{observer.disconnect();tree.style.removeProperty('--year-card-height')};
  },[]);
  useLayoutEffect(()=>{
    const a = left.current, b = right.current!;
    let savedYear:number|undefined,savedFrom:number|undefined;
    const off = clock.listen((year,from)=>{
      if (year !== savedYear) {
        if (b.valueAsNumber !== year) b.valueAsNumber = year;
        last.current!.value = String(year);
        a?.setAttribute('aria-valuemax',String(year));
        savedYear = year;
      }
      if (a && from !== undefined) {
        if (from !== savedFrom) {
          if (a.valueAsNumber !== from) a.valueAsNumber = from;
          first.current!.value = String(from);
          b.setAttribute('aria-valuemin',String(from));
          savedFrom = from;
        }
        const start = (from-min)/(now-min||1), end = (year-min)/(now-min||1);
        band.current!.style.transform = `translateX(${start*100}%) scaleX(${end-start})`;
        // Split the hit area halfway between the two native thumbs. Even when
        // they meet, the left and right halves can be dragged apart.
        const mid = (start+end)/2;
        const split = `calc(${100*mid}% + ${11-22*mid}px)`;
        a.style.clipPath = `inset(0 calc(100% - ${split}) 0 0)`;
        b.style.clipPath = `inset(0 0 0 ${split})`;
      } else if (prev.current && next.current) {
        prev.current.disabled = year <= min;
        next.current.disabled = year >= now;
      }
    });
    const move = (e:Event)=>{
      const slider = e.target as HTMLInputElement;
      update(slider.valueAsNumber,slider === a);
      // A keyboard step cannot cross the other end.
      const actual = slider === a ? clock.from! : clock.year;
      if (slider.valueAsNumber !== actual) slider.valueAsNumber = actual;
    };
    const finish = ()=>clock.commit(onTime);
    for (const input of [a,b]) {
      input?.addEventListener('input',move);
      input?.addEventListener('change',finish);
    }
    return ()=>{
      off();
      for (const input of [a,b]) {
        input?.removeEventListener('input',move);
        input?.removeEventListener('change',finish);
      }
    };
  },[clock,min,now,period,onTime]);
  const step = (value:number,lower=false)=>{update(value,lower);clock.commit(onTime)};
  const field = (lower:boolean,name:string)=><input type="text" className="year-number" aria-label={name}
    inputMode="numeric" enterKeyHint="done" maxLength={4} ref={lower ? first : last}
    defaultValue={lower ? clock.from : clock.year} onFocus={e=>e.currentTarget.select()}
    onBlur={e=>{
      const input = e.currentTarget;
      const y = Number(input.value);
      if (/^[1-9]\d{3}$/.test(input.value) && y <= now) {
        // Typing can jump beyond either end of the current window. Bring
        // the other end along only when it would leave the dates reversed.
        if (y < min) setTypedMin(y);
        if (lower) clock.seek(Math.max(clock.year,y),y);
        else clock.seek(y,clock.from === undefined ? undefined : Math.min(clock.from,y));
        clock.commit(onTime);
      }
      input.value = String(lower ? clock.from : clock.year);
    }} onKeyDown={e=>{
      if (e.key === 'Enter') {e.preventDefault();e.currentTarget.blur();(lower ? left : right).current?.focus({preventScroll:true})}
      if (e.key === 'ArrowUp' || e.key === 'ArrowDown') {
        e.preventDefault();
        step((lower ? clock.from! : clock.year)+(e.key === 'ArrowUp' ? 1 : -1),lower);
        e.currentTarget.select();
      }
    }}/>;
  const toggle = ()=>{
    clock.seek(clock.year,period ? undefined : Math.max(min,clock.year-20));
    setPeriod(!period);
    clock.commit(onTime);
  };
  return <div className="year-bar" data-pan-ignore role="group" aria-label={period ? label.period : label.year}
    onKeyDown={e=>{e.stopPropagation();if(e.key==='Escape') close()}}>
    <div className="year-fields">
      {period ? <>{field(true,label.from)}<span aria-hidden="true">–</span>{field(false,label.to)}</> : <>
        <button ref={prev} aria-label={label.prev} title={label.prev} onClick={()=>step(clock.year-1)}>‹</button>
        {field(false,label.year)}
        <button ref={next} aria-label={label.next} title={label.next} onClick={()=>step(clock.year+1)}>›</button>
      </>}
    </div>
    <div className="year-scale">
      <svg viewBox={`0 0 ${now-min||1} 12`} preserveAspectRatio="none" aria-hidden="true">
        {years.map(y=><path key={y} d={`M${y-min} 0v12`} vectorEffect="non-scaling-stroke"/>)}
      </svg>
      <div className="year-track">{period && <div ref={band}/>}</div>
      {period && <input ref={left} type="range" min={min} max={now} aria-label={label.from} defaultValue={clock.from}/>}
      <input key={period?'to':'year'} ref={right} type="range" min={min} max={now}
        aria-label={period ? label.to : label.year} defaultValue={clock.year}/>
      <small aria-hidden="true"><span>{min}</span>{!period&&<span className="year-end">{label===words.ru?'Возраст к концу года':label===words.pl?'Wiek na koniec roku':label===words.sv?'Ålder vid årets slut':'Age at year end'}</span>}<span>{now}</span></small>
    </div>
    <button className="year-mode" onClick={toggle}>{period ? label.year : label.period}</button>
    <button className="year-exit" aria-label={label.all} title={label.all} onClick={close}>
      <span>{label.all} ×</span><span>{label.short}</span>
    </button>
  </div>;
}

// The layout, including the space for children, never changes as a year passes.
export function useTileYears(world:React.RefObject<HTMLDivElement|null>,model:Model,language:Language,covered:boolean,layout:Layout|null,zoom:number) {
  const {clock,onTime} = useContext(Time);
  const gaps = useRef<HTMLDivElement>(null);
  useLayoutEffect(()=>{
    if (!clock || covered || !world.current || !layout) return;
    const dates = new Map<number,string>();
    const now = new Date().getFullYear();
    const tiles = Array.from(world.current.querySelectorAll<HTMLButtonElement>('.tree-tile'),button=>{
      const person = model.info[button.dataset.person!];
      const tile = button.parentElement!;
      const name = (person.givenName || person.treeName).split(' ')[0];
      if (zoom < .8 && Number(tile.dataset.gen) <= 0) button.dataset.given = name;
      const life = lifetime(person);
      if (life.birth) dates.set(life.birth,name+' · '+(life.approx?'≈':'')+life.birth);
      if (life.death) dates.set(life.death,name+' · † '+life.death);
      const small = parseFloat(tile.style.width)*zoom < 62 || parseFloat(tile.style.height)*zoom < 30;
      if (small) tile.style.setProperty('--age-scale',String(1/zoom));
      return {tile,button,life,title:button.getAttribute('aria-label') || button.title,person,small,state:'',age:''};
    });
    const events = [...dates.keys()].filter(y=>y<=now).sort((a,b)=>a-b);
    const jumps = gaps.current!;
    const off = clock.listen((year,from)=>{
      let any = false;
      for (const item of tiles) {
        const {tile,button,life,person,title,small} = item;
        const label = from === undefined ? yearLabel(life,year,language) : '';
        const hit = from === undefined ? !!label : overlaps(life,year,from);
        if (hit) any = true;
        const state = from !== undefined ? hit ? 'here' : 'outside' : label ? life.death === year ? 'last' : 'here'
          : life.death && year > life.death ? 'past' : life.birth && year < life.birth ? 'future' : life.birth ? 'unknown' : 'undated';
        if (item.state !== state) tile.dataset.era = item.state = state;
        if (item.age !== label) {
          item.age = label;
          const target = small ? tile : button;
          if (label) target.dataset.age = label;
          else delete target.dataset.age;
          button.setAttribute('aria-label',label ? person.short+' · '+label : title);
        }
      }
      if (jumps.hidden !== any) jumps.hidden = any;
      if (!any) {
        const before = events.findLast(y=>y<(from ?? year)), after = events.find(y=>y>year);
        for (const [i,y] of [before,after].entries()) {
          const button = jumps.children[i] as HTMLButtonElement;
          button.hidden = !y;
          if (y && button.value !== String(y)) {
            button.value = String(y);
            button.firstChild!.nodeValue = i ? dates.get(y)+' →' : '← '+dates.get(y);
          }
        }
      }
    });
    return ()=>{
      off();
      for (const {tile,button,title} of tiles) {
        delete tile.dataset.era;
        delete tile.dataset.age;
        tile.style.removeProperty('--age-scale');
        delete button.dataset.age;
        delete button.dataset.given;
        button.setAttribute('aria-label',title);
      }
    };
  },[clock,covered,model,language,layout,zoom,world]);
  return clock && !covered && <div ref={gaps} className="year-jumps">
    {[0,1].map(i=><button key={i} onClick={e=>{
      const y = Number(e.currentTarget.value);
      if (clock.from === undefined) clock.seek(y);
      else clock.seek(Math.max(clock.year,y),Math.min(clock.from,y));
      clock.commit(onTime);
    }}>{' '}</button>)}
  </div>;
}
