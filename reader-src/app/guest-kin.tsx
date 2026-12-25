import {locales} from './languages';
import {plural,type Language} from './i18n';
import type {Research} from './reader-profile';
import Feedback from './tree/feedback';
import {kinshipTerm} from './tree/kinship';
import {lifeLabel,type Model,type Relation,type Row,type Slot} from './tree/model';

const words=locales('guest-kin.words',{
 ru:{title:'Как мы родня',shared:'Общий предок',guest:'Ваша линия',family:'Наша линия',version:'Предположение',paper:'По документу',memory:'По семейному дереву',you:'До вас ещё',maybe:'Мы предполагаем, что',unknown:'Мы ещё ищем общего предка.',weak:'У этой связи самая низкая оценка. Поможете её проверить?',help:'Поделиться с семьёй',steps:'Поколений от общего предка'},
 en:{title:'How we are related',shared:'Common ancestor',guest:'Your line',family:'Our line',version:'Hypothesis',paper:'Documented',memory:'Family tree',you:'To you',maybe:'Our working hypothesis',unknown:'We have yet to find a common ancestor.',weak:'We would especially welcome help with this link',help:'Tell the family',steps:'Generations from the common ancestor'},
 pl:{title:'Jak jesteśmy spokrewnieni',shared:'Wspólny przodek',guest:'Twoja linia',family:'Nasza linia',version:'Hipoteza',paper:'Według aktu',memory:'Drzewo rodzinne',you:'Do Ciebie jeszcze',maybe:'Według naszej hipotezy',unknown:'Wciąż szukamy wspólnego przodka.',weak:'Tu najbardziej przyda się Twoja pomoc',help:'Napisz do rodziny',steps:'Liczba pokoleń od wspólnego przodka'},
 sv:{title:'Så är vi släkt',shared:'Gemensam förfader',guest:'Din gren',family:'Vår gren',version:'Hypotes',paper:'Belagt i handling',memory:'Släktträdet',you:'Till dig återstår',maybe:'Enligt vår hypotes',unknown:'Vi söker fortfarande en gemensam förfader.',weak:'Här behöver vi särskilt din hjälp',help:'Berätta för familjen',steps:'Generationer från vår gemensamma förfader'}
});
const familyPaper=locales('guest-kin.familyPaper',{ru:'По семейным документам',en:'From family papers',pl:'Według rodzinnych dokumentów',sv:'Enligt familjens handlingar'});
export const guestTitle=(lang:Language)=>words[lang].title;

type Connection={representative:string;generations:number|null;form:Relation['g']};
const generation=(n:number,lang:Language)=>n+' '+plural(n,lang==='be'?['пакаленне','пакаленні','пакаленняў']:lang==='uk'?['покоління','покоління','поколінь']:lang==='ru'?['поколение','поколения','поколений']:lang==='pl'?['pokolenie','pokolenia','pokoleń']:lang==='sv'?['generation','generationer','generationer']:['generation','generations','generations'],lang);

export function degree(n1:number,n2:number,g:Relation['g'],lang:Language){
 const r:Relation={kind:n2===0?'ancestor':n1===0?'descendant':'collateral',n1,n2,g,sure:true};
 const direct=kinshipTerm(r,lang)?.word;
 const k=Math.min(n1,n2),remove=Math.abs(n1-n2);
 if(lang==='sv'){
  if(!k)return n1||n2?(n1?'förfader':'ättling')+', '+generation(n1||n2,lang):undefined;
  const word=['','syskon','kusin','tremänning','fyrmänning','femmänning','sexmänning','sjumänning'][k]||String(k)+'-männing';
  return remove?word+', '+generation(remove,lang)+(n1>n2?' över':' under'):word;
 }
 if(!k||!remove||k===1)return direct;
 const cousin=kinshipTerm({...r,n1:k,n2:k},lang)?.word;
 if(lang==='ru'&&g&&cousin){
  const prefix=cousin.split(' ')[0];
  const base=n1>n2?['дядя','тётя']:['племянник','племянница'];
  if(remove===1)return prefix+' '+base[Number(g==='f')];
  if(direct)return direct;
  const stem=n1>n2?['дед','бабушка']:['внук','внучка'];
  if(remove<=6)return prefix+' '+'пра'.repeat(remove-2)+stem[Number(g==='f')];
 }
 if(lang==='en'&&cousin)return cousin+' '+(remove===1?'once':remove===2?'twice':remove+' times')+' removed';
 if((lang==='be'||lang==='uk')&&cousin&&!direct){
  const direction=lang==='be'?(n1>n2?' вышэй':' ніжэй'):(n1>n2?' вище':' нижче');
  return cousin+', на '+generation(remove,lang)+direction;
 }
 if(lang==='pl'&&cousin)return cousin+', '+generation(remove,lang)+(n1>n2?' wyżej':' niżej');
 return direct;
}

// The same parent choices as the tree. Ties prefer a named clan root to its spouse.
export function sharedLines(model:Model,rep:string){
 const guest=model.ancestorsOf(model.guestAncestor||model.homes[0]),family=model.ancestorsOf(rep);
 const roots=new Set(model.clanLines.map(line=>line.id));
 const distance=(p:string)=>guest.get(p)!.n+family.get(p)!.n;
 const [top]=[...guest.keys()].filter(p=>family.has(p)).sort((a,b)=>distance(a)-distance(b)||Number(roots.has(b))-Number(roots.has(a)));
 if(!top)return;
 const line=(end:typeof guest)=>{
  const path=end.get(top)!.path!.slice().reverse();
  return {n:end.get(top)!.n,steps:path.slice(1).map((child,i)=>{
   const parent=path[i],edge=model.parents(child).slots.find(slot=>slot?.id===parent) as Slot;
   const version=edge.status==='hypothesis'||typeof edge.weight==='number'&&edge.weight<1;
   const paper=!version&&['verified','confirmed','accepted'].includes(edge.status);
   return {child,parent,edge,version,paper};
  })};
 };
 return {top,guest:line(guest),family:line(family)};
}

export function GuestKin({model,connection,labels,language,go,research}:{model:Model;connection:Connection;labels:Row;language:Language;go:(id:string,details:boolean)=>void;research?:Research}){
 const w=words[language],{representative:rep,generations:extra,form}=connection;
 const lines=sharedLines(model,rep);
 if(!lines)return <section className="page guest-kin"><h1>{w.title}</h1><p>{w.unknown}</p></section>;
 const {top,guest,family}=lines,steps=[...guest.steps,...family.steps];
 const n1=guest.n+(extra??0),n2=family.n;
 const term=degree(n1,n2,form,language);
 const relation=extra==null?{be:'для вашага продка',uk:'для вашого предка',ru:'для вашего предка',pl:'dla Twojego przodka',sv:'till din förfader',en:'of your ancestor'}[language]:'';
 const prefix=extra!=null&&language==='ru'&&form?(form==='f'?'ваша ':'ваш '):extra!=null&&language==='en'?'your ':'';
 const unsure=steps.some(s=>!s.paper);
 const weak=steps.filter(s=>s.version&&typeof s.edge.weight==='number').sort((a,b)=>a.edge.weight!-b.edge.weight!)[0];
 const name=(id:string)=>model.info[id].hidden?labels.lineOnly:model.info[id].short;
 const person=(id:string)=>{
  const info=model.info[id];
  return <button className={'kin-person'+(info.hidden?' private':'')} onClick={()=>go(id,true)}>
   <strong>{name(id)}</strong>{!info.hidden&&<small>{lifeLabel(info,labels,language)}</small>}
  </button>;
 };
 const row=(step:typeof steps[number])=>{
  const {parent,child,edge,version,paper}=step;
  const weight=edge.weight===undefined?'':Number((100*edge.weight).toFixed(2))+'%';
  const label=version?[w.version,weight].join(' '):paper?w.paper:w.memory;
  const entry=version?research?.versions?.findIndex(r=>r.people.includes(parent)&&r.people.includes(child)&&(!weight||weight===r.weight)):-1;
  return <div key={child} className={'kin-step'+(version?' version':'')+(weak===step?' weakest':'')}>
   {child===rep&&paper&&model.lineOnly.has(rep)?<span className="kin-joint">{familyPaper[language]}</span>:
    entry!=null&&entry>=0?<a className="kin-joint" href={'#view=research&section=versions&entry='+entry}>{label} ›</a>:
    <button className="kin-joint" onClick={()=>go(child,true)}>{label} ›</button>}
   {person(child)}
  </div>;
 };
 const which=extra==null?name(model.guestAncestor||model.homes[0]):language==='be'?'вы':language==='uk'?'ви':language==='ru'?'вы':language==='pl'?'Ty':language==='sv'?'du':'you';
 const weakJoint=weak?`${name(weak.parent)} → ${name(weak.child)} · ${Number((weak.edge.weight!*100).toFixed(2))}%`:'';
 return <section className="page guest-kin">
  <h1>{w.title}</h1>
  <div className="kin-lead">
   {unsure&&<small>{language==='ru'&&!term?'Предполагаемое родство':w.maybe}</small>}
   {term&&<strong>{name(rep)} — {prefix}{term} {relation}</strong>}
   <span>{w.steps} · {which} — {n1} · {name(rep)} — {n2}</span>
  </div>
  <div className="kin-root"><small>{w.shared}</small>{person(top)}</div>
  <div className="kin-paths">
   <h2>{w.guest}</h2><h2>{w.family}</h2>
   {Array.from({length:Math.max(guest.steps.length+(extra?1:0),family.steps.length)},(_,i)=>[
    guest.steps[i]?row(guest.steps[i]):i===guest.steps.length&&extra?<div className="kin-extra" key="extra">{w.you} <b>{generation(extra,language)}</b></div>:<div key={'l'+i}/>,
    family.steps[i]?row(family.steps[i]):<div key={'r'+i}/>
   ])}
  </div>
  {weakJoint&&<aside>{w.weak}<strong>{weakJoint}</strong>
   <Feedback language={language} finding={weakJoint} label={w.help}/></aside>}
  <a className="kin-tree" href="#view=tree">{labels.tree} →</a>
 </section>;
}
