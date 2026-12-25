import type {ReactNode} from 'react';

const address = /https:\/\/[^\s<>()\[\]«»“”…"']+/g;
const vgd = /((?:форум )?ВГД),\s*$/i;

/** Render existing prose as text with ordinary external links. */
export function proseLinks(text: string, plain: (text: string) => ReactNode = part => part): ReactNode {
  const parts: ReactNode[] = [];
  let end = 0;
  for (const match of text.matchAll(address)) {
    const href = match[0].replace(/[.,;:!?]+$/, '');
    let url: URL;
    try { url = new URL(href); } catch { continue; }
    if (url.username || url.password) continue;

    const before = text.slice(end, match.index);
    const venue = url.hostname === 'forum.vgd.ru' ? vgd.exec(before) : null;
    const label = venue?.[1] ?? (url.hostname === 't.me' ? 'Telegram' : url.hostname.replace(/^www\./, ''));
    parts.push(plain(venue ? before.slice(0, venue.index) : before),
      <a key={match.index} href={href} target="_blank" rel="noopener noreferrer">{label}</a>);
    end = match.index + href.length;
  }
  return end ? [...parts, plain(text.slice(end))] : plain(text);
}
