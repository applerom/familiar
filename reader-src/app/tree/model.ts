import {locales} from '../languages';
import {inLanguage} from '../reader-profile';
import {portraitOf,type Portrait} from './portrait';
import type {Picture} from '../feed';
import {termPhrase,kinshipLexicon,kinshipTerm} from './kinship';
import {growth,growthIndex} from './growth';
import type {Confirmation} from './confirmation';
export type Row=Record<string,any>;
export type Info={hidden?:boolean;portrait?:Portrait;pictureQuestion?:Row;connector?:boolean;knot?:boolean;connectorNote?:string;connectorBasis?:Row;growth:ReturnType<typeof growth>;confirmation?:Confirmation;id:string;name:string;short:string;treeName:string;givenName?:string;clanSurname?:string;clan?:string;alt:string;note:string;fullName:string;providedName?:string;maidenSurname?:string;maidenShown:string;readerName?:{birth:string;marriages:Record<string,string>};unknownSurname:boolean;isWoman:boolean;placeholder:boolean;unnamed?:boolean;story:boolean;surnameKey:string;birth?:number;death?:number;birthUnclear?:boolean;deathUnclear?:boolean;marriedThrough?:number;referenceYear?:number;referenceBaptism?:boolean;referenceText?:string;living?:boolean;approx:boolean;guess?:BirthGuess;sex:'m'|'f'|'';place:string;life:string;placeRole:string;birthText:string;deathText:string;birthKind:string;deathKind:string;dateReference:Row};
export type TileDates={birth:string;death:string;possible:boolean};
/** An orientation year the engine gives a person nobody recorded a birth for (setting tree.first_child_age); never a fact. */
export type BirthGuess={year:number;exact:number;relation:'child'|'parent'|'spouse'|'sibling';anchors:{id:string;year:number;guessed:boolean;age:number;offset:number}[];told?:{year:number;kind:'military'|'marriage'|'baptism'|'event';latest:number;before:number}};
export type Kin={home:string;homeId:string;kind:'ancestor'|'spouse'|'child';n:number;g:'m'|'f'|'';sure:boolean};
export type Relation={kind:'self'|'spouse'|'ancestor'|'descendant'|'collateral';n1:number;n2:number;g:'m'|'f'|'';branchG?:'m'|'f'|'';collateralG?:'m'|'f'|'';cousinG?:'m'|'f'|'';sure:boolean;path?:string[];viewerG?:'m'|'f'|'';special?:string;spouseOf?:Relation;spouseG?:'m'|'f'|'';viaSpouse?:'m'|'f'|''};
/** A parent slot. `gap` > 0: the person's line leads to this ancestor through that many generations nobody has found
 *  yet (association possible_ancestor); `link` is the association, with its basis for "More". */
/** A second way up: `via` may be the parent instead of the drawn one (`between`: a child of the possible ancestor `above`
 *  in the generation the link may skip; `other`: another candidate with its own weight). */
export type Second={via:string;role:string;kind:'between'|'other';above?:string;weight?:number};
export type Slot={id:string;status:string;role:string;likelihood?:string;weight?:number;sources?:string[];gap?:number;link?:Row;weak?:boolean;alternative?:boolean;
 /** On the family's main line (`main_line` on the link): drawn as the main branch whatever its weight. */
 main?:boolean};
/** Below 0.3 a link is not drawn, except the leading origin of a person with nobody above: one weak branch from 0.1. */
export const WEAK_FLOOR=.1;
const PARENT_FLOOR=.3;
const belowParentFloor=(edge:{weight?:number})=>typeof edge.weight==='number'&&edge.weight<PARENT_FLOOR;
/** Associations that place an ancestor above a person: possible_parent (no missing generations) and possible_ancestor. */
const DESCENT=['possible_parent','possible_ancestor'];
/** Generations missing between a person and a possible ancestor: the recorded number, or within a recorded range
 *  the one the birth years suggest (about 30 years a generation), else the middle of the range. */
export function missingGenerations(link:Row,below?:number,above?:number){
 const lo=link.type==='possible_parent'?0:Math.max(0,Math.round(Number(link.missing)||0)),hi=Math.max(lo,Math.round(Number(link.missing_max)||lo));
 if(lo===hi)return lo;
 if(below!==undefined&&above!==undefined&&below>above)return Math.min(hi,Math.max(lo,Math.round((below-above)/30)-1));
 return Math.floor((lo+hi)/2);
}
/** Visitor confidence is independent of the research workflow status. */
type Connection={status?:string;likelihood?:string;weight?:number;alternative?:boolean};
export function connectionLevel(edge:Connection){
 const level=typeof edge.weight==='number'?belowParentFloor(edge)?3:edge.weight<.5?2:1
  :edge.status==='verified'||edge.status==='export'?1:edge.status==='hypothesis'&&edge.likelihood==='probable'?2:3;
 return edge.alternative&&level===1?2:level;
}
export const connectionStatus=(edge:Connection)=>connectionLevel(edge)===3?'hypothesis':connectionLevel(edge)===2?'probable':typeof edge.weight==='number'?'export':edge.status||'export';
const REJECTED=['rejected','disproved'];
const RANK:Record<string,number>={verified:0,export:1,conflict:2,hypothesis:3};
const rank=(s:string)=>RANK[s]??2;
/**
 * The four ancestor lines, one hue each: blue, rose, indigo, teal. Picked so the four stay apart for protan, deutan and
 * tritan vision (simulated, min ΔE ≥ 10) and away from the colours that already mean something here: sage = no line,
 * green = checkmark, amber = "you are here", red = "сведения расходятся". Light theme only (the app has no dark theme).
 */
export const BRANCH_COLORS=['#3d6db5','#b0457e','#4a3f94','#2a8794'];
/** The same hues mixed 60/40 with the paper: blood kin of one line who are not direct ancestors (brothers, sisters, their descendants). */
export const BRANCH_TINTS=['#87a3ca','#cc8ba9','#8f87b6','#7cb2b6'];
export const NEUTRAL='#9fb09c',PRIVATE_DOT='#70767b';
export type Tone={line:number;kin:boolean;color:string};
/** An imported tag, or a research event of that kind that is not a version. */
const isEvent=(e:Row,tag:string,kind:string)=>e.tag===tag||(e.type===kind&&![...REJECTED,'hypothesis'].includes(e.status));
const dateCandidate = (e: Row) => [e.status,e.confidence,e.testimony].some(claim =>
 ['candidate','possible','probable','hypothesis'].includes(claim));
const visibleSource=(source?:Row)=>Object.entries(source||{}).some(([key,value])=>
 !['id','kind','_research_trace'].includes(key)&&!!value);
function recordedDateEvent(events:Row[], sources:Record<string,Row>, tags:string[], kind:string, roles:string[]) {
 const suitable = events.filter(event => {
  if ((!tags.includes(event.tag) && event.type !== kind) || !year(event.date)
      || (event.role && !roles.includes(event.role))
      || /^(EST|CAL|estimated|calculated)\b/i.test(event.date.trim())
      || [event.status,event.confidence,event.testimony].some(claim =>
       [...REJECTED,'declined','conflict','unknown','estimated','inferred','hearsay','draft','unverified','proposed'].includes(claim))
      || event.derived || event.identity || event.amendment || event.inferred || event.estimated || event.guess) return false;
  const refs = event.provenance?.length ? event.provenance : event.sources || [];
  return (!dateCandidate(event) || refs.length > 0) && refs.every((id:string)=>visibleSource(sources[id]));
 });
 return suitable.find(event => !dateCandidate(event)) || suitable[0];
}
const DATE_START=/^(?:(около|about|circa|około|cirka|≈|~)\s*)?(?:(?:\d{1,2}(?:\/\d{1,2})?[./-]\d{1,2}[./-]|\d{1,2}(?:\/\d{1,2})?\s+\p{L}{3,12}\s+))?([12]\d{3})(?:-\d{2}-\d{2})?(?!\d|\s*[-–—/]\s*\d)/iu;
const EVENT_HEAD={
 birth:/^(?:рождение(?: и (?:родители|смерть))?|birth|urodzenie|födelse)(?=\s*[·:–—(\d]|$)/iu,
 baptism:/^(?:крещение|baptism|chrzest|dop)(?=\s*[·:–—(\d]|$)/iu,
};
const EVENT_VERB=/(?:^|[\s:])(?<verb>родил(?:ся|ась)|was born|urodził(?:a)? się|föddes|крещ[её]н(?:а)?|was bapti[sz]ed|ochrzczon[ay]|döptes)\s+(?:(?:в|in|w|år)\s+)?/giu;
const BIRTH_VERB=/^(?:родил|was born|urodził|föddes)/iu;
const firstWord=(name:string)=>name.toLocaleLowerCase().trim().match(/^\p{L}+/u)?.[0];
/** Older cards state some dates in attributed facts. Read a date at the head of
 *  a birth/baptism fact, or next to its verb in the card subject's own statement. */
function datesFromFacts(person:Row,sources:Record<string,Row>){
 const given=new Set([person.name,person.namePresentation?.display,...Object.values(person.namePresentation?.givenByLanguage||{}),
  ...(person.names||[]).flatMap((n:Row)=>[n.given,n.display])].filter((n):n is string=>typeof n==='string').map(firstWord));
 const dates={birth:new Set<string>(),baptism:new Set<string>()};
 const take=(kind:keyof typeof dates,value:string)=>{
  const found=DATE_START.exec(value.trim());
  if(found)dates[kind].add((found[1]?'ABT ':'')+found[2]);
 };
 for(const fact of person.originalFacts||person.facts||[]){
  if(!['verified','export'].includes(fact.status)||fact.derived||fact.detailOnly||dateCandidate(fact)
     ||typeof fact.weight==='number'&&fact.weight<.5||!fact.sources?.some((sid:string)=>visibleSource(sources[sid])))continue;
  const title=translated(fact.label,''),body=translated(fact.text,'');
  const startsWithDate=(kind:keyof typeof dates)=>fact.eventType===kind||EVENT_HEAD[kind].test(title);
  for(const kind of ['birth','baptism'] as const)if(startsWithDate(kind))take(kind,body);
  if(fact.eventType&&!['birth','baptism'].includes(fact.eventType))continue;
  // Limit prose to its opening statement, before later people or dates enter it.
  const opening=body.split(/[.!?]\s/,1)[0];
  for(const match of opening.matchAll(EVENT_VERB)){
   const prefix=opening.slice(0,match.index).split(/[:;]/).map(part=>part.trim()).filter(Boolean).at(-1)||'';
   const first=firstWord(prefix);
   const kind=BIRTH_VERB.test(match.groups!.verb)?'birth':'baptism';
   const sameDate=kind==='baptism'&&startsWithDate('baptism')&&/^родил(?:ся|ась)\s+\d{1,2},$/iu.test(prefix);
   if(prefix&&!sameDate&&!(first&&given.has(first)&&!/[’']s\b|\b(?:son|daughter|child)\s+of\b/i.test(prefix)))continue;
   take(kind,opening.slice(match.index+match[0].length));
  }
 }
 return {
  birth:dates.birth.size===1?[...dates.birth][0]:undefined,
  baptism:dates.baptism.size===1?[...dates.baptism][0]:undefined,
 };
}
function year(date:string){const m=/\b(\d{4})\b/.exec(date||'');return m?+m[1]:undefined}
// A compact label can lose a decade, a range or a bound. Do not turn its first
// four digits into a birthday or the last year of a life.
const singleYear=/^(?:\d{4}(?:-\d\d(?:-\d\d)?)?|(?:\d{1,2} )?(?:JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC) \d{4})$/i;
function splitName(name:string){const i=name.indexOf(' · ');return i<0?{main:name,note:''}:{main:name.slice(0,i),note:name.slice(i+3)}}
const COUNTRIES=new Set(['беларусь','белоруссия','belarus','białoruś','польша','polska','poland','россия','russia','российская империя','russian empire','литва','lithuania','lietuva','ссср','ussr','usa','сша','united states','united states of america','germany','германия','deutschland']);
export function shortPlace(place:string){const parts=(place||'').split(/[,;]/).map(p=>p.trim()).filter(p=>p&&!COUNTRIES.has(p.toLocaleLowerCase().replace(/\.$/,''))).map(p=>p.replace(/\s+(Польша|Polska|Poland|Беларусь|Belarus)$/i,''));return (parts.find(p=>!/(область|обл\.|район|р-н|губерния|powiat|województwo)/i.test(p))||parts[0]||'').replace(/\s*\(.*$/,'').trim()}
const APPROX_DATE=/^(ABT\b|EST\b|CAL\b|≈|~|about\b|circa\b|ca\.|около|примерно|прибл\.?|ok\.|około|cirka)/i;
/** A date written as a span of years: "1941–1945", "1941-1945", "1941/45", "BET 1941 AND 1945", "FROM 1941 TO 1945", "между 1941 и 1945".
 *  Its first year is never shown alone as the date: a death "in the war years" is not a death in 1941. */
const SPAN_WORDS=/\b(?:BET|FROM|between|from|mellan|från)\s+(\d{4})\s+(?:AND|TO|and|to|och|till)\s+(\d{4})\b|(?:^|\s)(?:между|с|от|między|od)\s+(\d{4})\s+(?:и|по|до|a|do)\s+(\d{4})(?=$|[\s,.;·)])/iu;
const SPAN_MARKS=/\b(\d{4})(?:\s*[–—/]\s*(\d{4}|\d{2})|(?:-|\s+-\s+)(\d{4}))\b(?![-./]\d)/;
export function yearSpan(date:string):[number,number]|undefined{
 const q=date||'';const w=SPAN_WORDS.exec(q);const m=w?null:SPAN_MARKS.exec(q);
 const from=w?+(w[1]||w[3]):m?+m[1]:NaN;const to=w?(w[2]||w[4]):m?(m[2]||m[3]||''):'';
 if(!from||!to)return undefined;const end=to.length===2?Math.floor(from/100)*100+Number(to):Number(to);
 return end>from&&end-from<100?[from,end]:undefined;
}
/** "1941/45" in a life line, where the dash already joins birth and death. */
const spanText=([a,b]:[number,number])=>`${a}/${Math.floor(a/100)===Math.floor(b/100)?String(b).slice(2):b}`;
/** Birth and death joined by a dash; spaced when a side is itself a span ("≈1925 – 1941/45"). */
const lifeSpan=(b:string,d:string)=>/\//.test(b+d)?`${b||'…'} – ${d||'…'}`:`${b||'…'}–${d||'…'}`;
export function compactDate(date:string){const y=year(date);if(y===undefined)return '';const q=(date||'').trim();const span=yearSpan(q);if(span)return spanText(span);return APPROX_DATE.test(q)?'≈'+y:/^(BEF|до)/i.test(q)?'BEF '+y:/^(AFT|после)/i.test(q)?'AFT '+y:String(y)}
export const translated=(value:any,lang:string)=>inLanguage(value,lang);
function referenceLabel(person:Info,labels:Row){
 if(person.birth||!person.referenceYear)return '';
 if(person.referenceBaptism)return [labels.placeRoles?.baptism?.replace(/:$/,''),person.referenceText||person.referenceYear].filter(Boolean).join(' ');
 if(person.death)return '';
 return [person.referenceYear,labels.docMention].filter(Boolean).join(' · ');
}
export function lifeLabel(p:Info,labels:Row,lang:string){
 const b=humanText(p.birthText,lang),d=humanText(p.deathText,lang),reference=b?'':referenceLabel(p,labels);
 if(reference)return d?lifeSpan(reference,d):reference;
 if(b&&!d)return b; // a lone year is the birth year: no label, for the living and the dead alike
 return b||d?lifeSpan(b,d):translated(p.dateReference,lang);
}
const approximateDate=(date:string)=>{const text=compactDate(date);return text&&!text.startsWith('≈')?'≈'+text:text};
export function placeLabel(p:Info,labels:Row){return p.place?(p.placeRole&&p.placeRole!=='birth'?(labels.placeRoles?.[p.placeRole]||labels.placeRoles?.record)+' ':'')+p.place:''}
export function lifeFactText(text:string,lang:string){const parts=(text||'').split(' · ');return humanText(parts.map((p,i)=>i>0?p.split(',').map(x=>x.trim()).filter(x=>!COUNTRIES.has(x.toLocaleLowerCase().replace(/\.$/,''))).join(', '):p).filter(p=>p&&p!=='…').join(' · '),lang)}
const MAYBE:Record<string,string>={be:kinshipLexicon('be')!.maybe,uk:kinshipLexicon('uk')!.maybe,ru:kinshipLexicon('ru')!.maybe,pl:kinshipLexicon('pl')!.maybe,en:kinshipLexicon('en')!.maybe,sv:'möjligen '};
/** The family surname a person is grouped under: a woman's own maiden surname when known, otherwise the surname shown. */
const cleanSurname=(s:string)=>String(s||'').replace(/\s*[(\[].*$/,'').replace(/\?/g,'').trim();
// The tile tells the card's name without the remarks an old import kept in brackets. A written surname the card
// no longer carries stays on the tile only as the known maiden name or as the clan's adopted spelling.
function tileName(tree:string,short:string,maiden:string,clan:boolean){const t=String(tree||'').replace(/\s*\([^)]*\)/g,'').replace(/\?/g,'').replace(/\s+/g,' ').trim();if(!t||clan)return t;
 const last=t.split(' ').pop()!.toLocaleLowerCase();return short.toLocaleLowerCase().includes(last)||cleanSurname(maiden).toLocaleLowerCase()===last?t:short}
const SURNAME=/^\p{Lu}[\p{L}'’-]+$/u;// a real surname, not a note such as "записано" or "[предварительное]"
/** Regular gendered endings by the script a surname is written in (the engine's surnames.GENDER_PAIRS):
 *  Корнеева and Корнеев, Korniejewa and Korniejew are one family. Invariant surnames stay intact. */
const GENDER_PAIRS:[string,string][][]=[[['ский','ская'],['цкий','цкая'],['ской','ская'],['цкой','цкая'],['ов','ова'],['ев','ева'],['ёв','ёва'],['ин','ина'],['ын','ына'],['ый','ая']],[['ski','ska'],['cki','cka'],['dzki','dzka'],['ow','owa'],['ew','ewa'],['in','ina'],['yn','yna']]];
export function genderForm(s:string,sex:'m'|'f'){for(const [m,f] of GENDER_PAIRS[/[Ѐ-ӿ]/.test(s)?0:1]){if(sex==='f'&&s.endsWith(m))return s.slice(0,-m.length)+f;if(sex==='m'&&s.endsWith(f))return s.slice(0,-f.length)+m}return s}
/** One key for a clan's male, female and Polish maiden (-ówna) forms of one spelling. */
export function clanKey(s:string){const k=genderForm(s.toLocaleLowerCase().trim(),'m');const m=k.match(/^(.{3,})(ówna|owna|увна)$/);return m?m[1]:k}
// A person whose written names carry no surname at all (only a patronymic, or "z Kowalów") belongs to no family group.
const noSurname=(p:Row)=>(p.names||[]).length>0&&!(p.names as Row[]).some(n=>SURNAME.test(cleanSurname(n.surname||'')));
function surnameKey(np:Row,short:string){if(np.maidenSurname){const s=cleanSurname(np.maidenSurname);return SURNAME.test(s)?s:''}if(np.surnameUnknown||(np.isWoman&&np.isWife&&!np.maidenSurname))return '';const parts=short.split(' ').filter(x=>/\p{L}/u.test(x));const s=parts.length>1?parts[parts.length-1]:'';return SURNAME.test(s)?s:''}
/** A relation word joined with a home person's name in the right order for the language. */
/** An ancestor line is named by its surname, not by the reader. */
/** «Род …» in Russian takes the family in the genitive plural: Корнеев → Корнеевых (the invented demo family).
 *  Latin-script surnames retain their literal spelling. */
export function clanGenitive(s:string){if(!/^[А-ЯЁ][а-яё-]+$/.test(s))return s;
 if(/(ский|цкий|ской|цкой|ская|цкая)$/.test(s))return s.replace(/(ий|ой|ая)$/,'их');
 if(/(ов|ев|ёв|ин|ын)$/.test(s))return s+'ых';if(/(ова|ева|ёва|ина|ына)$/.test(s))return s.slice(0,-1)+'ых';
 if(/(ич|ш|ж|щ|ч)$/.test(s))return s+'ей';return s}
function familyGenitive(s:string,lang:string){
 if(lang==='ru')return clanGenitive(s);
 if(lang==='pl')return clanGenitivePl(s);
 if(lang==='be')return s.replace(/([сц]к)(і|ая)$/,'$1іх').replace(/(оў|аў|еў|ёў|ін|ын)$/,m=>m.replace(/ў$/,'в')+'ых').replace(/(ов|ав|ев|ёв|ін|ын)а$/,'$1ых');
 if(lang==='uk')return s.replace(/([сц]ьк)(ий|а)$/,'$1их').replace(/(ов|ев|єв|ін|ин)а?$/,'$1их');
 return s;
}
export function lineHeading(surname:string,labels:Row){return String(labels.lineOf||'{s}').replace('{s}',familyGenitive(surname,labels.languageCode))}
export function lineTitle(l:{id:string},model:Model,labels:Row){const i=model.info[l.id];return lineHeading(i?.surnameKey||i?.short?.split(' ').pop()||'',labels)}
/** «Ród …» in Polish takes the family in the genitive plural: Korniejew → Korniejewów, Wrona → Wronów. */
export function clanGenitivePl(s:string){if(!/^\p{Lu}[\p{Ll}-]+$/u.test(s))return s;
 if(/(ski|cki|dzki)$/.test(s))return s.slice(0,-1)+'ich';if(/(ska|cka|dzka)$/.test(s))return s.slice(0,-1)+'ich';
 if(/(owa|ewa|ina|yna)$/.test(s))return s.slice(0,-1)+'ów';if(/a$/.test(s))return s.slice(0,-1)+'ów';
 if(/(ow|ew|in|yn|icz|ycz|ko|j|k|n|r|t|ł|z|c|sz|cz|rz)$/.test(s))return s.replace(/o$/,'')+'ów';return s}
// English and Swedish mark the possessor on the name itself: Amaro's wife, Amaros fru.
// A Russian given name in the genitive: жена Андрея, дочь Марии, сын Игоря.
const nameGenitive=(s:string)=>!/^[А-ЯЁ][а-яё]+$/.test(s)?s:/ия$/.test(s)?s.slice(0,-1)+'и':/[гкхжчшщ]а$/.test(s)?s.slice(0,-1)+'и':/а$/.test(s)?s.slice(0,-1)+'ы':
 /я$/.test(s)?s.slice(0,-1)+'и':/вь$/.test(s)?s.slice(0,-1)+'и':/[йь]$/.test(s)?s.slice(0,-1)+'я':/[бвгджзклмнпрстфхцчшщ]$/.test(s)?s+'а':s;
function givenGenitive(name:string,lang:'be'|'uk'){
 const irregular:Record<string,string>=lang==='be'?{Павел:'Паўла',Пётр:'Пятра',Леў:'Льва',Ігар:'Ігара',Любоў:'Любові'}:{Павло:'Павла',Петро:'Петра',Лев:'Лева',Ігор:'Ігоря',Любов:'Любові'};
 if(irregular[name])return irregular[name];
 if(!/^[А-ЯЁІЇЄҐЎ][а-яёіїєґў’']+$/.test(name))return name;
 if(lang==='uk'){
  if(/[іяє]я$/.test(name))return name.slice(0,-1)+'ї';
  if(/[ао]$/.test(name))return name.slice(0,-1)+(name.endsWith('о')?'а':'и');
 }else if(/а$/.test(name))return name.slice(0,-1)+(/[гкх]а$/.test(name)?'і':'ы');
 if(/я$/.test(name))return name.slice(0,-1)+'і';
 if(/[йь]$/.test(name))return name.slice(0,-1)+'я';
 return /[бвгґджзклмнпрстфхцчшщ]$/.test(name)?name+'а':name;
}
const possessive=(home:string,lang:string)=>lang==='be'||lang==='uk'?givenGenitive(home,lang):lang==='en'?home+(/s$/i.test(home)?"'":"'s"):lang==='sv'?home+(/[sxz]$/i.test(home)?'':'s'):lang==='ru'?nameGenitive(home):home;
export function withHome(word:string,home:string,labels:Row){const gen=labels.homeGenitive?.[home]||possessive(home,labels.languageCode);return labels.genitiveFirst?`${gen} ${word}`:`${word} ${gen}`}
/** Genitive of a relation word: "прадеда", "бабушки", "двоюродного брата"; Polish from a table, English with 's. */
export function genitive(word:string,lang:string){return genitive0(word,lang)}
function genitive0(word:string,lang:string){
 if(lang==='en')return word+"'s";
 if(lang==='sv')return /[sxz]$/.test(word)?word:word+'s';
 if(lang==='be'||lang==='uk')return kinshipLexicon(lang)!.genitive[word]||word;
 return word.split(' ').map(w=>{
  if(lang==='pl'){for(const [k,v] of Object.entries(kinshipLexicon('pl')!.genitive))if(w.endsWith(k))return w.slice(0,-k.length)+v;return w}
  for(const [k,v] of Object.entries(kinshipLexicon('ru')!.genitive))if(w.endsWith(k))return w.slice(0,-k.length)+v;
  if(/ый$/.test(w))return w.slice(0,-2)+'ого';if(/ий$/.test(w))return w.slice(0,-2)+'его';if(/ая$/.test(w))return w.slice(0,-2)+'ой';
  if(/[кгхжшчщ]а$/.test(w))return w.slice(0,-1)+'и';if(/а$/.test(w))return w.slice(0,-1)+'ы';if(/я$/.test(w))return w.slice(0,-1)+'и';if(/ь$/.test(w))return w.slice(0,-1)+'я';return w+'а'}).join(' ');
}
/** "ваш прадед" / "жена вашего дедушки" / "your wife's mother": a relation to the viewer as words. */
export function relationPhrase(r:Relation,labels:Row,lang0:string){
 const precise=termPhrase(r,lang0);if(precise)return precise;
 return describeRelation(r,labels,lang0);
}
/**
 * An in-law in the family's own words, from the pack's table: the word for the blood relative and whose they are,
 * "дедушка жены", "жена двоюродного брата", "wife's grandfather". Undefined when the table has no word for the blood part.
 */
export function inLawWords(r:Relation,lang:string):{text:string;base:ReturnType<typeof kinshipTerm>}|undefined{
 const lexicon=kinshipLexicon(lang);if(!lexicon||r.special)return;
 const R=lexicon.labels?.rel;if(!R)return;const gi=(g:string)=>g==='f'?1:0;
 if(r.viaSpouse!==undefined){
  if(!r.viaSpouse)return;
  const base=kinshipTerm({...r,viaSpouse:undefined,viewerG:r.viaSpouse},lang);if(!base)return;
  const whose=R.spouseGen[gi(r.viaSpouse)];
  return {base,text:(r.sure?'':lexicon.maybe)+(lang==='en'?`${whose}'s ${base.word}`:`${base.word} ${whose}`)};
 }
 if(!r.spouseOf||!r.g)return;
 const base=kinshipTerm(r.spouseOf,lang);if(!base)return;
 if((lang==='be'||lang==='uk')&&!lexicon.genitive[base.word])return;
 const spouse=R.spouse[gi(r.g)];
 return {base,text:(r.sure?'':lexicon.maybe)+(lang==='en'?`${base.word}'s ${spouse}`:`${spouse} ${genitive0(base.word,lang)}`)};
}
/** Descriptive fallback for a language or relationship missing from the pack. */
export function describeRelation(r:Relation,labels:Row,lang0:string,plain=false){
 const lexicon=kinshipLexicon(lang0);
 if(lexicon){
  const inLaw=plain?undefined:inLawWords(r,lang0);if(inLaw)return inLaw.text;
  const source=r.spouseOf||r,key=source.kind==='self'?'self':source.kind==='spouse'?'spouse':source.kind==='ancestor'?'ancestor':source.kind==='descendant'?'descendant':'collateral';
  let relative=substitute(lexicon.fallback[key],{n:source.kind==='ancestor'?source.n1:source.n2,n1:source.n1,n2:source.n2});
  if(lang0==='en')relative=relative.replace(/\b1 generations\b/g,'1 generation');
  const text=r.special?(lexicon.fallback[r.special]||lexicon.fallback[r.special.startsWith('step')?'step':'spiritual']):r.spouseOf?substitute(lexicon.fallback.spouseOf,{relative}):r.viaSpouse!==undefined?substitute(lexicon.fallback.viaSpouse,{relative}):relative;
  return (r.sure?'':lexicon.maybe)+text;
 }
 const lang=lang0==='sv'?'en':lang0,sv=lang0==='sv';const relWord=(n:number,g:'m'|'f'|'',_l:string)=>relWord0(n,g,lang0);const genitive=(w:string,_l:string)=>genitive0(w,lang0);const cousinWord=(n:number,g:'m'|'f'|'',_l:string)=>cousinWord0(n,g,lang0);
 const R=labels.rel;const gi=(g:string)=>g==='f'?1:0;
 const spouse=(g:string):string=>g?R.spouse[gi(g)]:labels.neutralSpouse;
 const base=(x:Relation):string=>{
  if(x.kind==='spouse')return spouse(x.g);
  if(x.kind==='ancestor')return relWord(x.n1,x.g,lang);
  if(x.kind==='descendant')return x.n2===1?R.child[gi(x.g)]:x.n2===2?R.grandchild[gi(x.g)]:R.great.repeat(x.n2-2)+R.grandchild[gi(x.g)];
  const key=({'1,1':'sibling','2,1':'uncle','1,2':'nephew','2,2':'cousin','3,1':'greatUncle','1,3':'grandNephew','3,2':'cousinUncle','2,3':'cousinNephew','3,3':'secondCousin'} as Record<string,string>)[`${x.n1},${x.n2}`]||'distant';
  return R[key][gi(x.g)]};
 const explain=(key:string,n=0):string=>{const E=labels.relExplain||{};if(key==='cousinN')return n?String(E.cousinN||'').replace('{a}',relWord(n,'m',lang)):'';return E[key]||''};
 const withExplain=(w:string,e:string)=>e?`${w} (${e})`:w;
 let text:string;
 if(r.kind==='self')text=R.self;
 else if(r.spouseOf){const w=base(r.spouseOf),g=r.spouseOf.g;text=lang==='en'?`${R.your[0]} ${genitive(w,lang)} ${spouse(r.g)}`:`${spouse(r.g)} ${R.yourGen[gi(g)]} ${genitive(w,lang)}`}
 else if(r.viaSpouse!==undefined){const w=base(r);text=lang==='en'?`${R.your[0]} ${genitive(spouse(r.viaSpouse),lang)} ${w}`:`${w} ${R.yourGen[gi(r.viaSpouse)]} ${R.spouseGen[gi(r.viaSpouse)]}`}
 else if(r.kind==='collateral'&&r.n1===r.n2&&r.n1>=4){const w=cousinWord(r.n1,r.g,lang);text=`${R.your[gi(r.g)]} ${withExplain(w,explain('cousinN',r.n1))}`}
 else if(r.kind==='collateral'&&r.n1!==r.n2&&(r.n1>=3||r.n2>=3)&&!sv&&(lang==='ru'||lang==='en')){text=`${R.your[gi(r.g)]} ${collateralWord(r.n1,r.n2,r.g,lang,r.cousinG)}`}
 else if(r.kind==='collateral'&&(r.n1>3||r.n2>3)){
  // Describe the known generation instead of losing it as "distant relative".
  const owner=r.n1===1?R.sibling[gi(r.collateralG||'m')]:relWord(r.n1-1,r.branchG||'m',lang);
  const sibling=R.sibling[gi(r.n2===1?r.g:r.collateralG||'m')];
  const of=(word:string,whose:string,g:string)=>lang==='en'?`${R.your[0]} ${genitive(whose,lang)} ${word}`:`${word} ${R.yourGen[gi(g)]} ${genitive(whose,lang)}`;
  if(r.n1===1)text=of(base({...r,kind:'descendant',n2:r.n2-1}),owner,r.collateralG||'m');
  else if(r.n2===1)text=of(sibling,owner,r.branchG||'m');
  else{
   const descendant=base({...r,kind:'descendant',n2:r.n2-1});
   const ancestry=of(sibling,owner,r.branchG||'m');
   text=lang==='en'?`${descendant} of ${ancestry}`:`${descendant} ${of(genitive(sibling,lang),owner,r.branchG||'m')}`;
  }
 }
 else{const w=base(r);const key=r.kind==='collateral'?({'3,1':'greatUncle','1,3':'grandNephew','3,2':'cousinUncle','2,3':'cousinNephew','3,3':'secondCousin'} as Record<string,string>)[`${r.n1},${r.n2}`]||'':'';text=`${R.your[gi(r.g)]} ${withExplain(w,key==='secondCousin'?explain('cousinN',3):explain(key))}`}
 return (r.sure?'':(MAYBE[lang0]||MAYBE.ru))+text;
}
/** One kinship entry as words. */
export function kinPhrase(k:Kin,labels:Row,lang:string){
 const word=k.kind==='ancestor'?relWord(k.n,k.g,lang):k.kind==='spouse'?(k.g==='f'?labels.wifeOf:k.g==='m'?labels.husbandOf:labels.neutralSpouse):(k.g==='f'?labels.daughterOf:k.g==='m'?labels.sonOf:labels.childOf);
 const gen=labels.homeGenitive?.[k.home]||possessive(k.home,lang);
 const text=labels.genitiveFirst?`${gen} ${word}`:`${word} ${gen}`;
 return (k.sure?'':(MAYBE[lang]||MAYBE.ru))+text;
}
/** Pack table first, then a neutral generation description. No guessed gender. */
// A counted generation agrees with its number: 1 поколение, 3 поколения, 5 поколений; 1 generation; 2 pokolenia.
const few=(n:number)=>n%10>=2&&n%10<=4&&(n%100<12||n%100>14);
const agree=(text:string)=>text
 .replace(/(\d+) (пакаленняў|поколінь)/g,(_,n,w)=>n+' '+(w==='поколінь'?(+n%10===1&&+n%100!==11||few(+n)?'покоління':w):+n%10===1&&+n%100!==11?'пакаленне':few(+n)?'пакаленні':w))
 .replace(/(\d+) поколений/g,(_,n)=>`${n} ${+n%10===1&&+n%100!==11?'поколение':few(+n)?'поколения':'поколений'}`)
 .replace(/(\d+) pokole(?:ń|nia|nie)(?![a-ząćęłńóśźż])/g,(_,n)=>`${n} ${+n===1?'pokolenie':few(+n)?'pokolenia':'pokoleń'}`)
 .replace(/(^|[^0-9])1 (generation)(s|er)(?![a-z])/g,'$11 $2');
const substitute=(text:string,values:Record<string,string|number>)=>agree(text.replace(/\{(\w+)\}/g,(_,key)=>String(values[key]??'')));
function collateralWord(n1:number,n2:number,g:'m'|'f'|'',lang:string,_cousinG:'m'|'f'|''='m'){
 const r:Relation={kind:'collateral',n1,n2,g,sure:true};const t=kinshipTerm(r,lang);
 const pack=kinshipLexicon(lang);return t?`${t.word} (${t.explanation})`:substitute(pack?.fallback.collateral||'',{n1,n2});
}
const cousinWord0=cousinWord;
function cousinWord(n:number,g:'m'|'f'|'',lang:string){
 if(lang==='sv')return ['','','kusin','tremänning','fyrmänning','femmänning','sexmänning','sjumänning'][n]||`${n-1}:e kusin`;
 return kinshipTerm({kind:'collateral',n1:n,n2:n,g,sure:true},lang)?.word||substitute(kinshipLexicon(lang)?.fallback.cousin||'',{n});
}
const relWord0=relWord;
function relWord(n:number,g:'m'|'f'|'',lang:string){
 if(lang==='sv'){const pick=(m:string,f:string,x:string)=>g==='m'?m:g==='f'?f:x;
  if(n===1)return pick('far','mor','förälder');if(n===2)return pick('farfar eller morfar','farmor eller mormor','far- eller morförälder');if(n===3)return pick('farfars eller morfars far','farmors eller mormors mor','förälder till en far- eller morförälder');return `förfader, ${n} generationer bakåt`}
 return kinshipTerm({kind:'ancestor',n1:n,n2:0,g,sure:true},lang)?.word||substitute(kinshipLexicon(lang)?.fallback.ancestor||'',{n});
}
const MONTHS=['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'];
const WORDS:Record<string,{abt:string;bef:string;aft:string;from:string}>=locales('model.WORDS',{ru:{abt:'≈',bef:'до',aft:'после',from:'с'},pl:{abt:'≈',bef:'przed',aft:'po',from:'od'},en:{abt:'≈',bef:'before',aft:'after',from:'from'},sv:{abt:'≈',bef:'före',aft:'efter',from:'från'}});
/** Turns raw GEDCOM-style text ("20 JUN 1974", "ABT 1951", "@F500014@") into plain words. */
export function humanText(text:string,lang:string){
 const w=WORDS[lang]||WORDS.ru;const fmt=(o:Intl.DateTimeFormatOptions,d:Date)=>new Intl.DateTimeFormat(lang,{...o,timeZone:'UTC'}).format(d);
 return (text||'')
  .replace(/\s*[·,]?\s*@[A-Z]\d+@/g,'')
  .replace(/\b(\d{4})-(\d{2})-(\d{2})\b/g,(s,y,mo,d)=>+mo>=1&&+mo<=12&&+d>=1&&+d<=31?fmt({day:'numeric',month:'long',year:'numeric'},new Date(Date.UTC(+y,+mo-1,+d))):s)
  .replace(/^Дата не указана\s*·\s*/,'')
  .replace(/\b(?:FROM|BET) (\d{4}) (?:TO|AND) (\d{4})\b/g,'$1–$2')
  .replace(/\b(\d{4})(?:\s*[–—]\s*|\s+-\s+)(\d{4})\b|\b(\d{4})-(\d{4})\b(?![-./]\d)/g,(_,a,b,c,d)=>`${a||c}–${b||d}`)
  .replace(/\b(?:about|circa|EST|CAL)\s+(?=\d)/gi,w.abt)
  .replace(/\b(after|before)\s+(?=\d{4}\b)/gi,(_,k)=>(k.toLowerCase()==='after'?w.aft:w.bef)+' ')
  .replace(/\b(ABT|BEF|AFT) /g,(_,k)=>(k==='ABT'?w.abt:k==='BEF'?w.bef+' ':w.aft+' ').replace('≈','≈'))
  .replace(/\b(\d{1,2}) ([A-Z]{3}) (\d{4})\b/g,(s,d,mo,y)=>MONTHS.includes(mo)?fmt({day:'numeric',month:'long',year:'numeric'},new Date(Date.UTC(+y,MONTHS.indexOf(mo),+d))):s)
  .replace(/\b([A-Z]{3}) (\d{4})\b/g,(s,mo,y)=>MONTHS.includes(mo)?fmt({month:'long',year:'numeric'},new Date(Date.UTC(+y,MONTHS.indexOf(mo),1))):s)
  .replace(/≈ /g,'≈').replace(/\s+·\s+·\s+/g,' · ').trim();
}
export type Model=ReturnType<typeof buildModel>;
/** A document's own spelling of a name: it lives in the card's "More" with its source, never on a tile. */
export const DOCUMENT_NAME_TYPES=['recorded','as-written','indexed'];
const missingNames = new Set(['имя не записано', 'imienia nie zapisano', 'name not recorded', 'namnet är inte antecknat', 'імя не запісана', 'ім’я не записано']);
export const isPerson = (info?: Info): info is Info => !!info && !info.placeholder && !info.knot;
/** A private card remains a place on the tree, never a search or list entry. */
export const isListed = (info?: Info): info is Info => isPerson(info) && !info.hidden;

const byName=new Intl.Collator('ru').compare;
function pruneLooseKnots(info: Record<string, Info>, data: Row) {
 const links = new Map<string, Set<string>>();
 const join = (a: string, b: string) => {
  if (a === b || !info[a] || !info[b]) return;
  for (const [from,to] of [[a,b],[b,a]]) links.set(from, (links.get(from) || new Set()).add(to));
 };
 for (const e of data.edges || []) if (!REJECTED.includes(e.status)) join(e.child, e.parent);
 for (const f of data.families || []) if (!REJECTED.includes(f.status)) join(f.husband, f.wife);
 for (const a of data.associations || []) {
  if (!REJECTED.includes(a.status) && (DESCENT.includes(a.type) || ['spouse','sibling'].includes(a.type))) join(a.from,a.to);
 }
 const pending = new Set(Object.keys(info).filter(id => info[id].knot));
 const loose = [...pending].filter(id => (links.get(id)?.size || 0) < 2);
 for (const id of loose) {
  if (!pending.delete(id)) continue;
  info[id].placeholder = true;
  for (const other of links.get(id) || []) {
   const neighbours = links.get(other)!;
   neighbours.delete(id);
   if (pending.has(other) && neighbours.size < 2) loose.push(other);
  }
  links.delete(id);
 }
 // An unnamed branch or couple belongs in the picture if it joins two named people.
 for (const id of pending) {
  const component = new Set([id]), named = new Set<string>();
  for (const node of component) {
   pending.delete(node);
   for (const other of links.get(node) || []) (info[other].knot ? component : named).add(other);
  }
  if (named.size < 2) for (const node of component) info[node].placeholder = true;
 }
}

/** The name in the reader's language, when the family has one for this person; otherwise the family's main name. */
const localName=(np:Row,lang:string)=>{const v=lang&&np.byLanguage?.[lang];return typeof v==='string'?v.replace(/\s+/g,' ').trim():''};
function nameInFamily(person:Info,spouse?:string){
 const form=person.readerName;
 if(!form)return {name:person.short,tree:person.treeName,maiden:person.maidenShown,other:[] as string[]};
 const surname=spouse?form.marriages[spouse]:'';
 const name=spouse?(surname?[person.givenName,surname].filter(Boolean).join(' '):form.birth||person.short):person.short;
 const maiden=person.maidenSurname&&(form.birth?name!==form.birth:!name.endsWith(person.maidenSurname))?person.maidenSurname:'';
 const other=[...new Set(Object.values(form.marriages))].filter(s=>s!==surname && (spouse||name!==[person.givenName,s].filter(Boolean).join(' ')));
 return {name,tree:name,maiden,other};
}
export function buildModel(data:Row,labels:Row={},pairs?:{id:string;link:Row}[]){
 const info:Record<string,Info>={};
 const index=growthIndex(data);
 const husbands=new Set<string>((data.families||[]).map((f:Row)=>f.husband));
 const wives=new Set<string>((data.families||[]).map((f:Row)=>f.wife));
 for(const [id,p] of Object.entries<Row>(data.people)){
  const hidden=!!data.clans&&!p.name;
  const {main,note}=splitName(p.name||'');const np={...p.namePresentation};const lang=labels.languageCode;const local=localName(np,lang);
  const clan=np.readerClan||p.surnameDisplay?.clan;
  const birthSurname=np.birthSurnameByLanguage?.[lang];
  const birthName=np.birthNameByLanguage?.[lang];
  const marriages=Object.fromEntries(Object.entries<Row>(np.marriedBySpouse||{}).flatMap(([spouse,forms])=>forms[lang]?[[spouse,String(forms[lang])]]:[]));
  // A cut may permit the maiden surname but withhold the full birth name.
  const readerName=birthName!==undefined||birthSurname?{birth:birthName||'',marriages}:undefined;
  const mainShort=String(np.display||main).replace(/\s*\([^)]*\)/g,'').replace(/\s+/g,' ').trim();
  if(local){np.display=local;np.full=local}
  const ownerLabel=typeof p.placeholder==='string'&&p.placeholder.trim()?p.placeholder:'';
  const connector=!!ownerLabel&&!(p.names||[]).some((n:Row)=>n.given?.trim());
  // Explicit display decisions win; otherwise use sex or the recorded family role.
  np.isWoman??=p.sex==='f'||p.sex==='F'||wives.has(id);
  const display=hidden?labels.hiddenPerson||'Private':ownerLabel||np.display||main||labels.unknownName||'Name not recorded';const full=ownerLabel||np.full||display;const ev:Row[]=p.events||[];const b=ev.find(e=>isEvent(e,'BIRT','birth')&&(e.date||e.place));const d=ev.find(e=>isEvent(e,'DEAT','death')&&e.date);
  const cp=p.birthYear?{birth:String(p.birthYear)}:p.estimatedYear?{birth:'≈'+p.estimatedYear}:p.cardPresentation||{};
  const sources=data.sources||{}, birthAllowed=cp.birthKind!=='withheld';
  const eventBirth=birthAllowed&&!cp.birth?.trim()?recordedDateEvent(ev,sources,['BIRT'],'birth',['child','son','daughter','infant']):undefined;
  const factDates=birthAllowed&&!cp.birth?.trim()&&(!eventBirth||dateCandidate(eventBirth))?datesFromFacts(p,sources):undefined;
  const provisional=cp.birthKind==='candidate'||!factDates?.birth&&!!eventBirth&&dateCandidate(eventBirth);
  const bd=birthAllowed?(cp.birth?.trim()||factDates?.birth||eventBirth?.date):undefined,dd=cp.deathKind==='withheld'?undefined:cp.death??d?.date;
  const birth=year(bd),death=year(dd),approx=provisional||APPROX_DATE.test((bd||'').trim())||/^(BEF|AFT|до|после)/i.test((bd||'').trim());
  const guess:BirthGuess|undefined=birth===undefined&&p.birthGuess?.year?p.birthGuess:undefined;
  const birthLabel=compactDate(bd);
  const birthText=provisional&&/^\d{4}$/.test(birthLabel)?'≈'+birthLabel:birthLabel,deathText=compactDate(dd);
  const life=deathText?lifeSpan(birthText,deathText):birthText;
  const alt=ownerLabel||readerName?'':[...main.matchAll(/\(([^)]*)\)/g)].map(m=>m[1].trim()).filter(Boolean).join(', ');
  const short=ownerLabel||display.replace(/\s*\([^)]*\)/g,'').replace(/\s+/g,' ').trim()||display;
  const hasName=(value: unknown)=>typeof value==='string'&&!!value.trim()&&!missingNames.has(value.trim().toLowerCase());
  const knot=!hidden&&!ownerLabel&&![main,np.display,np.full,...Object.values(np.byLanguage||{}),
   ...(p.names||[]).flatMap((n:Row)=>[n.display,n.given,n.patronymic,n.surname])].some(hasName);
  const placeholder=false;
  // the maiden surname is worth a line only when it differs from the surname already shown
  const maidenClean=readerName?birthSurname:cleanSurname(np.maidenSurname);
  const maidenShown=!ownerLabel&&maidenClean&&(readerName&&birthName?short!==birthName:!short.toLocaleLowerCase().endsWith(maidenClean.toLocaleLowerCase()))?maidenClean:'';
  const ownerSurname=cleanSurname(p.names?.find((n:Row)=>n.surname)?.surname||ownerLabel.split('(')[0]);
  const story=p.storied||(typeof p.story==='string'?p.story.trim():Object.values(p.story||{}).some(Boolean));
  const g=growth(data,id,connector,index);if(connector&&!g.documents.length&&!g.hasMedia){g.found=false;g.confirmed=[]}
  const surname=readerName?birthSurname:noSurname(p)&&!ownerLabel?'':(local&&main&&!np.surnameUnknown&&!(np.isWoman&&np.isWife&&!np.maidenSurname)&&surnameKey({},local.replace(/\s*\([^)]*\)/g,'')))||p.surnameDisplay?.form||(ownerLabel?(SURNAME.test(ownerSurname)?ownerSurname:''):main?surnameKey(np,mainShort||short):'');
  info[id]={hidden,connector,connectorNote:connector?ownerLabel:undefined,growth:g,confirmation:g.confirmed.length?{level:'document',basis:{},sources:g.confirmed}:p.confirmation,id,name:full,treeName:ownerLabel||(local?short:tileName(p.treeName,short,np.maidenSurname,!!p.surnameDisplay?.form))||short,clanSurname:clan?surname:undefined,clan,providedName:ownerLabel||undefined,story:!!story,fullName:full,maidenSurname:maidenClean||undefined,maidenShown,readerName,unknownSurname:readerName?!birthSurname:!!np.surnameUnknown,isWoman:!!np.isWoman,placeholder,surnameKey:surname||'',short,alt,living:p.living,note:ownerLabel?'':note,birth,death,approx,guess,sex:/^m$/i.test(p.sex||'')?'m':/^f$/i.test(p.sex||'')||np.isWoman?'f':husbands.has(id)?'m':'',place:shortPlace(cp.place??(b?.status==='hypothesis'?'':b?.place)),life,placeRole:cp.placeRole||'birth',birthText,deathText,birthKind:cp.birthKind||'source',deathKind:cp.deathKind||'source',dateReference:cp.dateReference||{}}
  info[id].birthUnclear=!!birth&&!singleYear.test(bd.trim().replace(APPROX_DATE,'').trim());
  info[id].deathUnclear=!!death&&(!singleYear.test(dd.trim())||!cp.death&&!!d&&
    (dateCandidate(d)||[...REJECTED,'conflict','unknown','estimated','inferred'].includes(d.status)||!!d.estimated||!!d.inferred));
  // The couple must have lived to their own wedding. Exclude witnesses, proposed
  // identities and undated unions, even when they are drawn as partners.
  if(birth&&!death&&!p.living&&cp.deathKind!=='withheld'&&!info[id].birthUnclear){
   for(const e of ev){
    if(e.status!=='verified'||(e.type!=='marriage'&&e.tag!=='MARR')||
       !singleYear.test(e.date||'')||dateCandidate(e)||!(e.provenance?.length||e.sources?.length))continue;
    if(!recordedDateEvent([e],sources,['MARR'],'marriage',['bride','groom','spouse','husband','wife']))continue;
    const when=year(e.date);
    if(when&&when>(info[id].marriedThrough??birth)&&when<=new Date().getFullYear())info[id].marriedThrough=when;
   }
  }
  info[id].knot=knot;
  const baptism=birthAllowed&&birth===undefined?recordedDateEvent(ev,sources,['BAPM','BAPTISM','CHR'],'baptism',
   ['child','baptized','baptised','subject','son','daughter','infant']):undefined;
  const baptismDate=baptism&&!dateCandidate(baptism)?baptism.date:factDates?.baptism||baptism?.date;
  const mention=ev.find(e=>(e.type==='floruit'||e.tag==='FLOR')&&![...REJECTED,'conflict','hypothesis'].includes(e.status)&&year(e.date));
  info[id].referenceYear=year(baptismDate||mention?.date);
  info[id].referenceBaptism=!!baptismDate;
  info[id].referenceText=baptismDate?(baptism&&baptismDate===baptism.date&&dateCandidate(baptism)?approximateDate(baptismDate):compactDate(baptismDate)):undefined;
  if(!knot&&!connector){
   info[id].portrait=portraitOf(p);
   // An unsigned photograph belongs to the investigation. It never enters the
   // portrait index that can name someone in another copy of the picture.
   const question=p.illustrations?.find((f:Row)=>f.role==='identity-question'&&f.family_only&&f.asset&&f.ours?.kind==='ours-drawing'&&f.ours.asset);
   if(question)info[id].pictureQuestion=question;
  }
  // the tile's given name: from the reader-language form, else the first name that is not a document's spelling
  const own=(p.names||[]).find((n:Row)=>n.given?.trim()&&!DOCUMENT_NAME_TYPES.includes(n.type))||p.names?.[0];
  // (a decided or reader-language display that does not start with it gives its own first words)
  const given=own?.given?.trim()||'',shown=info[id].short,rest=shown.split(' ').slice(0,-1).join(' ')||shown;
  if (!ownerLabel) info[id].givenName = np.givenByLanguage?.[lang] || (given?((shown+' ').startsWith(given+' ')?given:rest):local?rest:'') || undefined;
 }
 pruneLooseKnots(info,data);
 // An unnamed connector is shown by the placeholder the family data carries, literally; the engine never builds
 // a replacement (no child's surname, no transliteration, no feminine form).
 for(const [id,p] of Object.entries<Row>(data.people)){
  if(!info[id].connector)continue;
  const links=(data.edges||[]).filter((e:Row)=>e.parent===id&&info[e.child]&&!REJECTED.includes(e.status));
  const label=String(p.placeholder).trim();
  Object.assign(info[id],{name:label,short:label,treeName:label,fullName:label,providedName:undefined,connectorNote:undefined,connectorBasis:links.find((e:Row)=>e.basis)?.basis||{}});
 }
 // A link the family already knew (both people in the original family tree) is shown as firm.
 // Probable documentary synthesis is also firm; suitable/unspecified/conflicting links remain tentative.
 const inOriginal=(id:string)=>!!data.cardStatuses?.[id]?.in_original_tree;
 const firmStatus=(e:Row)=>info[e.parent]?.connector||info[e.child]?.connector?'hypothesis':e.status==='hypothesis'&&e.sources?.includes('snapshot')&&inOriginal(e.child)&&inOriginal(e.parent)&&!data.people[e.parent]?.relationshipUncertain?'export':e.status;
 const up=new Map<string,Row[]>(),undrawn=new Map<string,Row[]>(),down=new Map<string,string[]>();
 const push=<T,>(m:Map<string,T[]>,k:string,v:T)=>{const a=m.get(k);a?a.push(v):m.set(k,[v])};
 const parentLevel=(e:Row)=>connectionLevel({...e,status:firmStatus(e)});
 const parentWeight=(e:Row)=>e.weight??[0,1,.4,PARENT_FLOOR][parentLevel(e)];
 (data.edges||[]).filter((e:Row)=>!REJECTED.includes(e.status)&&info[e.child]&&info[e.parent]&&e.child!==e.parent&&!info[e.child].placeholder&&!info[e.parent].placeholder)
  .sort((a:Row,b:Row)=>parentLevel(a)-parentLevel(b)||parentWeight(b)-parentWeight(a)||rank(a.status)-rank(b.status)).forEach((e:Row)=>{
   if(belowParentFloor(e)){push(undrawn,e.child,e);return}
   push(up,e.child,e);
   if(!down.get(e.parent)?.includes(e.child))push(down,e.parent,e.child);
  });
 const byYear=(a:string,b:string)=>(info[a].birth??9999)-(info[b].birth??9999)||byName(info[a].name,info[b].name);
 const treeOrder = new Map(Object.keys(info).map((id, index) => [id, index]));
 const bySeniority = (a: string, b: string) =>
  (yearOf(a) ?? Infinity) - (yearOf(b) ?? Infinity) || treeOrder.get(a)! - treeOrder.get(b)!;
 const roleOf=(pid:string)=>{const s=String(data.people[pid]?.sex||'').toLowerCase();return s==='m'||(s!=='f'&&!info[pid]?.isWoman&&husbands.has(pid))?'отец':s==='f'||info[pid]?.isWoman?'мать':''};
 const parentCache=new Map<string,{slots:[Slot|null,Slot|null];extra:Slot[];versions:Slot[]}>();
 // A parent link that is an assumption, not a document, carries its own words for "More".
 // (the words themselves may arrive after the tree; the link keeps the row they will stand in)
 const assumption=(e:Row)=>firmStatus(e)==='hypothesis'||connectionLevel(e)>1?e:undefined;
 // A possible ancestor from 0.3 takes a free parent slot; below 0.3 it is not drawn (it still joins the islands).
 const descents=new Map<string,Row[]>();
 for(const a of data.associations||[])if(DESCENT.includes(a.type)&&!REJECTED.includes(a.status)&&info[a.from]&&info[a.to]&&a.from!==a.to&&!info[a.from].placeholder&&!info[a.to].placeholder&&(connectionLevel(a)<3||a.weight>=WEAK_FLOOR||a.main_line===true))push(descents,a.to,a);
 const below=new Map<string,string[]>();
 const yearOf=(pid:string)=>info[pid]?.birth??info[pid]?.referenceYear??info[pid]?.guess?.exact;
 function parents(id:string){
  let r=parentCache.get(id);if(r)return r;
  const asSlot=(e:Row):Slot=>({id:e.parent,status:firmStatus(e),likelihood:info[e.parent]?.connector||info[id]?.connector?undefined:e.likelihood,
   sources:e.sources,weight:e.weight,role:['отец','мать'].includes(e.role)?e.role:roleOf(e.parent),main:e.main_line===true,link:assumption(e)});
  const edges=(up.get(id)||[]).map(asSlot);const father=edges.find(s=>s.role==='отец'),mother=edges.find(s=>s.role==='мать');
  const slots:[Slot|null,Slot|null]=[father||null,mother||null];
  const extra:Slot[]=[];
  for(const s of edges){
   if(s===father||s===mother)continue;
   if(!s.role&&!slots[0])slots[0]=s;
   else if(!s.role&&!slots[1])slots[1]=s;
   else extra.push({...s,alternative:true});
  }
  const links=descents.get(id)||[];
  const descend=(a:Row,weak:boolean)=>{const role=roleOf(a.from);const i=role==='мать'?1:role==='отец'?0:slots[0]?1:0;
   if(slots[i]||slots.some(s=>s?.id===a.from))return;
   slots[i]={id:a.from,status:a.status||'hypothesis',likelihood:a.likelihood,weight:a.weight,sources:a.sources,role:role||(i?'мать':'отец'),gap:missingGenerations(a,yearOf(id),yearOf(a.from)),link:a,weak,main:a.main_line===true};push(below,a.from,id)};
  // The family's main line first, whatever its weight; then every origin from 0.3.
  for(const a of links)if(a.main_line===true)descend(a,false);
  for(const a of links)if(connectionLevel(a)<3)descend(a,false);
  // A free line and no origin from 0.3 for it: the leading version alone is drawn, as one of the possible branches.
  // A chain of such links above one another is drawn link by link, so it never breaks.
  const lead=links.filter(a=>!slots.some(s=>s?.link===a)).reduce<Row|undefined>((best,a)=>!best||a.weight>best.weight?a:best,undefined);
  if(lead)descend(lead,true);
  // alternative candidates for a taken slot are kept as extras, one per person
  const taken=new Set(slots.flatMap(s=>s?[s.id]:[]));
  const distinct=(choices:Slot[])=>choices.filter(s=>{
   if(taken.has(s.id))return false;
   taken.add(s.id);
   return true;
  });
  r={slots,extra:distinct(extra),versions:distinct((undrawn.get(id)||[]).map(asSlot))};parentCache.set(id,r);return r
 }
 const childConnections=(child:string,parent:string,spouse?:string)=>{
  const {slots,extra}=parents(child);
  const own=[...slots,...extra].find(s=>s?.id===parent&&!s.gap);
  if(!own)return [];
  const partner=slots.find(s=>s&&s.id===spouse&&!s.gap);
  return partner&&slots.includes(own)?[own,partner]:[own];
 };
 const firmParent=(s:Slot)=>connectionLevel(s)===1&&!s.weak&&!s.gap&&!s.link?.missing_max;
 const children=(id:string)=>[...(down.get(id)||[])].sort(byYear);
 // A shared child can establish a firm pair of parents without establishing a marriage.
 const partners=new Map<string,Map<string,{kids:number;family:boolean}>>();
 const unionLinks=new Map<string,Row>();const unionKey=(a:string,b:string)=>JSON.stringify([a,b].sort());
 const addPartner=(a:string,b:string,kids:number,family:boolean,link:Row)=>{if(!info[a]||!info[b]||info[a].placeholder||info[b].placeholder||a===b||REJECTED.includes(link.status))return;
  const key=unionKey(a,b);const old=unionLinks.get(key);const qualified={...link,status:link.derived===true?'hypothesis':link.status||'export'};
  if(!old||connectionLevel(qualified)<connectionLevel(old))unionLinks.set(key,qualified);
  for(const [x,y] of [[a,b],[b,a]]){let m=partners.get(x);if(!m)partners.set(x,m=new Map());const o=m.get(y);m.set(y,{kids:(o?.kids||0)+kids,family:(o?.family||false)||family})}};
 (data.families||[]).forEach((f:Row)=>addPartner(f.husband,f.wife,0,true,f));
 (data.associations||[]).filter((a:Row)=>a.type==='spouse').forEach((a:Row)=>addPartner(a.from,a.to,0,true,a));
 Object.keys(info).forEach(c=>{
  const [f,m]=parents(c).slots;
  if(f&&m&&!f.gap&&!m.gap){
   const firm=[f,m].every(firmParent);
   addPartner(f.id,m.id,1,false,{status:firm?'export':'hypothesis'});
  }
 });
 for(const {id,link} of pairs||[])if(!partners.get(data.root)?.has(id))addPartner(data.root,id,0,false,link);
 const spouseConnection=(a:string,b:string):Row=>unionLinks.get(unionKey(a,b))||{status:'hypothesis'};
 const spouses=(id:string)=>[...(partners.get(id)||new Map()).entries()].sort((a,b)=>b[1].kids-a[1].kids||Number(b[1].family)-Number(a[1].family)||byYear(a[0],b[0])).map(([pid])=>pid);
 const familyName=(id:string,spouse?:string)=>{
  const person=info[id];
  const marriage=spouse&&(partners.get(id)?.get(spouse)?.family||person.readerName?.marriages[spouse]);
  return nameInFamily(person,marriage?spouse:undefined);
 };
 const statedSiblings = new Map<string, Set<string>>();
 function join(index: Map<string, Set<string>>, a: string, b: string) {
  if (a === b || !info[a] || !info[b] || info[a].placeholder || info[b].placeholder) return;
  for (const [from, to] of [[a, b], [b, a]]) {
   if (!index.has(from)) index.set(from, new Set());
   index.get(from)!.add(to);
  }
 }
 for (const a of data.associations || []) if (!REJECTED.includes(a.status) && a.type === 'sibling') join(statedSiblings, a.from, a.to);
 const siblings=(id:string)=>{const set=new Set(statedSiblings.get(id));parents(id).slots.forEach(s=>s&&!s.gap&&(down.get(s.id)||[]).forEach(c=>set.add(c)));set.delete(id);return [...set].sort(byYear)};
 // The family's tree: everyone joined to the home couple by parent links, marriages and stated siblings; above it, each
 // drawn possible origin (a parent slot taken by a possible_parent / possible_ancestor) as a line: the possible ancestor,
 // his fathers and mothers upward link by link, and beside each of them the brothers, sisters and partners, with nothing
 // led below those. The rest of a reconstituted nest the origin touches is research material, reached from its anchor's
 // card, the "way down" on the stage and the search; it is not the family's head-count. A link the stage does not draw
 // (a rival below WEAK_FLOOR) brings nobody.
 const isDescent=(s:Slot|null)=>!!s?.link&&DESCENT.includes(s.link.type);
 const firm=new Map<string,Set<string>>();
 for(const [child,edges] of up)for(const e of edges)join(firm,child,e.parent);
 for(const f of data.families||[])join(firm,f.husband,f.wife);
 for(const a of data.associations||[])if(!REJECTED.includes(a.status)&&(a.type==='spouse'||a.type==='sibling'))join(firm,a.from,a.to);
 Object.keys(info).forEach(c=>{const [f,m]=parents(c).slots;if(f&&m&&!f.gap&&!m.gap&&!isDescent(f)&&!isDescent(m))join(firm,f.id,m.id)});
 const treeOf=(roots:string[])=>{
  const tree=new Set(roots.filter(id=>info[id]&&!info[id].placeholder));
  for(const id of tree)for(const next of firm.get(id)||[])tree.add(next);
  const core=new Set(tree);
  const line=[...new Set([...core].flatMap(id=>parents(id).slots.filter(isDescent).map(s=>s!.id)))].filter(id=>!core.has(id));
  const onLine=new Set(line);
  const leaf=(id:string)=>{if(info[id]&&!info[id].placeholder)tree.add(id)};
  for(let i=0;i<line.length;i++){const x=line[i];tree.add(x);
   for(const s of parents(x).slots)if(s&&!core.has(s.id)&&!onLine.has(s.id)){onLine.add(s.id);line.push(s.id)}
   siblings(x).forEach(leaf);spouses(x).forEach(leaf)}
  // the generation a possible ancestor may skip: his own child of a fitting age, named on the stage as the one who may stand there
  for(const id of [...tree]){const r=second(id);if(r?.kind==='between'&&r.above&&tree.has(r.above))leaf(r.via)}
  // a possible child or descendant hanging from someone of the tree stands in the tree himself, as on the stage, alone
  const placed=new Set(tree);for(const c of Object.keys(info))if(parents(c).slots.some(s=>isDescent(s)&&placed.has(s!.id)))leaf(c);
  return tree};
 const stackCache = new Map<string, number>();
 function siblingLayers(id: string) {
  const saved = stackCache.get(id);
  if (saved !== undefined) return saved;
  const {slots} = parents(id);
  const layers = Math.min(3, siblings(id).filter(child => {
   const other = parents(child);
   // A missing slot does not rule out a sibling. A different recorded parent does,
   // unless this family is itself one of the child's possible parent pairs.
   return slots.every((slot, i) => !slot || !other.slots[i] ||
    slot.id === other.slots[i]?.id || other.extra.some(candidate => candidate.id === slot.id));
  }).length);
  stackCache.set(id, layers);
  return layers;
 }
 // the four lines running up from the two home people, used for colour only
 // the home couple is the root of the export and the root's first partner, so no person id is written into the code
 const branch=new Map<string,number>();const homes:string[]=[data.root,spouses(data.root).find(id=>isPerson(info[id]))].filter((x,i,a)=>isPerson(info[x])&&a.indexOf(x)===i);const lines:{id:string;color:string;home:string;role:string;status:string}[]=[];
 homes.forEach(h=>parents(h).slots.forEach(s=>{if(!s)return;const idx=lines.length;lines.push({id:s.id,color:BRANCH_COLORS[idx%4],home:h,role:s.role,status:connectionStatus(s)});const todo=[s.id];while(todo.length){const x=todo.pop()!;if(branch.has(x))continue;branch.set(x,idx);parents(x).slots.forEach(p=>p&&todo.push(p.id))}}));
 // relationships to a home person: ancestors by distance, partner, child; honest about candidate links
 const reach=new Map<string,Map<string,{n:number;g:'m'|'f'|'';sure:boolean;path?:string[]}>>();
 homes.forEach(h=>{const m=new Map<string,{n:number;g:'m'|'f'|'';sure:boolean;path?:string[]}>();const q=[h];m.set(h,{n:0,g:'',sure:true});for(let i=0;i<q.length;i++){const x=q[i];const cur=m.get(x)!;parents(x).slots.forEach(s=>{if(s&&!m.has(s.id)){m.set(s.id,{n:cur.n+1+(s.gap||0),g:s.role==='отец'?'m':s.role==='мать'?'f':'',sure:cur.sure&&firmParent(s)});q.push(s.id)}})}reach.set(h,m)});
 const kinship=(id:string):Kin[]=>{const out:Kin[]=[];
  for(const h of homes){if(h===id)continue;const r=reach.get(h)!.get(id);const hn=info[h].givenName||info[h].short.split(' ')[0];const g=sex(id);
   if(r){out.push({home:hn,homeId:h,kind:'ancestor',n:r.n,g:r.g,sure:r.sure});continue}
   if(spouses(h)[0]===id)out.push({home:hn,homeId:h,kind:'spouse',n:0,g,sure:connectionLevel(spouseConnection(h,id))===1});
   else if(children(h).includes(id))out.push({home:hn,homeId:h,kind:'child',n:0,g,sure:childConnections(id,h).some(firmParent)})}
  return out};
 // all ancestors of one person with the distance, the sex of the ancestor and whether every link on the way is firm
 // `faint`: a link below 0.3 lies on the way. The branch may be drawn, but nobody is called kin by it, not even perhaps.
 const ancCache=new Map<string,Map<string,{n:number;g:'m'|'f'|'';sure:boolean;faint?:boolean;path?:string[]}>>();
 const ancestorsOf=(id:string)=>{let m=ancCache.get(id);if(m)return m;m=new Map();const q=[id];m.set(id,{n:0,g:'',sure:true,path:[id]});for(let i=0;i<q.length;i++){const x=q[i];const cur=m.get(x)!;parents(x).slots.forEach(s=>{if(s&&!m!.has(s.id)){m!.set(s.id,{n:cur.n+1+(s.gap||0),g:s.role==='отец'?'m':s.role==='мать'?'f':'',sure:cur.sure&&firmParent(s),faint:cur.faint||!firmParent(s)&&typeof s.weight==='number'&&s.weight<.3,path:[...(cur.path||[]),s.id]});q.push(s.id)}})}ancCache.set(id,m);return m};
 // blood kin of exactly one line who are not its direct ancestors: brothers and sisters of ancestors and their descendants.
 // Anyone who descends from two or more lines (the home couple's children, brothers and sisters) and every in-law stays neutral.
 const kin=new Map<string,number>();
 for(const id of Object.keys(info)){if(branch.has(id)||homes.includes(id)||info[id].placeholder)continue;const found=new Set<number>();for(const a of ancestorsOf(id).keys()){const b=branch.get(a);if(b!==undefined)found.add(b)}if(found.size===1)kin.set(id,[...found][0])}
 /** The colour a person carries: full hue for a direct ancestor of a line, a light tint for other blood kin of that line, none otherwise. */
 const clans=data.clans as Record<string,string[]>|undefined;
 const lineOnly=new Set<string>(data.lineOnly),unjoined=new Set<string>(data.unjoined);
 // Reconstruct households from neutral links. The edition never indexes
 // private members by clan, household or name, even for an isolated dot.
 const households:string[][]=[];
 if(data.householdCount){
  const graph=new Map(Object.keys(info).map(id=>[id,new Set<string>()]));
  for(const row of [...(data.edges||[]),...(data.associations||[]),...(data.families||[])]){
   const a=row.parent||row.from||row.husband,b=row.child||row.to||row.wife;
   if(graph.has(a)&&graph.has(b)){graph.get(a)!.add(b);graph.get(b)!.add(a)}
  }
  const seen=new Set<string>();
  for(const id of graph.keys()){
   if(seen.has(id))continue;
   const group=[id];seen.add(id);
   for(const p of group)for(const q of graph.get(p)!)if(!seen.has(q)){group.push(q);seen.add(q)}
   if(group.some(p=>unjoined.has(p))&&group.every(p=>unjoined.has(p)||info[p].hidden)&&!group.includes(data.root))households.push(group);
  }
 }
 const guestClan=clans?.[data.guestAncestor]?.[0];
 const clanLines=clans?[...new Set(Object.values(clans).flat())].filter(id=>info[id])
  .sort((a,b)=>Number(b===guestClan)-Number(a===guestClan)||a.localeCompare(b))
  .map((id,i)=>({id,color:BRANCH_COLORS[i%4],home:homes[0],role:''})):lines;
 const tone=(id:string):Tone|null=>{
  if(clans){
   const line=clanLines.findIndex(l=>l.id===clans[id]?.[0]);
   return line<0?null:{line,kin:false,color:clanLines[line].color};
  }
  const b=branch.get(id);if(b!==undefined)return {line:b,kin:false,color:BRANCH_COLORS[b%4]};
  const k=kin.get(id);return k===undefined?null:{line:k,kin:true,color:BRANCH_TINTS[k%4]}
 };
 const sex=(id:string):'m'|'f'|''=>{const p=data.people[id];if(!p)return '';const s=String(p.sex||'').toLowerCase();return s==='m'||s==='f'?s:p.namePresentation?.isWoman===true?'f':husbands.has(id)?'m':wives.has(id)?'f':''};
 /** How `id` is related to the person looking at the tree (`me`): blood relations, partners of relatives, relatives of the partner. */
 const rawRelation=(me:string,id:string):Relation|null=>{
  if(!info[me]||!info[id])return null;if(me===id)return {kind:'self',n1:0,n2:0,g:sex(id),sure:true};
  const blood=(a:string,b:string):Relation|null=>{const A=ancestorsOf(a),B=ancestorsOf(b);
   const up=A.get(b);if(up)return up.faint?null:{kind:'ancestor',n1:up.n,n2:0,g:up.g||sex(b),sure:up.sure,path:up.path};
   const down=B.get(a);if(down)return down.faint?null:{kind:'descendant',n1:0,n2:down.n,g:sex(b),sure:down.sure,path:down.path?.slice().reverse()};
   let best:Relation|null=null;for(const [x,ra] of A){const rb=B.get(x);if(!rb||!ra.n||!rb.n||ra.faint||rb.faint)continue;if(!best||ra.n+rb.n<best.n1+best.n2)best={kind:'collateral',n1:ra.n,n2:rb.n,g:sex(b),branchG:sex([...A].find(([p,r])=>r.n===ra.n-1&&parents(p).slots.some(s=>s?.id===x))?.[0]||a),collateralG:sex([...B].find(([p,r])=>r.n===rb.n-1&&parents(p).slots.some(s=>s?.id===x))?.[0]||b),cousinG:rb.n>ra.n?sex([...B].find(([p,r])=>r.n===rb.n-ra.n&&ancestorsOf(p).get(x)?.n===ra.n)?.[0]||b):undefined,sure:ra.sure&&rb.sure,path:[...(ra.path||[]),...(rb.path||[]).slice(0,-1).reverse()]}}
   return best};
  if(spouses(me).includes(id))return {kind:'spouse',n1:0,n2:0,g:sex(id),sure:connectionLevel(spouseConnection(me,id))===1,path:[me,id]};
  const direct=blood(me,id);if(direct)return direct;
  for(const s of spouses(id)){const r=blood(me,s);if(r)return {...r,g:sex(id),spouseOf:r,spouseG:sex(s),path:[...(r.path||[]),id],sure:r.sure&&connectionLevel(spouseConnection(s,id))===1}}
  for(const s of spouses(me)){const r=blood(s,id);if(r)return {...r,viaSpouse:sex(s),path:[me,...(r.path||[])],sure:r.sure&&connectionLevel(spouseConnection(me,s))===1}}
  // Parents of a child's spouse; husbands of sisters. These require two marriage links.
  for(const child of children(me))for(const partner of spouses(child)){
   const parent=parents(partner).slots.find(p=>p?.id===id&&!p.gap);
   if(parent){const own=parents(child).slots.find(p=>p?.id===me);return {kind:'collateral',n1:0,n2:0,g:sex(id),special:'coParentInLaw',path:[me,child,partner,id],sure:!!own&&firmParent(own)&&firmParent(parent)&&connectionLevel(spouseConnection(child,partner))===1}}
  }
  if(sex(me)==='m'&&sex(id)==='m')for(const wife of spouses(me).filter(p=>sex(p)==='f'))for(const sister of siblings(wife).filter(p=>sex(p)==='f')){
   const kin=blood(wife,sister);if(kin&&spouses(sister).includes(id))return {kind:'collateral',n1:0,n2:0,g:'m',special:'coBrotherInLaw',path:[me,...(kin.path||[]),id],sure:kin.sure&&connectionLevel(spouseConnection(me,wife))===1&&connectionLevel(spouseConnection(sister,id))===1};
  }
  // A step or spiritual relation is never guessed from missing parent data.
  const directed:Record<string,[string,string]>={godparent:['godparent','godchild'],step_parent:['stepParent','stepChild'],step_sibling:['stepSibling','stepSibling'],coparent:['coparent','coparent']};
  for(const link of data.associations||[]){const kinds=directed[link.type];if(!kinds||REJECTED.includes(link.status))continue;
   const forward=link.from===me&&link.to===id,reverse=link.to===me&&link.from===id;
   if(forward||reverse)return {kind:'collateral',n1:0,n2:0,g:sex(id),special:kinds[forward?0:1],path:[me,id],sure:connectionLevel(link)<3};
  }
  return null};
 const relation=(me:string,id:string):Relation|null=>{
  const r=rawRelation(me,id);if(!r)return null;
  r.viewerG=sex(me);
  // A single recorded common parent does not prove that the other parents differ.
  if(r.kind==='collateral'&&r.n1===1&&r.n2===1&&!r.spouseOf&&r.viaSpouse===undefined){
   const a=parents(me).slots,b=parents(id).slots;
   if(a.every(Boolean)&&b.every(Boolean)){
    const sameFather=a[0]!.id===b[0]!.id,sameMother=a[1]!.id===b[1]!.id;
    if(sameFather!==sameMother){r.special=sameFather?'halfFather':'halfMother';r.sure=r.sure&&[...a,...b].every(s=>firmParent(s!))}
   }
  }
  if(r.path&&r.n1===2&&r.n2===1&&!r.spouseOf&&r.viaSpouse===undefined)r.branchG=sex(r.path[1]);
  if(r.path&&r.n1===1&&r.n2===2&&!r.spouseOf&&r.viaSpouse===undefined)r.collateralG=sex(r.path[r.path.length-2]);
  return r;
 };
 const primary=data.defaultViewer||data.narrator||data.root||homes[0],lang=labels.languageCode||'ru';
 for(const [pid,p] of Object.entries<Row>(data.people)){
  if(localName(p.namePresentation||{},lang)||info[pid].knot||typeof p.placeholder==='string'&&p.placeholder.trim())continue;
  const n=p.names?.[0];if(!n||n.given||!('given' in n))continue;
  const r=primary&&info[primary]?relation(primary,pid):null;
  if(!r||r.kind==='self')continue;
  const viewer=info[primary].givenName||info[primary].short.split(' ')[0];
  const possessives=new Set<string>([...(labels.rel?.your||[]),...(labels.rel?.yourGen||[])].map(s=>s.toLocaleLowerCase()));
  const formal=relationPhrase({...r,sure:true},labels,lang).split(' ').filter(w=>!possessives.has(w.toLocaleLowerCase())).join(' ');
  const word=r.kind==='ancestor'&&!r.spouseOf&&r.viaSpouse===undefined?relWord(r.n1,r.g,lang):formal;
  if(!word)continue;
  const kin=withHome(word,viewer,labels);
  const name=n?.surname?`${n.surname} (${kin})`:kin;
  Object.assign(info[pid],{name,short:name,fullName:name,alt:'',note:'',unnamed:true});
 }
 // A second way up that the data already admit, at most one a person: the possible ancestor's own child of a fitting age
 // when the link allows a missing generation (son or grandson), else a second candidate from WEAK_FLOOR not drawn as a parent.
 const secondCache=new Map<string,Second|null>();
 const second=(id:string):Second|undefined=>{
  if(secondCache.has(id))return secondCache.get(id)||undefined;
  const {slots,extra}=parents(id);const taken=new Set([id,...slots.filter(Boolean).map(s=>s!.id),...extra.map(s=>s.id)]);const y=yearOf(id);let r:Second|null=null;
  for(const s of slots){if(!s?.link||!DESCENT.includes(s.link.type)||r)continue;
   const hi=Math.round(Number(s.link.missing_max)||0),lo=s.link.type==='possible_parent'?0:Math.round(Number(s.link.missing)||0);if(hi<=lo||hi<1||y===undefined)continue;
   const want=s.role==='мать'?'f':'m';
   const fit=children(s.id).filter(c=>!taken.has(c)&&isPerson(info[c])&&(sex(c)||want)===want).map(c=>({c,d:y-(yearOf(c)??NaN)})).filter(x=>x.d>=16&&x.d<=55).sort((a,b)=>Math.abs(a.d-30)-Math.abs(b.d-30));
   if(fit.length)r={via:fit[0].c,above:s.id,role:s.role,kind:'between'}}
  if(!r){const alt=(descents.get(id)||[]).filter(a=>!taken.has(a.from)&&typeof a.weight==='number'&&a.weight>=WEAK_FLOOR).sort((a,b)=>b.weight-a.weight)[0];
   if(alt)r={via:alt.from,role:roleOf(alt.from)||'отец',kind:'other',weight:alt.weight}}
  secondCache.set(id,r);return r||undefined};
 const tileDates=(id:string):TileDates=>{
  const own=info[id];
  const card=(data.people[id].probableIdentities||[]).find((m:Row)=>m.card&&(m.card.birth||m.card.death))?.card;
  const birth=own.birth===undefined&&!own.referenceBaptism&&own.birthKind!=='withheld'&&card?.birth?approximateDate(card.birth):'';
  const death=own.death===undefined&&own.deathKind!=='withheld'&&card?.death?approximateDate(card.death):'';
  return {birth:birth||own.birthText,death:death||own.deathText,possible:!!(birth||death)};
 };
 const prints=new Map<string,{id:string;pair:Picture}[]>();
 for(const [id,person] of Object.entries(info)){
  const pair=person.portrait?.pair;
  if(pair)prints.set(pair.asset,[...(prints.get(pair.asset)||[]),{id,pair}]);
 }
 const portraitsFor=(asset:string,record?:string,subjects:string[]=[],people:string[]=[])=>{
  const candidates=(prints.get(asset)||[]).filter(({pair})=>(!record||record===pair.record)
   &&subjects.every(id=>pair.subjects?.includes(id)));
  const named=candidates.filter(({id})=>people.includes(id));
  const eligible=named.length?named:candidates;
  return [...new Map(eligible.map(({pair})=>[pair.ours?.asset,pair])).values()];
 };
 // Only these people can add an entry to the reverse index of possible ancestors.
 for(const id of Object.keys(info))if(descents.has(id))parents(id);
 return {connectionLevel,connectionStatus,childConnections,firmParent,info,portraitsFor,parents,children,spouses,spouseConnection,familyName,siblings,secondWay:second,tileDates,
  siblingLayers, bySeniority, treeOf, clans, clanLines, lineOnly, unjoined, households, householdCount:data.householdCount||0, guestAncestor:data.guestAncestor,
  /** People whose line leads up to `id` across a possible-ancestor link: the way down from a nest's anchor. */
  descendantsBelow:(id:string)=>{return (below.get(id)||[]).map(c=>({id:c,slot:parents(c).slots.find(s=>s?.id===id&&s.link)!})).filter(x=>x.slot)}, ...(()=>{const tree=pairs||data.clans?new Set(Object.keys(info)):treeOf(homes);return {inTree:tree,familyPeople:new Set([...tree].filter(id=>isPerson(info[id])))}})(), husbands,branch,kin,tone,lines,homes,kinship,relation,ancestorsOf};
}
