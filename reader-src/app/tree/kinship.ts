/*
START_MODULE_CONTRACT: MOD-READER-KINSHIP
PURPOSE: Resolve a qualified tree relation against the language pack's inspectable word table.
PRD_REF: docs/PRD.md#KINSHIP-WORDS
INVARIANTS:
- a word never supplies a missing sex, parent, marriage or spiritual link [review: engine lead]
- dictionary examples consume only the already permitted reader graph [review: engine lead]
CHANGES_WITH:
- regions/CONTRACT.md (kinship table and fallback)
- regions/ru/kinship.json
- regions/pl/kinship.json
- regions/demo-english/kinship.json
:END_MODULE_CONTRACT
*/
import {localWords} from '../languages';
import ru from '../../../regions/ru/kinship.json';
import pl from '../../../regions/pl/kinship.json';
import en from '../../../regions/demo-english/kinship.json';
import type {Relation} from './model';
export type Term={id:string;word:string;explanation:string;group:string;archaic?:boolean;match?:Record<string,string|number>[]};
export type Lexicon={title:string;intro:string;all:string;archaic:string;maybe:string;path:string;labels:Record<string,any>;fallback:Record<string,string>;genitive:Record<string,string>;groups:Record<string,string>;terms:Term[]};
function eastSlavic(lang:'be'|'uk'):Lexicon{
 // The two sides of the family have separate uncles and nephews where we know the side.
 const side=pl.terms.filter(t=>/^(uncle|nephew)-[mf]-[mf]$/.test(t.id));
 const pack=localWords<Lexicon>('kinship',{...ru,genitive:{...pl.genitive,...ru.genitive},terms:[...side,...ru.terms]},lang);
 const words:Record<string,string>={};
 for(const [key,value] of Object.entries(pack.genitive)){
  const term=ru.terms.find(t=>t.word===key)||pl.terms.find(t=>t.word===key);
  const local=term&&pack.terms.find(t=>t.id===term.id);
  if(local)words[local.word]=value;
 }
 pack.genitive=words;
 return pack;
}
const packs:Record<string,Lexicon>={ru,pl,en,be:eastSlavic('be'),uk:eastSlavic('uk')};
// The production shell loads term lists with the cards, after the opening labels.
export function installTerms(rows:Record<string,Term[]>){
 for(const [lang,terms] of Object.entries(rows))packs[lang].terms=terms;
 packs.be=eastSlavic('be');
 packs.uk=eastSlavic('uk');
}
export const kinshipLexicon=(language:string):Lexicon|undefined=>packs[language];
/** A semantic descriptor, independent of language. The table owns every displayed word. */
export function kinshipTerm(r:Relation,language:string):Term|undefined{
 const pack=kinshipLexicon(language);if(!pack)return;
 if(r.viaSpouse===''||(!r.g&&(r.kind==='spouse'||r.spouseOf)))return;
 const source=r.spouseOf||r;
 const key:Record<string,string|number>={kind:source.kind,n1:source.n1,n2:source.n2,g:r.g,
  viewerG:r.viewerG||'',branchG:r.branchG||'',collateralG:r.collateralG||'',viaSpouse:r.viaSpouse||'',
  spouseOf:r.spouseOf?'yes':'',spouseG:r.spouseG||'',special:r.special||''};
 return pack.terms.find(t=>t.match?.some(m=>Object.entries(m).every(([k,v])=>key[k]===v)));
}
export function termPhrase(r:Relation,language:string){const term=kinshipTerm(r,language);return term?(r.sure?'':kinshipLexicon(language)!.maybe)+term.word:undefined}
