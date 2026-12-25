import {useEffect,useLayoutEffect,useRef,useState} from 'react';
import {inLanguage} from './reader-profile';
import {useMute} from './play';
import type {Feed} from './feed';
import type {Language} from './i18n';
import {playMeadow,type Caption} from './meadow-game';
import './meadow.css';

type Props={feed:Feed;step:number;language:Language;back:string};
export default function Meadow({feed,step,language,back}:Props){
 const ep=feed.chapters[step].game!.episode!;
 const t=(k:string)=>inLanguage(ep.lines?.[k],language);
 const stage=useRef<HTMLDialogElement>(null),game=useRef<ReturnType<typeof playMeadow>>(undefined);
 const [v,set]=useState<Caption>(),[mute,toggle]=useMute();
 useLayoutEffect(()=>{
  const el=stage.current!;el.showModal();el.focus({preventScroll:true});
  const play=playMeadow(el,ep.meadow!,t,language,set);
  game.current=play;
  return ()=>{play.free();el.close()};
 },[ep,language]);
 useEffect(()=>game.current?.mute(mute),[mute,ep,language]);
 return <dialog ref={stage} className="meadow" aria-label={t('title')} data-part={v?.phase}
  onCancel={e=>{e.preventDefault();location.href=back}}>
  <canvas/><canvas/><canvas/>
  <div className="mw-weather" aria-hidden="true"><canvas/><canvas/><div/><canvas/><div/></div>
  <canvas/>
  <div className="mw-shade"/>
  <header>
   <a href={back} aria-label={t('return')} title={t('return')}>
    <svg viewBox="0 0 24 24"><path d="M15 5l-7 7 7 7"/></svg>
   </a>
   <small>{v?.place}</small>
   <button aria-pressed={mute} aria-label={t(mute?'sound':'mute')} onClick={e=>{toggle();e.currentTarget.blur();stage.current?.focus()}}>
    <svg viewBox="0 0 24 24"><path d={mute?'M3 9h4l5-4v14l-5-4H3ZM16 9l6 6m0-6-6 6':'M3 9h4l5-4v14l-5-4H3ZM16 9q3 3 0 6m3-9q6 6 0 12'}/></svg>
   </button>
  </header>
  {v&&<>
   <div className="mw-words" aria-live="polite">
    {v.phase==='count'&&v.sub===t('call')&&<p>{v.sub}</p>}
    <strong>{v.title}</strong>
    {v.sub&&v.sub!==t('call')&&<p>{v.sub}</p>}
    {v.date&&<small>{v.date}</small>}
   </div>
   <div className="mw-foot">
    {v.hint&&<p>{v.hint}</p>}
    {v.phase==='open'&&<a className="mw-end" href={back}>{t('closing')}</a>}
    {v.actions.length>0&&<div>{v.actions.map(id=>id==='return'?<a key={id} href={back}>{t(id)} →</a>:
      <button key={id} data-action={id} onClick={()=>game.current?.action(id)}>{t(id)}</button>)}</div>}
   </div>
  </>}
 </dialog>;
}
