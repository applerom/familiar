'use client';
import {feedbackEnabled} from '../reader-profile';
import {useEffect,useState} from 'react';
import {translations,type Language} from '../i18n';
export default function Feedback({subject='',language,kind='correction',finding,label}:{subject?:string;language:Language;kind?:string;finding?:string;label?:string}){
 const t=translations[language];
 const [ready,setReady]=useState(!!(window as any).familiarDeskOpen);
 useEffect(()=>{const loaded=()=>setReady(true);document.addEventListener('familiar-desk-ready',loaded);if((window as any).familiarDeskOpen)loaded();return()=>document.removeEventListener('familiar-desk-ready',loaded)},[]);
 if(!feedbackEnabled())return null;
 const [person,fact]=subject.split(':fact:');
 const location=fact||finding;
 const open=()=>document.dispatchEvent(new CustomEvent('familiar-feedback-open',{detail:{
  kind:subject?kind:'remark',...(subject?{subject,person,screen:'person'}:{}),...(location?{finding:location}:{})
 }}));
 return <button className="link" disabled={!ready} onClick={open}>{label||(kind==='name_person'?t.namePerson:t.knowAction)}</button>
}
