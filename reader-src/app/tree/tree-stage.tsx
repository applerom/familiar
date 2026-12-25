'use client';
import {memo,useCallback,useEffect,useLayoutEffect,useMemo,useRef,useState,type CSSProperties,type ReactNode,type RefObject} from 'react';
import {STACK_STEP,WHOLE,fitView,layoutTree,levelRange,type Layout} from './layout';
import {useZoomPan} from './use-zoom-pan';
import {lifetime,overlaps,useClock,useTileYears,YearBar} from './year';
import {isPerson,lineTitle,lifeLabel,type Model,type Row} from './model';
import {growthWords} from './growth';
import {clanSteps,clanTurn,type ClanTurn,useThread,threadStep,ThreadBar} from './thread';
import {Face} from './portrait';
import {inLanguage} from '../reader-profile';
import {ClanSignButton,type ClanSign} from './clan-sign';

type TileActions = {
  open: (id: string, spouse?: string) => void;
  sign: (sign: ClanSign) => void;
};
const uncertain = (status: string) => status === 'hypothesis' || status === 'probable' || status === 'weak';
// One of the possible branches (the leading origin below 0.3): fainter than a probable line.
const weak = (status: string) => status === 'weak' ? ' weak' : '';
// What a compact tile can carry at its size on the screen: the whole name with the years,
// the given name with a year, an initial, or nothing but its colour.
const SHORT = 40, INITIAL = 13;
// A face rides on a near tile only when the tile is a card a finger can see it on.
const FACE_FROM = 84;
/**
 * Given names for the small tiles of a crowded row, where they fit: shorter names claim their room first, a tile
 * that keeps its initial takes only its own width, and a name never runs into its neighbour or past the picture.
 */
function smallNames(layout: Layout, model: Model, zoom: number) {
  const small = (t: Layout['tiles'][number]) => !t.gap && !model.info[t.id]?.knot && !model.info[t.id]?.hidden && t.compact && t.scale * zoom < WHOLE && t.w * zoom < SHORT;
  const given = (id: string) => (model.info[id]?.givenName || model.info[id]?.treeName || '').split(' ')[0];
  const rows = new Map<number, Layout['tiles']>();
  for (const tile of layout.tiles) if (!tile.gap) {
    const row = rows.get(tile.y);
    if (row) row.push(tile); else rows.set(tile.y,[tile]);
  }
  const position = new Map<string,number>();
  for (const row of rows.values()) row.sort((a,b)=>a.x-b.x).forEach((t,i)=>position.set(t.id,i));
  const half = new Map(layout.tiles.map(t => [t.id, t.w / 2]));
  const names = new Map<string, {name: string; font: number; w: number}>();
  const order = layout.tiles.filter(t => small(t) && given(t.id)).sort((a, b) => given(a.id).length - given(b.id).length);
  for (const tile of order) {
    const row = rows.get(tile.y)!, i = position.get(tile.id)!;
    const mid = (t: Layout['tiles'][number]) => t.x + t.w / 2, cx = mid(tile), gap = 4 / zoom;
    const left = i ? cx - mid(row[i - 1]) - half.get(row[i - 1].id)! - gap : cx;
    const right = i < row.length - 1 ? mid(row[i + 1]) - half.get(row[i + 1].id)! - cx - gap : layout.width - cx;
    const room = 2 * Math.min(left, right, 90);
    const person = model.info[tile.id], year = !person.birth && !person.death && person.referenceYear;
    const short = given(tile.id), dated = `${short} · ${year}`;
    const name = year && room >= 10 + dated.length * .64 * 8.5 / zoom ? dated : short;
    const font = Math.min(tile.w * .46, 12 / zoom, (room - 10) / (name.length * .64));
    if (font * zoom < 8.5) continue;
    const w = Math.max(tile.w, Math.ceil(name.length * font * .64 + 10));
    half.set(tile.id, w / 2);
    names.set(tile.id, {name, font, w});
  }
  return names;
}

const TreeTiles = memo(function TreeTiles({layout,model,center,labels,actions,zoom,drawn,signs,route}: {
  route?: Map<string,number>;
  layout: Layout; model: Model; center: string; labels: Row;
  actions: RefObject<TileActions>; zoom: number; drawn: string;
  signs: Map<string, ClanSign>;
}) {
  const lang = labels.languageCode;
  const words = growthWords[lang] || growthWords.en;
  // A pointer passing over a row changes only the paths it enters and leaves.
  // Build the index on first hover. Touch-only readers never pay for it.
  const links = useRef<SVGSVGElement>(null);
  const hover = useRef<{paths:Map<string,SVGPathElement[]>;hot:SVGPathElement[]}|undefined>(undefined);
  useLayoutEffect(()=>()=>{for(const node of hover.current?.hot||[])node.classList.remove('on');hover.current=undefined},[layout,center,drawn,route]);
  function light(id:string) {
    if (!hover.current) {
      if (!id || !links.current) return;
      const paths = new Map<string,SVGPathElement[]>();
      const nodes = links.current.querySelectorAll<SVGPathElement>('path.lk');
      layout.links.forEach((link,i)=>{
        if (link.ids.includes(center)) return;
        for (const pid of link.ids) {
          const entries=paths.get(pid);
          if (entries) entries.push(nodes[i]); else paths.set(pid,[nodes[i]]);
        }
      });
      hover.current={paths,hot:[]};
    }
    const h=hover.current;
    for(const node of h.hot)node.classList.remove('on');
    h.hot=h.paths.get(id)||[];
    for(const node of h.hot)node.classList.add('on');
  }
  const named = useMemo(() => smallNames(layout, model, zoom), [layout, model, zoom]);
  return <>
    <svg ref={links} key={drawn} className="tree-links" width={layout.width} height={layout.height} aria-hidden="true">
      <g transform={`translate(${layout.linkOffset} 0)`}>{layout.links.map(link => {
        const path = <path key={link.key} d={link.d}
          className={`lk ${link.kind} g${Math.min(link.gen, 4)}${uncertain(link.status) ? ' hyp' : ''}${weak(link.status)}${route && threadStep(route,link.ids)!==undefined?' lit':''}${link.ids.includes(center) ? ' on' : ''}`}
          style={link.color ? {stroke: `color-mix(in srgb, ${link.color} 58%, var(--tree-paper))`} : undefined}/>;
        return link.bridge ? <g key={link.key}>
          <path d={link.d} fill="none" stroke="var(--tree-paper)" strokeWidth={link.gen < 3 ? 7 : 4.5}
            pathLength={100} strokeDasharray="0 12 76 12"/>
          {path}
        </g> : path;
      })}</g>
    </svg>
    {layout.horizon && <div className={`history-fog${layout.cut ? ' cut' : ''}`} aria-hidden="true"/>}
    {layout.tiles.map(tile => {
      const {id, gen, stackLayers} = tile;
      const distant = tile.compact;
      const whole = !distant || tile.scale * zoom >= WHOLE;
      // A small tile carries the given name when its row leaves room for it, widening around its own centre;
      // only where even that does not fit does it fall back to an initial.
      const label = named.get(id);
      const mini = !whole && tile.w * zoom < SHORT && !label;
      const w = label ? label.w : tile.w;
      const style = {
        transform: `translate(${tile.x - (w - tile.w) / 2}px,${tile.y}px)`, width: w, height: tile.h, '--b': tile.color, '--s': tile.scale,
        '--c': Math.min(1.05, Math.max(.62, tile.w / 66)), '--w': tile.w, '--depth-opacity': tile.fade,
        ...(label ? {'--name-font': `${label.font}px`} : {}),
      } as CSSProperties;
      // A generation nobody has found yet: haze with the dotted line running through it, no card and no words.
      // When the tree holds someone of a fitting age for that generation, the haze carries the name, quietly.
      // The generation right below a possible ancestor is a place among the couple's children: haze of a card's size,
      // and a tap on it goes on along the line.
      if (tile.gap) return <div key={id} className={`tile-position tile-gap${tile.place ? ' tile-place' : ''}${weak(tile.status)}`} style={style} data-gen={gen}
        aria-hidden={tile.hint || tile.opens || tile.yearMark ? undefined : 'true'}>
        {tile.opens ? <button className="tree-gap" title={model.info[tile.opens].short} aria-label={model.info[tile.opens].short} onClick={() => actions.current.open(tile.opens!)}/>
          : <span className="tree-gap"/>}
        {tile.hint && <button className="gap-hint" title={model.info[tile.hint].short} onClick={() => actions.current.open(tile.hint!)}>{model.info[tile.hint].givenName || model.info[tile.hint].short.split(' ')[0]}</button>}
        {tile.yearMark && <span className="gap-year" style={{'--seal-scale':1/zoom} as CSSProperties}>{tile.yearMark}</span>}
      </div>;
      const person = model.info[id];
      if (person.knot) return <div key={id} className="tile-position" style={style} aria-hidden="true">
        <span className="tree-knot"/>
      </div>;
      const dates = model.tileDates(id);
      const mention = !person.birth && !person.death ? person.referenceYear : undefined;
      const year = dates.birth || dates.death || mention || person.referenceText;
      const life = !person.connector && year ? lifeLabel({...person, birthText: dates.birth, deathText: dates.death}, labels, lang) : '';
      const compact = person.referenceBaptism ? life : year;
      const growth = person.growth;
      const confirmed = growth.confirmed.length > 0;
      const name = model.familyName(id, tile.spouse);
      const title = person.hidden?[labels.hiddenPerson,life].filter(Boolean).join(' · '):[person.readerName ? name.name : person.fullName, life, dates.possible ? labels.sameAs : '', confirmed ? words.confirmed : growth.treeMemory ? words.tree : growth.memory ? words.memory : growth.found ? words.found : ''].filter(Boolean).join(' · ');
      const showFace = !distant && tile.w * zoom >= FACE_FROM;
      const portrait = showFace ? person.portrait : undefined;
      const question = showFace && !portrait ? person.pictureQuestion : undefined;
      const faceTitle = question ? inLanguage(question.ours.caption,lang) : '';
      const sign = isPerson(person) && tile.w * zoom >= 76 ? signs.get(id) : undefined;
      return <div key={id} className={`tile-position${distant ? ' tile-distant' : ''}${distant && whole ? ' tile-whole' : ''}${mini ? ' tile-mini' : ''}${label ? ' tile-named' : ''}${portrait || question ? ' tile-with-face' : ''}`} style={style} data-gen={gen}>
        {tile.assumed && <span className="assumed-haze" aria-hidden="true"/>}
        {Array.from({length: stackLayers}, (_, i) => {
          const offset = (stackLayers - i) * STACK_STEP;
          return <span key={i} className="stack-back" aria-hidden="true" style={{translate: `${offset}px ${-offset}px`}}/>;
        })}
        <button data-person={id} className={`tree-tile${person.hidden?' private-tile':''}${uncertain(tile.status) ? ' hyp' : ''}${weak(tile.status)}${route?.has(id)?' on-thread':''}${id === center ? ' tree-centre' : ''}`}
          title={title} aria-label={faceTitle ? title+' · '+faceTitle : title} aria-current={id === center ? 'true' : undefined}
          onClick={() => actions.current.open(id, tile.spouse)}
          onPointerEnter={event => { if (event.pointerType === 'mouse') light(id); }}
          onPointerLeave={() => light('')}>
          {person.hidden?<strong>{mini||tile.w*zoom<76?'•':labels.hiddenPerson}</strong>
            : mini ? tile.w * zoom >= INITIAL && <strong>{(person.givenName || person.treeName).slice(0, 1)}</strong>
            : label ? <strong>{label.name}</strong>
            : <strong>{whole ? name.tree : person.givenName || name.tree}</strong>}
          {!distant && tile.w >= 100 && name.maiden && <small className="maiden">{name.maiden}</small>}
          {mini || label || !life ? null : <small className={dates.possible ? 'guess' : undefined}>{whole ? mention && !person.referenceBaptism ? mention : life : compact}</small>}
          {!distant && (confirmed || growth.firmMemory) && <span className="tile-provenance" aria-hidden="true">
            <i className="growth-confirm">✓</i>
            {confirmed && <i>▤</i>}
          </span>}
        </button>
        {(portrait || question) && <button className={'tile-face'+(question?' face-question':'')} tabIndex={-1}
          title={faceTitle || title} aria-label={faceTitle || title} onClick={()=>actions.current.open(id,tile.spouse)}>
          {portrait ? <Face key={portrait.asset} portrait={portrait.icon?{...portrait,asset:portrait.icon}:portrait}/>
            : <img alt="" src={question!.ours.treeIcon || question!.ours.asset} draggable={false} loading="lazy"/>}
        </button>}
        {sign && <span className="tile-seal" data-pan-ignore style={{'--seal-scale':1/zoom} as CSSProperties}>
          <ClanSignButton sign={sign} open={actions.current.sign}/>
        </span>}
      </div>;
    })}
  </>;
});

export default function TreeStage({model,id,spouse,go,labels,onVisible,children,signs,openSign,me,branch,story}: {
  me?: string; branch:boolean; story?:ReactNode;
  model: Model; id: string; spouse?: string; go: (id: string, spouse?: string) => void; labels: Row;
  onVisible?: (visible: Set<string>) => void; children: (visible: Set<string>) => ReactNode;
  signs: ClanSign[]; openSign: (sign: ClanSign) => void;
}) {
  const stage = useRef<HTMLDivElement>(null);
  const content = useRef({w: 0, h: 0});
  const [size, setSize] = useState({w: 0, h: 0});
  const [resizing, setResizing] = useState(true);
  // How many generations of ancestors the reader asked for; until they ask, the screen decides.
  const [want, setWant] = useState<number | null>(null);
  const actions = useRef<TileActions>({open: go, sign: openSign});
  actions.current = {open: go, sign: openSign};
  const signedCards = useMemo(() => new Map(signs.map(sign => [sign.at, sign])), [signs]);

  useLayoutEffect(() => {
    const el = stage.current;
    if (!el) return;
    let timer = setTimeout(() => setResizing(false), 260);
    let w = el.clientWidth, h = el.clientHeight;
    setSize({w,h});
    const observer = new ResizeObserver(([entry]) => {
      const {width,height} = entry.contentRect;
      if (w === Math.round(width) && h === Math.round(height)) return;
      w = Math.round(width); h = Math.round(height);
      setSize({w,h});
      setResizing(true);
      clearTimeout(timer);
      timer = setTimeout(() => setResizing(false), 260);
    });
    observer.observe(el);
    return () => { observer.disconnect(); clearTimeout(timer); };
  }, []);

  const room = Math.max(130,size.h - (size.w < 560 ? 72 : 90) - (story ? 66 : 0));
  const range = useMemo(() => size.w ? levelRange(model,id,size.w,room,spouse) : {max: 1, auto: 1, turns: []}, [model,id,size.w,room,spouse]);
  // Leave one more generation to discover on entering a guest's branch.
  const opening = model.clans && range.max > 2 ? Math.min(range.max - 1, range.auto) : range.auto;
  const level = Math.min(range.max, Math.max(1, want ?? opening));
  const layout = useMemo(() => size.w ? layoutTree(model,id,size.w,level,room,spouse) : null, [model,id,size.w,level,room,spouse]);
  const depth = layout?.depth ?? 1;
  content.current = layout ? {w: layout.width, h: layout.height} : {w: 0, h: 0};
  // Only an open overview needs to hear about a resize. The corner map
  // can read the layout directly, without rendering the whole page again.
  useEffect(() => {
    if (layout) onVisible?.(layout.visible);
  }, [layout, onVisible]);

  const wheel = useRef<(direction: number, at: {x: number; y: number}) => void>(() => {});
  const clock = useClock();
  const minZoom = clock ? .4 : .45;
  const {t,setT,moving,focal} = useZoomPan(stage, {min: minZoom, max: 3.5, content, horizontalWheel: true,
    onStep: (direction, at) => wheel.current(direction, at)});
  const base = useRef(1);
  const fit = useCallback(() => {
    if (!layout || !size.h) return;
    // Every generation fills the stage; a row of children wider than the screen pans sideways instead of shrinking it.
    const top = clock ? (size.w<=500?100:58) : branch ? 58 : 0;
    let {k,x,y} = fitView(layout, size.w, room-top, level > range.auto);
    // In time, the children at either end of the row matter as much as the
    // centre. Frame them together if given names will still fit.
    if (clock && layout.tiles.some(tile=>tile.gen<0)) {
      let {x0,x1} = layout.box;
      const {y0,y1} = layout.box;
      // A long row can put every child with an age outside a phone. Keep the
      // couple and that year's children together on entry and on recenter.
      // Moving the slider never moves the viewport.
      if ((size.w-12)/(x1-x0) < minZoom) {
        const group = layout.tiles.filter(tile=>{
          if (tile.gap || tile.gen>0 || !isPerson(model.info[tile.id])) return false;
          if (!tile.gen) return true;
          return overlaps(lifetime(model.info[tile.id]),clock.year,clock.from);
        });
        if (group.some(tile=>tile.gen<0)) {
          x0 = Math.min(...group.map(tile=>tile.x));
          x1 = Math.max(...group.map(tile=>tile.x+tile.w));
        }
      }
      const all = (size.w-12)/(x1-x0);
      if (all >= minZoom && all < k) {
        k = all;
        x = (size.w-(x0+x1)*k)/2;
        y = (room-top-(y0+y1)*k)/2;
      }
    }
    base.current = k;
    setT({k,x,y:y+top});
  }, [layout,size,room,setT,level,range.auto,clock,model,minZoom,branch]);
  // The detailed cards can arrive in the middle of a drag. Leave an unchanged frame where the hand put it.
  const frame = useRef('');
  useLayoutEffect(() => {
    const next = [id,spouse,level,size.w,room,branch,!!clock,layout?.width,layout?.height].join('|');
    if (frame.current !== next) fit();
    frame.current = next;
  }, [fit,id,spouse,level,size.w,room,branch,clock,layout]);

  // Zooming like a map, in people instead of pixels: one turn of the wheel, one pinch or one press of a round
  // button is one step. Outwards draws one more generation of ancestors; once all of them are open it goes back the
  // way the reader came, and with no such way one step along the kinship towards the family's home people, so
  // outwards always leads back to the wide tree. Inwards over a person moves the tree to that person and keeps the
  // branch that stood above them; inwards elsewhere drops the oldest generation.
  const trail = useRef<{id: string; want: number | null}[]>([]);
  const [turns,setTurns] = useState<ClanTurn[]>([]);
  const expected = useRef('');
  const here = useRef({id, spouse, want});
  useLayoutEffect(() => {
    const from = here.current;
    here.current = {id, spouse, want};
    if (from.id === id && (!model.clans || from.spouse === spouse)) return;
    if (expected.current === id) { expected.current = ''; return; }
    if (model.clans) { setTurns([]); setWant(null); return; }
    // A person chosen any other way (a click, the search, the browser's Back) joins the same way back.
    const back = trail.current.at(-1);
    if (back?.id === id) { trail.current.pop(); setWant(back.want); }
    else trail.current = [...trail.current.slice(-39), from];
  });
  const {homeward,thread} = useThread(model,id,branch?undefined:me);
  const [following,follow] = useState(false);
  useLayoutEffect(()=>{
    if (!following || !layout || !thread.walk.length || branch || clock) return;
    const pair = layout.tiles.filter(tile=>tile.id===id||tile.id===thread.walk[0].id);
    if(pair.length!==2)return;
    const left=Math.min(...pair.map(tile=>tile.x)),right=Math.max(...pair.map(tile=>tile.x+tile.w));
    const {x,y,k}=fitView(layout,size.w,room,level>range.auto);
    if(left*k+x<8||right*k+x>size.w-8){
      const scale=Math.max(minZoom,Math.min(k,(size.w-16)/(right-left)));
      base.current=scale;
      setT({k:scale,x:(size.w-(left+right)*scale)/2,y:room/2+(y-room/2)*scale/k});
    }
  },[following,thread,layout,branch,clock,id,size.w,room,level,range.auto,minZoom,setT]);
  useEffect(()=>{if (!thread.walk.length || branch || clock) follow(false)},[thread,branch,clock]);
  const move = useCallback((to: string, asked: number | null) => {
    expected.current = to;
    setWant(asked === null ? null : Math.max(1, asked));
    go(to);
  }, [go]);
  const clan = useMemo(() => model.clans ? clanSteps(model,homeward,id,spouse) : null, [model,homeward,id,spouse]);
  const [bumped, setBumped] = useState(0);
  const next = useCallback((out:boolean, target?:string) =>
    clan && clanTurn(clan,{id,spouse,want},turns,range,level,out,target), [clan,id,spouse,want,turns,range,level]);
  const turn = useCallback((out:boolean, target?:string) => {
    const step=next(out,target);
    if (!step) return setBumped(n=>n+1);
    setTurns(step.trail);
    setWant(step.to.want);
    if (step.to.id!==id) { expected.current=step.to.id; go(step.to.id,step.to.spouse); }
  },[next,id,go]);
  const farther = useCallback(() => {
    if (clan) return turn(true);
    if (level < range.max) return setWant(range.turns.find(turn => turn > level) ?? range.max);
    const back = trail.current.pop();
    if (back) return move(back.id, back.want);
    let home = homeward.get(id);
    while (home && model.info[home.id].knot) home = homeward.get(home.id);
    if (home) move(home.id, home.kind === 'down' ? level + 1 : home.kind === 'up' ? level - 1 : level);
    else setBumped(n => n + 1);
  }, [level,range,homeward,id,move,model,clan,turn]);
  const closer = useCallback((at?: {x: number; y: number}) => {
    const hit = at && layout?.tiles.reduce<{tile: Layout['tiles'][number] | null; far: number}>((best, tile) => {
      const x = (at.x - t.x) / t.k, y = (at.y - t.y) / t.k;
      const far = Math.hypot(Math.max(tile.x - x, 0, x - tile.x - tile.w), Math.max(tile.y - y, 0, y - tile.y - tile.h));
      return far < best.far ? {tile, far} : best;
    }, {tile: null, far: 24 / t.k}).tile;
    if (clan) return turn(false,hit?.id);
    if (hit && isPerson(model.info[hit.id]) && hit.gen !== 0) {
      trail.current.push({id, want});
      move(hit.id, hit.gen > 0 ? level - hit.gen : level);
    } else if (level > 1) setWant(range.turns.findLast(turn => turn < level) ?? 1);
    else setBumped(n => n + 1);
  }, [layout,t,id,want,level,move,model,range,clan,turn]);
  const canWiden = clan ? !!next(true) : level < range.max || trail.current.length > 0 || homeward.has(id);
  const canNarrow = clan ? !!next(false) : level > 1;
  wheel.current = (direction, at) => direction > 0 ? farther() : closer(at);
  // A pinch scales the picture under the fingers; past a fair stretch it becomes the same single step.
  const spent = useRef(false);
  useEffect(() => {
    if (!moving || !focal.current || spent.current) return;
    const stretch = t.k / base.current;
    if (stretch > .78 && stretch < 1.32) return;
    spent.current = true;
    if (stretch < 1) farther(); else closer(focal.current);
  }, [t.k]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!moving && spent.current) { spent.current = false; fit(); }
  }, [moving]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const key = (event: KeyboardEvent) => {
      const el = event.target as HTMLElement;
      if (event.defaultPrevented || el.closest('input, textarea, select, dialog, .overview, .lightbox') ||
          event.metaKey || event.ctrlKey || event.altKey) return;
      const [father,mother] = model.parents(id).slots;
      const selectable = (pid: string) => isPerson(model.info[pid]);
      const sibs = [...model.siblings(id).filter(selectable),id].sort(model.bySeniority);
      const i = sibs.indexOf(id), mate = model.spouses(id).find(selectable);
      const to = event.key === 'ArrowUp' ? [father,mother].find(slot=>slot&&selectable(slot.id))?.id : event.key === 'ArrowDown' ? model.children(id).find(selectable) :
        event.key === 'ArrowLeft' ? sibs[i-1] || mate : event.key === 'ArrowRight' ? sibs[i+1] || mate : '';
      if (to) { event.preventDefault(); go(to); }
      else if (event.key === '+' || event.key === '=') closer();
      else if (event.key === '-' || event.key === '_') farther();
      else if (event.key === '0' || event.key === 'Home') fit();
    };
    addEventListener('keydown', key);
    return () => removeEventListener('keydown', key);
  }, [model,id,go,farther,closer,fit]);

  // Only a few distinct values, so the tiles are redrawn when a row becomes readable, not on every pinch step.
  const zoom = Math.round(t.k * 10) / 10;
  const world = useRef<HTMLDivElement>(null);
  const jumps = useTileYears(world,model,labels.languageCode,!!onVisible,layout,zoom);
  return <div className="tree-main">
    {jumps}
    {!clock && !onVisible && (clan?.across
      ? <button className="thread-bar" onClick={()=>go(clan.across!.id)}>{lineTitle(clan.across,model,labels)} →</button>
      : <ThreadBar thread={thread} model={model} me={me} branch={branch}
          language={labels.languageCode} active={following} toggle={()=>follow(!following)} go={pid=>go(pid)}/>)}
    {!onVisible && story}
    {layout && !onVisible && <YearBar model={model} ids={layout.visible} center={id} language={labels.languageCode}/>}
    <div className="tree-canvas">
      <div ref={stage} className={`stage${moving ? ' moving' : ''}${resizing ? ' resizing' : ''}`}
        role="group" aria-label={labels.graph}>
        {layout && <div ref={world} className="world" style={{width:layout.width, height:layout.height, transform:`translate(${t.x}px,${t.y}px) scale(${t.k})`}}>
          <TreeTiles layout={layout} model={model} center={id} labels={labels} actions={actions} zoom={zoom} signs={signedCards}
            route={following&&!clock?thread.order:undefined} drawn={`${id}:${level}:${layout.width}`}/>
        </div>}
        <div className="controls" data-pan-ignore>
          <button aria-label={labels.farther} title={labels.farther} onClick={farther} disabled={!canWiden}>−</button>
          <span key={bumped} className={`lvl${bumped ? ' bump' : ''}`} title={labels.levelTitle} aria-label={`${labels.levelTitle}: ${depth}`}><b>{depth}</b><i>↑</i></span>
          <button aria-label={labels.closer} title={labels.closer} onClick={() => closer()} disabled={!canNarrow}>+</button>
          <button aria-label={labels.recenter} title={labels.recenter} onClick={fit}>⌖</button>
        </div>
        {layout && children(layout.visible)}
      </div>
    </div>
  </div>;
}
