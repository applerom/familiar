import {expect, test} from 'bun:test';
import {shareChapter} from './feed';
import {localizeGraph} from './localize';

test('a line heading follows the card while a story title and a supplied translation stay as written', () => {
  const people = {a: {namePresentation: {birthSurnameByLanguage: {en: 'Pike', ru: 'Пайк'}}}};
  const line = {line: 'Pike', sign_at: 'a', title: {en: 'Pike line'}};
  const feeds = [line, {...line, title: {en: 'A river'}}, {...line, title: {...line.title, ru: 'Наша семья'}}];
  expect(localizeGraph({people, feeds}, 'ru').feeds.map((f: any) => f.title.ru))
    .toEqual(['Род Пайк', undefined, 'Наша семья']);
  expect(line.title).toEqual({en: 'Pike line'});
});

test('a shared chapter link carries only its destination', async () => {
  const savedLocation = Object.getOwnPropertyDescriptor(globalThis, 'location');
  const savedShare = Object.getOwnPropertyDescriptor(navigator, 'share');
  const sent: ShareData[] = [];
  Object.defineProperty(globalThis, 'location', {configurable: true, value: new URL(
    'https://reader.example/desk/?session=private#me=p-daniel')});
  Object.defineProperty(navigator, 'share', {configurable: true, value: (data: ShareData) => sent.push(data)});
  try {
    await shareChapter('ferrolho&me=p-daniel', 2);
    expect(sent).toEqual([{url: 'https://reader.example/desk/#feed=ferrolho%26me%3Dp-daniel&step=3'}]);
  } finally {
    if (savedLocation) Object.defineProperty(globalThis, 'location', savedLocation);
    else Reflect.deleteProperty(globalThis, 'location');
    if (savedShare) Object.defineProperty(navigator, 'share', savedShare);
    else Reflect.deleteProperty(navigator, 'share');
  }
});
