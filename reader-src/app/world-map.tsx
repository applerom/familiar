'use client';
import {profile} from './reader-profile';
import {locales} from './languages';
import {useEffect,useMemo,useRef,useState} from 'react';
import land from './assets/world-land.json';
import type {Language} from './i18n';
import {translated} from './tree/model';
import './world-map.css';

type Text=Record<Language,string>;
type Person={id:string;name:string;kin:Text;person_id?:string};
type Place={story?:{title:Text;paragraphs:Record<Language,string[]>;evidence:Text};id:string;place:Text|string;lat:number;lon:number;people:string[];years:string;interest:Text;evidence:Text;group:string;km_from_home:number;uncertain:boolean;regional?:boolean;chapter?:{feed:string;id:string}};
type Home={id:string;place:Text|string;lat:number;lon:number;group:string};
type Route={id:string;person:string;years:string;stops:string[];group:string;uncertain:boolean};
export type WorldAtlas={homes:Home[];people:Record<string,Person>;places:Place[];paths:Route[];unlocated:Person[]};
export const worldText=locales('world-map.worldText',{
 ru:{story:'История',nav:'По миру',title:'Семья по миру',eyebrow:'Из нескольких деревень — через океаны',intro:'Вот наши деревни. А вот куда дошли люди из нашей семьи: за работой, на службе, по своей воле и поневоле.',family:'Куда дошли наши',order:'От самого далёкого места к ближнему',relation:'Родство указано от автора семейного дерева.',namesakes:'Та же фамилия — другая история',namesakeNote:'Однофамильцы. Родство с нашей семьёй пока ищем.',namesake:'Однофамильцы',home:'Родные деревни',distance:'от дома',km:'км',aboutDistance:'Расстояние по прямой от родной деревни, округлено. Точки приблизительные; линия соединяет известные места и не показывает точную дорогу.',route:'Чья дорога',all:'Все дороги',world:'Весь мир',europe:'Европа',america:'Америка',asia:'Азия',oceania:'Океания',zoomIn:'Приблизить',zoomOut:'Отдалить',pan:'Карту можно двигать пальцем. Кнопки + и − меняют масштаб.',details:'Подробнее — по документам',person:'Открыть человека',chapter:'Читать главу',regional:'Область, не точное место',version:'Мы так думаем: часть пути сложена из бумаг',solid:'Известные места',dashed:'Восстановленные связи',privacy:'Только имена и родство',privacyHint:'Для возможно живых людей места, годы и дороги не показываем.',noCard:'',mapTitle:'Карта мест и дорог семьи',selected:'На карте',clear:'Снять выделение',choose:'Нажмите на точку или выберите место ниже.',source:'Контур: Natural Earth, общественное достояние. Всё хранится в приложении.'},
 pl:{story:'Historia',nav:'Na świecie',title:'Rodzina na świecie',eyebrow:'Z kilku wsi — przez oceany',intro:'Oto nasze rodzinne wsie. A oto dokąd dotarli nasi bliscy: za pracą, na służbie, z własnej woli lub pod przymusem.',family:'Dokąd dotarli nasi',order:'Od najdalszego miejsca do najbliższego',relation:'Pokrewieństwo podano względem autora drzewa.',namesakes:'To samo nazwisko — inna historia',namesakeNote:'Osoby o tym samym nazwisku. Pokrewieństwa z naszą rodziną jeszcze szukamy.',namesake:'To samo nazwisko',home:'Rodzinne wsie',distance:'od domu',km:'km',aboutDistance:'Odległości w linii prostej od rodzinnej wsi, zaokrąglone. Punkty są przybliżone; linie łączą znane miejsca, nie pokazują dokładnej trasy.',route:'Czyja droga',all:'Wszystkie drogi',world:'Cały świat',europe:'Europa',america:'Ameryka',asia:'Azja',oceania:'Oceania',zoomIn:'Przybliż',zoomOut:'Oddal',pan:'Przesuwaj mapę palcem. Przyciski + i − zmieniają skalę.',details:'Więcej — według dokumentów',person:'Otwórz osobę',chapter:'Czytaj rozdział',regional:'Region, nie dokładne miejsce',version:'Tak myślimy: część drogi złożona z dokumentów',solid:'Znane miejsca',dashed:'Odtworzone powiązania',privacy:'Tylko imiona i pokrewieństwo',privacyHint:'Nie pokazujemy miejsc, lat ani dróg osób, które mogą żyć.',noCard:'',mapTitle:'Mapa miejsc i dróg rodziny',selected:'Na mapie',clear:'Usuń zaznaczenie',choose:'Naciśnij punkt lub wybierz miejsce poniżej.',source:'Zarys: Natural Earth, domena publiczna. Wszystko jest zapisane w aplikacji.'},
 en:{story:'Story',nav:'World',title:'Family around the world',eyebrow:'From a few villages — across oceans',intro:'Here are our home villages. And here is where our family went: for work, on service, by choice and by force.',family:'Where our family went',order:'From farthest away to closest to home',relation:'Relationships are given from the family-tree author’s perspective.',namesakes:'Same surname — another story',namesakeNote:'People sharing a surname. We are still looking for the kinship to our family.',namesake:'Same surname',home:'Home villages',distance:'from home',km:'km',aboutDistance:'Rounded straight-line distances from the home village. Points are approximate; lines connect known places, not exact travel routes.',route:'Whose journey',all:'All journeys',world:'Whole world',europe:'Europe',america:'America',asia:'Asia',oceania:'Oceania',zoomIn:'Zoom in',zoomOut:'Zoom out',pan:'Drag the map with your finger. Use + and − to zoom.',details:'More — from the records',person:'Open person',chapter:'Read chapter',regional:'Region, not an exact location',version:'We think so: part of the way is put together from papers',solid:'Known places',dashed:'Reconstructed connections',privacy:'Names and relationships only',privacyHint:'For possibly living people, we show no places, years or journeys.',noCard:'',mapTitle:'Map of the family’s places and journeys',selected:'On the map',clear:'Clear selection',choose:'Tap a point or choose a place below.',source:'Outline: Natural Earth, public domain. Everything is stored in the app.'},
 sv:{story:'Berättelse',nav:'I världen',title:'Familjen i världen',eyebrow:'Från några byar — över oceanerna',intro:'Här är våra hembyar. Och här är platserna dit familjen kom: för arbete, i tjänst, av egen vilja och under tvång.',family:'Dit vår familj kom',order:'Från längst bort till närmast hem',relation:'Släktskapet anges från släktträdets författares perspektiv.',namesakes:'Samma efternamn — en annan historia',namesakeNote:'Personer med samma efternamn. Släktskapet med vår familj söker vi ännu.',namesake:'Samma efternamn',home:'Hembyarna',distance:'hemifrån',km:'km',aboutDistance:'Avrundade avstånd fågelvägen från hembyn. Punkterna är ungefärliga; linjerna förbinder kända platser, inte exakta resvägar.',route:'Vems resa',all:'Alla resor',world:'Hela världen',europe:'Europa',america:'Amerika',asia:'Asien',oceania:'Oceanien',zoomIn:'Zooma in',zoomOut:'Zooma ut',pan:'Dra kartan med fingret. Använd + och − för att zooma.',details:'Mer — enligt handlingarna',person:'Öppna personen',chapter:'Läs kapitlet',regional:'Region, inte en exakt plats',version:'Vi tror det: en del av vägen är hopsatt ur papper',solid:'Kända platser',dashed:'Rekonstruerade kopplingar',privacy:'Bara namn och släktskap',privacyHint:'För personer som kan vara i livet visar vi inga platser, år eller resor.',noCard:'',mapTitle:'Karta över familjens platser och resor',selected:'På kartan',clear:'Ta bort markeringen',choose:'Tryck på en punkt eller välj en plats nedan.',source:'Kontur: Natural Earth, allmän egendom. Allt lagras i appen.'}
});
type Extent={x:number;y:number;w:number;h:number};
const WORLD:Extent={x:-15,y:0,w:1110,h:525};
const REGIONS:Record<string,Extent>={world:WORLD,europe:{x:488,y:51,w:220,h:130},america:{x:150,y:40,w:215,h:150},asia:{x:825,y:92,w:205,h:145},oceania:{x:916,y:255,w:166,h:126}};
const xy=(p:{lat:number;lon:number})=>[(p.lon+180)*3,(85-p.lat)*3];
// Split at the date line instead of drawing a trip across the whole map.
function segment(a:number[],b:number[]){
 const [x,y]=a;let [endX,endY]=b;
 if(Math.abs(endX-x)>540){const shift=endX>x?-1080:1080;endX+=shift;const edge=endX<0?0:1080;const edgeY=y+(endY-y)*(edge-x)/(endX-x);return `M${x},${y}L${edge},${edgeY}M${edge===0?1080:0},${edgeY}L${b[0]},${endY}`}
 return `M${x},${y}Q${(x+endX)/2},${Math.min(y,endY)-Math.min(Math.abs(endX-x)*.15,58)} ${endX},${endY}`;
}
export default function WorldMap({atlas,language,go,openFeed,feeds,paperPlaces,papersLabel,name}:{atlas?:WorldAtlas;language:Language;go:(id:string,details?:boolean)=>void;openFeed:(id:string,step:number)=>void;feeds:{id:string;chapters:{id:string}[]}[];paperPlaces:Set<string>;papersLabel:string;name:(pid:string)=>string|undefined}){
 const t=worldText[language];const [extent,setExtent]=useState(WORLD);const [selected,setSelected]=useState('');const [route,setRoute]=useState('');const [namesakes,setNamesakes]=useState(false);const drag=useRef<{x:number;y:number;extent:Extent;moved:boolean}|null>(null);const mapBox=useRef<HTMLDivElement>(null);const svg=useRef<SVGSVGElement>(null);const [size,setSize]=useState({width:1000,height:460});
 useEffect(()=>{const el=svg.current;if(!el)return;const update=()=>{const {width,height}=el.getBoundingClientRect();setSize({width,height})};const observer=new ResizeObserver(update);observer.observe(el);update();return()=>observer.disconnect()},[atlas]);
 const places=useMemo(()=>[...(atlas?.places||[])].sort((a,b)=>b.km_from_home-a.km_from_home),[atlas]);
 if(!atlas)return null;
 const tr=(value:Text|string)=>translated(value,language);
 const paperLink=(name:Text|string)=>{const names=typeof name==='string'?[name]:Object.values(name||{});
  const place=names.find(value=>paperPlaces.has(value));
  return place?<a href={'#view=papers&place='+encodeURIComponent(place)}>{papersLabel} →</a>:null};
 const shown=places.filter(p=>(namesakes||p.group!=='namesake')&&(!route||atlas.paths.find(r=>r.id===route)?.stops.includes(p.id)));
 const paths=atlas.paths.filter(r=>(namesakes||r.group!=='namesake')&&(!route||route===r.id));
 const homePoints=atlas.homes.filter(h=>(namesakes||h.group!=='namesake')&&(!route||paths.some(r=>r.stops.includes(h.id))));
 const strangers=places.filter(p=>p.group==='namesake');
 const points=new Map<string,Home|Place>([...atlas.homes,...places].map(p=>[p.id,p]));
 const chosen=shown.find(p=>p.id===selected);
 const px=1/Math.max(.01,Math.min(size.width/extent.w,size.height/extent.h));
 const related=new Set(chosen?atlas.paths.filter(r=>r.stops.includes(chosen.id)).map(r=>r.id):[]);
 const zoom=(factor:number)=>setExtent(e=>{const w=Math.max(65,Math.min(WORLD.w,e.w*factor)),h=w*WORLD.h/WORLD.w;return{x:e.x+(e.w-w)/2,y:e.y+(e.h-h)/2,w,h}});
 const pick=(id:string)=>{if(!drag.current?.moved)setSelected(id)};
 const focusPlace=(p:Place)=>{setSelected(p.id);if(p.group==='namesake')setNamesakes(true);setRoute('');const [x,y]=xy(p);setExtent({x:x-100,y:y-60,w:200,h:120});mapBox.current?.scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth',block:'start'})};
 const chapter=(p:Place)=>{if(!p.chapter)return null;const f=feeds.find(f=>f.id===p.chapter!.feed);const step=f?.chapters.findIndex(c=>c.id===p.chapter!.id)??-1;return f&&step>=0?{id:f.id,step}:null};
 const personName=(p:Person)=>p.person_id&&name(p.person_id)||p.name;
 const personLink=(p:Person)=>p.person_id?<a href={'#person='+encodeURIComponent(p.person_id)+'&details=1'} onClick={e=>{if(!e.ctrlKey&&!e.metaKey&&!e.shiftKey){e.preventDefault();go(p.person_id!,true)}}}>{personName(p)}</a>:<strong>{personName(p)}</strong>;
 const titleLink=(p:Place)=>{const pid=atlas.people[p.people[0]]?.person_id;const c=chapter(p);return pid?<a href={'#person='+encodeURIComponent(pid)+'&details=1'} onClick={e=>{if(!e.ctrlKey&&!e.metaKey&&!e.shiftKey){e.preventDefault();go(pid,true)}}}>{tr(p.place)} <span aria-hidden="true">↗</span></a>:c?<a href={'#feed='+c.id+'&step='+(c.step+1)} onClick={e=>{if(!e.ctrlKey&&!e.metaKey&&!e.shiftKey){e.preventDefault();openFeed(c.id,c.step)}}}>{tr(p.place)} <span aria-hidden="true">↗</span></a>:<button onClick={()=>focusPlace(p)}>{tr(p.place)}</button>};
 const card=(p:Place,spotlight=false)=><article key={p.id} id={spotlight?undefined:'world-'+p.id} className={'atlas-place'+(p.uncertain?' uncertain':'')+(p.group==='namesake'?' namesake':'')+(spotlight?' spotlight':'')}>
  <div className="atlas-place-top"><span className="atlas-distance">≈ {Math.round(p.km_from_home/10)*10>0?(Math.round(p.km_from_home/10)*10).toLocaleString(language):p.km_from_home} {t.km} <small>{t.distance}</small></span><button className="atlas-pin" onClick={()=>focusPlace(p)} aria-label={t.selected+': '+tr(p.place)}>⌖</button></div>
  <h3>{titleLink(p)}</h3>
  <ul className="atlas-people">{p.people.map(id=>{const person=atlas.people[id];return person?<li key={id}>{personLink(person)}<span>{tr(person.kin)}</span></li>:null})}</ul>
  <p className="atlas-interest">{tr(p.interest)}</p>
  <div className="atlas-place-foot"><span>{p.years}</span>{p.regional&&<span>{t.regional}</span>}{p.group==='namesake'&&<span className="atlas-namesake-tag">{t.namesake}</span>}</div>
  {paperLink(p.place)}
  {p.story&&<details className="atlas-story"><summary>{t.story} · {tr(p.story.title)}</summary>{(p.story.paragraphs[language]||p.story.paragraphs[profile().family.source_language]||[]).map((text,i)=><p key={i}>{text}</p>)}</details>}
  <details className="atlas-evidence"><summary>{t.details}</summary><p>{tr(p.evidence)}</p>{p.story&&<p className="atlas-story-basis">{tr(p.story.evidence)}</p>}{p.uncertain&&<p>{t.version}</p>}{chapter(p)&&<a href={'#feed='+chapter(p)!.id+'&step='+(chapter(p)!.step+1)} onClick={e=>{if(!e.ctrlKey&&!e.metaKey&&!e.shiftKey){e.preventDefault();openFeed(chapter(p)!.id,chapter(p)!.step)}}}>{t.chapter} →</a>}{!p.people.some(id=>atlas.people[id]?.person_id)&&!chapter(p)&&<p>{t.noCard}</p>}</details>
 </article>;
 return <main className="atlas-page">
  <header className="atlas-intro">{atlas.homes.length>0&&<p className="atlas-eyebrow">{t.eyebrow}</p>}<h1>{t.title}</h1>{atlas.homes.length>0&&<p>{t.intro}</p>}</header>
  <section className="atlas-map-section" aria-label={t.mapTitle} ref={mapBox}>
   <div className="atlas-regions" aria-label={t.mapTitle}>{Object.keys(REGIONS).map(k=><button key={k} onClick={()=>setExtent(REGIONS[k])}>{t[k as 'world'|'europe'|'america'|'asia'|'oceania']}</button>)}</div>
   <div className="atlas-canvas">
    <svg ref={svg} className="atlas-svg" viewBox={`${extent.x} ${extent.y} ${extent.w} ${extent.h}`} aria-label={t.mapTitle} role="group"
     onPointerDown={e=>{if((e.target as Element).closest('[data-point]'))return;drag.current={x:e.clientX,y:e.clientY,extent,moved:false};e.currentTarget.setPointerCapture(e.pointerId)}}
     onPointerMove={e=>{const d=drag.current;if(!d)return;const box=e.currentTarget.getBoundingClientRect();const scale=Math.min(box.width/d.extent.w,box.height/d.extent.h);const dx=(e.clientX-d.x)/scale,dy=(e.clientY-d.y)/scale;d.moved ||= Math.abs(dx)+Math.abs(dy)>3;setExtent({...d.extent,x:Math.max(-300,Math.min(1050,d.extent.x-dx)),y:Math.max(-220,Math.min(500,d.extent.y-dy))})}}
     onPointerUp={()=>{drag.current=null}} onPointerCancel={()=>{drag.current=null}}>
     <title>{t.mapTitle}</title><desc>{t.aboutDistance}</desc>
     <path d={land.path} className="atlas-land" fillRule="evenodd"/>
     {[30,0,-30].map(lat=><path key={lat} d={`M0 ${(85-lat)*3}H1080`} className="atlas-graticule"/>)}
     <g className="atlas-paths">{paths.map(r=><path key={r.id} d={r.stops.slice(1).map((id,i)=>segment(xy(points.get(r.stops[i])!),xy(points.get(id)!))).join(' ')} className={(r.uncertain?'reconstructed ':'')+(r.group==='namesake'?'namesake ':'')+(route||related.has(r.id)?'lit':'')}><title>{personName(atlas.people[r.person])} · {r.years}</title></path>)}</g>
     {homePoints.map(h=>{const [x,y]=xy(h);return <g key={h.id} data-point="home" role="button" tabIndex={0} aria-label={t.home+': '+tr(h.place)} onClick={()=>{setExtent(REGIONS.europe);setSelected('')}} onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();setExtent(REGIONS.europe)}}}><title>{tr(h.place)}</title><circle cx={x} cy={y} r={14*px} fill="transparent"/><path d={`M${x},${y-6*px}l${6*px},${6*px}l${-6*px},${6*px}l${-6*px},${-6*px}Z`} className="atlas-home"/></g>})}
     {shown.map(p=>{const [x,y]=xy(p);return <g key={p.id} data-point={p.id} role="button" tabIndex={0} aria-label={tr(p.place)+': '+p.people.map(id=>personName(atlas.people[id])).join(', ')} onClick={()=>pick(p.id)} onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();pick(p.id)}}} className={'atlas-dot '+(p.group==='namesake'?'namesake ':'')+(selected===p.id?'selected':'')}><title>{tr(p.place)}</title><circle cx={x} cy={y} r={14*px} className="atlas-hit"/><circle cx={x} cy={y} r={(selected===p.id?6:3.5)*px} className="atlas-dot-core"/></g>})}
     <g className="atlas-map-labels" aria-hidden="true" style={{fontSize:11*px}}>
      {extent.w>600&&homePoints[0]&&<text x={xy(homePoints[0])[0]} y={xy(homePoints[0])[1]-14*px} textAnchor="middle">{t.home}</text>}
      {(chosen?[chosen]:extent.w>600?shown.filter(p=>['place-0','place-1','place-38'].includes(p.id)):[]).map(p=>{const [x,y]=xy(p);return <text key={p.id} x={x} y={y+18*px} textAnchor={x>800?'end':'middle'}>{tr(p.place).split(',')[0]}</text>})}
     </g>
    </svg>
    <div className="atlas-zoom"><button onClick={()=>zoom(.6)} aria-label={t.zoomIn}>+</button><button onClick={()=>zoom(1/.6)} aria-label={t.zoomOut}>−</button></div>
    <div className="atlas-legend">{homePoints.length>0&&<span><i className="home"/>{t.home}</span>}<span><i/>{t.solid}</span>{paths.some(r=>r.uncertain)&&<span><i className="dash"/>{t.dashed}</span>}{namesakes&&<span><i className="namesake"/>{t.namesake}</span>}</div>
   </div>
   <div className="atlas-tools">{atlas.paths.length>0&&<label className="atlas-route-label">{t.route}<select value={route} onChange={e=>{setRoute(e.target.value);setSelected('');setExtent(WORLD)}}><option value="">{t.all}</option>{atlas.paths.filter(r=>namesakes||r.group!=='namesake').map(r=><option key={r.id} value={r.id}>{personName(atlas.people[r.person])} · {r.years}</option>)}</select></label>}{strangers.length>0&&<label className="atlas-check"><input type="checkbox" checked={namesakes} onChange={e=>{setNamesakes(e.target.checked);setRoute('');setSelected('')}}/>{t.namesake}</label>}</div>
   <p className="atlas-map-hint">{t.pan}</p>
   {chosen&&<div className="atlas-selected" aria-live="polite"><button className="atlas-clear" onClick={()=>setSelected('')}>{t.clear} ×</button>{card(chosen,true)}</div>}
  </section>
  {atlas.homes.length>0&&<details className="atlas-homes"><summary>{t.home}</summary><p>{atlas.homes.filter(h=>h.group!=='namesake').map((h,i)=><span key={h.id}>{i>0?' · ':''}{tr(h.place)} {paperLink(h.place)}</span>)}</p></details>}
  <section className="atlas-destinations" aria-labelledby="atlas-family-heading"><div className="atlas-section-head"><h2 id="atlas-family-heading">{atlas.homes.length?t.family:t.mapTitle}</h2><p>{t.order}. {Object.values(atlas.people).some(p=>tr(p.kin))&&<span className="atlas-relation-note">{t.relation}</span>}</p></div><div className="atlas-list">{places.filter(p=>p.group!=='namesake').map(p=>card(p))}</div></section>
  {strangers.length>0&&<section className="atlas-namesakes" aria-labelledby="atlas-namesakes-heading"><div className="atlas-section-head"><h2 id="atlas-namesakes-heading">{t.namesakes}</h2><p>{t.namesakeNote}</p></div><div className="atlas-list">{strangers.map(p=>card(p))}</div></section>}
  {atlas.unlocated.length>0&&<aside className="atlas-privacy"><h2>{t.privacy}</h2><p>{t.privacyHint}</p><ul>{atlas.unlocated.map(p=><li key={p.id}><strong>{personName(p)}</strong> — {tr(p.kin)}</li>)}</ul></aside>}
  <footer className="atlas-footer"><p>{t.aboutDistance}</p><p>{t.source}</p></footer>
 </main>;
}
