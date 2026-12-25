import {locales} from '../languages';
import {useEffect,useState} from 'react';
import {profile,siteURL} from '../reader-profile';
import type {Language} from '../i18n';

const COPY=locales('owner-notes.COPY',{
 ru:{notes:'Личные записи',stale:'Переводы ждут сверки',place:'Поправить название места',reading:'Уверенность',events:{baptism:'Крещение',burial:'Погребение',marriage:'Брак',residence:'Проживание'}},
 pl:{notes:'Prywatne notatki',stale:'Tłumaczenia do sprawdzenia',place:'Popraw nazwę miejsca',reading:'Waga wersji',events:{baptism:'Chrzest',burial:'Pochówek',marriage:'Ślub',residence:'Miejsce zamieszkania'}},
 en:{notes:'Private notes',stale:'Translations to review',place:'Correct the place name',reading:'Weight of this version',events:{baptism:'Baptism',burial:'Burial',marriage:'Marriage',residence:'Residence'}},
 sv:{notes:'Privata anteckningar',stale:'Översättningar att granska',place:'Rätta ortnamnet',reading:'Versionens vikt',events:{baptism:'Dop',burial:'Begravning',marriage:'Vigsel',residence:'Bostadsort'}},
});
export const cardWords=(language:Language)=>COPY[language];

type Notes=Record<string,{text:string;label?:string}[]>;
type Identity={role?:string}|null;
const desk=()=>window as Window & {familiarDeskIdentity?:Promise<Identity>};
let delivery:Promise<Notes|null>|undefined;
function loadNotes(){
 return delivery??=(async()=>{
  if(profile().guest||!desk().familiarDeskIdentity)return null;
  const identity=await desk().familiarDeskIdentity;
  const loopback=location.hostname==='127.0.0.1'||location.hostname==='localhost'||location.hostname.endsWith('.localhost');
  if(identity?.role!=='owner'&&!(loopback&&!identity))return null;
  const response=await fetch(siteURL('desk/card-notes.json'),{cache:'no-store'});
  return response.ok?await response.json() as Notes:null;
 })().catch(()=>null);
}

export default function OwnerNotes({id,language,stale}:{id:string;language:Language;stale?:string[]}){
 const [notes,setNotes]=useState<Notes|null>(null);
 useEffect(()=>{
  let active=true;
  loadNotes().then(rows=>{if(active)setNotes(rows)});
  return()=>{active=false};
 },[]);
 if(!notes||(!notes[id]?.length&&!stale?.length))return null;
 const words=cardWords(language);
 return <details key={id} className="card-more owner-notes">
  <summary>{words.notes}</summary>
  {stale?.length&&<p>{words.stale} · {stale.join(', ')}</p>}
  {notes[id]?.map((note,i)=><div className="fact" key={i}>
    {note.label&&<h4>{note.label}</h4>}
    <p style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{note.text}</p>
  </div>)}
 </details>;
}
