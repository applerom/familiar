import words from './words.json';

export const languageNames={ru:'Русский',pl:'Polski',en:'English',sv:'Svenska',be:'Беларуская',uk:'Українська'};
export type Language=keyof typeof languageNames;

// Only interface slots pass through this catalogue. A paper, a name and a story
// each have their own reading. An empty cell keeps the original interface word.
const dictionary:Record<string,Partial<Record<Language,string>>>=words;
export function localWords<T>(path:string,value:T,language:Language):T {
 if(typeof value==='string')return (dictionary[path]?.[language]||value) as T;
 if(Array.isArray(value))return value.map((item,i)=>localWords(
  path+(item?.id?'[id='+item.id+']':'['+(i+1)+']'),item,language)) as T;
 if(value && typeof value==='object')return Object.fromEntries(
  Object.entries(value).map(([k,v])=>[k,localWords(path+'.'+k,v,language)])) as T;
 return value;
}
export function locales<T>(path:string,rows:{ru:T}&Partial<Record<Language,T>>):Record<Language,T>{
 return Object.fromEntries(Object.keys(languageNames).map(key=>{
  const lang=key as Language;
  return [lang,rows[lang]??localWords(path,rows.ru,lang)];
 })) as Record<Language,T>;
}
