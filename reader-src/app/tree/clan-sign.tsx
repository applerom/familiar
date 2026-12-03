import {useEffect, useRef} from 'react';
import type {Feed} from '../feed';
import {KeepsakeFigure, type Keepsake} from '../keepsake';
import type {Language} from '../i18n';
import {inLanguage} from '../reader-profile';
import {clanKey, type Model} from './model';

export type ClanSign = {
  feed: string;
  line: string;
  at: string;
  name: string;
  asset: string;
  arms?: Keepsake;
};

export function clanSigns(feeds: Feed[], language: Language): ClanSign[] {
  return feeds.flatMap(feed => {
    if (!feed.sign_at || !feed.chapters.length) return [];
    const arms = feed.chapters.flatMap(chapter => chapter.keepsakes || []).find(item => item.sign);
    const asset = arms?.sign?.asset || feed.poster?.sign?.asset;
    return asset ? [{
      feed: feed.id, line: clanKey(feed.line || ''), at: feed.sign_at,
      name: inLanguage(feed.title, language), asset, arms,
    }] : [];
  });
}

export function signForLine(signs: ClanSign[], model: Model, id: string) {
  const person = model.info[id];
  if (!person) return;
  const surname = clanKey(person.surnameKey);
  const form = clanKey(person.clanSurname || '');
  return signs.find(sign => sign.feed === person.clan || !!sign.line && (sign.line === surname || sign.line === form));
}

export function ClanSignButton({sign, open}: {
  sign: ClanSign; open: (sign: ClanSign) => void;
}) {
  return <button type="button" className="clan-sign"
    aria-label={sign.name} title={sign.name} onClick={() => open(sign)}>
    <img className={sign.arms ? 'clan-arms' : 'clan-mark'} src={sign.asset} alt="" draggable={false}/>
  </button>;
}

export function ClanArms({item, language, close, read, closeLabel, readLabel}: {
  item: Keepsake; language: Language; close: () => void; read: () => void;
  closeLabel: string; readLabel: string;
}) {
  const box = useRef<HTMLDialogElement>(null);
  useEffect(() => { box.current?.showModal(); }, []);
  return <dialog ref={box} className="clan-arms-dialog" aria-label={inLanguage(item.caption, language)}
    onClose={close}>
    <div className="clan-arms-bar">
      <button type="button" onClick={read}>{readLabel} →</button>
      <button type="button" aria-label={closeLabel} onClick={() => box.current?.close()}>×</button>
    </div>
    <KeepsakeFigure item={item} language={language}/>
  </dialog>;
}
