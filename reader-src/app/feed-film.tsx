import {locales} from './languages';
import {useEffect, useRef, useState} from 'react';
import {flushSync} from 'react-dom';
import type {Language} from './i18n';
import {inLanguage} from './reader-profile';
import type {Row} from './tree/model';

const words = locales('feed-film.words',{
  ru: {play: 'Смотреть фильм', close: 'Закрыть фильм', sound: 'Включить звук', mute: 'Выключить звук', share: 'Отправить', save: 'Сохранить MP4', frames: 'Кадры и музыка'},
  pl: {play: 'Odtwórz film', close: 'Zamknij film', sound: 'Włącz dźwięk', mute: 'Wyłącz dźwięk', share: 'Udostępnij', save: 'Zapisz MP4', frames: 'Ujęcia i muzyka'},
  en: {play: 'Play film', close: 'Close film', sound: 'Turn sound on', mute: 'Turn sound off', share: 'Share', save: 'Save MP4', frames: 'Frames and music'},
  sv: {play: 'Spela filmen', close: 'Stäng filmen', sound: 'Slå på ljudet', mute: 'Stäng av ljudet', share: 'Dela', save: 'Spara MP4', frames: 'Bilder och musik'},
});

type Credit = {title: string; holder: string; license: string; note?: string; url?: string};
export type FeedFilm = {asset: string; caption: Row; shareable?: boolean; shareTitle?: Row; shareText?: Row; frames: (Credit & {at: number})[]; music: Credit[]};

function Credits({credits}: {credits: Credit[]}) {
  return <ul>{credits.map(({title, holder, license, note, url}, index) => <li key={index}>
    <strong>{url ? <a href={url} target="_blank" rel="noopener noreferrer">{title}</a> : title}</strong>
    <span>{holder} · {license}{note && `. ${note}`}</span>
  </li>)}</ul>;
}

const linkedFilm = () => new URLSearchParams(location.hash.slice(1)).get('film');

export function FilmPlayer({id, film, poster, title, language}: {id: string; film: FeedFilm; poster: string; title: string; language: Language}) {
  const label = words[language] || words.en;
  const [open, setOpen] = useState(() => linkedFilm() === id);
  const [muted, setMuted] = useState(true);
  const [prepared, setPrepared] = useState<{asset: string; file: File}>();
  const video = useRef<HTMLVideoElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const download = useRef<HTMLAnchorElement>(null);
  const fileName = film.asset.split('/').pop() || 'film.mp4';
  const caption = inLanguage(film.caption, language);
  const shareable = film.shareable === true;
  const shareFile = shareable && prepared?.asset === film.asset ? prepared.file : undefined;

  useEffect(() => {
    function reveal() {
      if (linkedFilm() === id) setOpen(true);
    }
    addEventListener('hashchange', reveal);
    return () => removeEventListener('hashchange', reveal);
  }, [id]);

  useEffect(() => {
    if (!open) return;
    const frame = requestAnimationFrame(() => video.current?.scrollIntoView({block: 'start'}));
    return () => cancelAnimationFrame(frame);
  }, [open]);

  useEffect(() => {
    setPrepared(undefined);
    if (!shareable || !open || !navigator.share || !navigator.canShare?.({files: [new File([''], fileName, {type: 'video/mp4'})]})) return;
    const request = new AbortController();
    fetch(film.asset, {signal: request.signal})
      .then(reply => reply.ok ? reply.blob() : Promise.reject())
      .then(blob => {
        if (!request.signal.aborted) setPrepared({asset: film.asset, file: new File([blob], fileName, {type: 'video/mp4'})});
      })
      .catch(() => {}); // The download remains available if a share file cannot be prepared.
    return () => request.abort();
  }, [shareable, open, film.asset, fileName]);

  // A tap on the poster asks for the film with its voice: start it with sound
  // inside the tap, and fall back to silent playback where the browser refuses.
  function start() {
    flushSync(() => { setMuted(false); setOpen(true); });
    const player = video.current;
    player?.play().catch(() => {
      player.muted = true;
      player.play().catch(() => {});
    });
  }

  function close() {
    setOpen(false);
    setMuted(true);
    requestAnimationFrame(() => trigger.current?.focus());
  }

  function toggleSound() {
    if (video.current) video.current.muted = !video.current.muted;
  }

  async function share() {
    if (!shareFile) return;
    const text = inLanguage(film.shareText, language);
    const shareTitle = inLanguage(film.shareTitle, language);
    const data = {files: [shareFile], ...(shareTitle ? {title: shareTitle} : {}), ...(text ? {text} : {})};
    try {
      await navigator.share(data);
    } catch (error) {
      if (error?.name !== 'AbortError') download.current?.click();
    }
  }

  if (!open) return <button ref={trigger} className="feed-poster-frame feed-film-play" type="button"
    aria-label={`${label.play}: ${title}`} onClick={start}>
    <img src={poster} alt=""/>
    <span aria-hidden="true">▶</span>
  </button>;

  return <div className="feed-film">
    <video ref={video} src={film.asset} poster={poster} autoPlay playsInline controls controlsList={shareable ? undefined : 'nodownload'} muted={muted}
      aria-label={title} onVolumeChange={event => setMuted(event.currentTarget.muted)}
      onKeyDown={event => { if (event.key === 'Escape') close(); }}/>
    <p>{caption}</p>
    <div className="feed-film-actions">
      <button type="button" onClick={toggleSound}>{muted ? label.sound : label.mute}</button>
      {shareFile && <button type="button" onClick={share}>{label.share}</button>}
      {shareable && <a ref={download} href={film.asset} download={fileName}>{label.save}</a>}
      <button type="button" onClick={close}>{label.close}</button>
    </div>
    <details><summary>{label.frames}</summary><Credits credits={[...film.frames, ...film.music]}/></details>
  </div>;
}
