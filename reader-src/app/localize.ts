import {inLanguage} from './reader-profile';
import {translations,type Language} from './i18n';
import {lineHeading} from './tree/model';
/** Card texts a translator carried into the reader's language arrive as language rows; the reader sees one language. */
export function localizeGraph(data:any,lang:Language){
 const t=(v:any)=>v&&typeof v==='object'&&!Array.isArray(v)?inLanguage(v,lang):v;
 const fact=(f:any)=>({...f,label:t(f.label),text:t(f.text),basis:t(f.basis)});
 const people=Object.fromEntries(Object.entries<any>(data.people||{}).map(([id,p])=>[id,{...p,summary:t(p.summary),
  originalFacts:p.facts,facts:p.facts?.map((row:any)=>{
   const f=fact(row),names=p.namePresentation?.byLanguage;
   // A guest carries only the screened source reading of facts. Exact name
   // lines can use the card's own permitted form, never a rewrite inside prose.
   return names?.[lang]&&Object.values(names).includes(f.text)?{...f,text:names[lang]}:f;
  }),retiredFacts:p.retiredFacts?.map(fact),events:p.events?.map((e:any)=>({...e,place:t(e.place)})),
  probableIdentities:p.probableIdentities?.map((m:any)=>({...m,card:m.card&&{...m.card,facts:m.card.facts?.map(fact)}})),
  cardPresentation:p.cardPresentation&&{...p.cardPresentation,place:t(p.cardPresentation.place)}}]));
 const sources=Object.fromEntries(Object.entries<any>(data.sources||{}).map(([id,s])=>[id,{...s,title:t(s.title),asset:s.assetIn?.[lang]||s.asset}]));
 // The sign identifies the line. Only a literal line heading can follow the
 // card's surname automatically. An authored title or translation wins.
 const feeds=data.feeds?.map((feed:any)=>{
  const forms=people[feed.sign_at]?.namePresentation?.birthSurnameByLanguage;
  if(!forms?.[lang]||!feed.line||!Object.values(forms).includes(feed.line)||feed.title?.[lang])return feed;
  const exact=(Object.keys(translations) as Language[]).some(k=>
   forms[k]&&feed.title?.[k]===lineHeading(forms[k],translations[k]));
  return exact?{...feed,title:{...feed.title,[lang]:lineHeading(forms[lang],translations[lang])}}:feed;
 });
 return {...data,people,sources,feeds};
}
