import {locales} from './languages';
import {inLanguage} from './reader-profile';
import type {Language} from './i18n';
import type {Row} from './tree/model';

const words = locales('keepsake.words',{
  ru: {source: 'Лист-источник', save: 'Сохранить', print: 'Сохранить для печати'},
  pl: {source: 'Karta źródłowa', save: 'Zapisz', print: 'Zapisz do druku'},
  en: {source: 'Source page', save: 'Save', print: 'Save for print'},
  sv: {source: 'Källsida', save: 'Spara', print: 'Spara för utskrift'},
});

export type Keepsake = {
  asset: string;
  owners: string[];
  sign?: {asset: string};
  caption: Row;
  description: Row;
  disclosure: Row;
  width?: number;
  height?: number;
  orig: {asset: string; credit: string; license: string};
};

export function KeepsakeFigure({item, language}: {item: Keepsake; language: Language}) {
  const label = words[language] || words.en;
  const caption = inLanguage(item.caption, language);
  return <figure className="keepsake">
    <img src={item.asset} width={item.width} height={item.height} alt={caption} loading="lazy"/>
    <figcaption>
      <strong>{caption}</strong>
      <p>{inLanguage(item.description, language)}</p>
      <p className="keepsake-disclosure">{inLanguage(item.disclosure, language)}</p>
      <div className="keepsake-actions">
        <a href={item.orig.asset} target="_blank" rel="noopener">{label.source}</a>
        <a href={item.asset} download>{item.asset.endsWith('.svg') ? label.print : label.save}</a>
      </div>
      <p className="keepsake-disclosure">{item.orig.credit} · {item.orig.license}</p>
    </figcaption>
  </figure>;
}
