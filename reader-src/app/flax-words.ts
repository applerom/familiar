import {localWords} from './languages';
import type {Language} from './i18n';

export function flaxWords(l:Language){
 const t=(ru:string,pl:string,en:string,sv:string)=>({ru,pl,en,sv,be:ru,uk:ru})[l];
 const result={
  sec:t('с','s','s','s'),
  race:t('Наперегонки с ласточкой','Wyścig z jaskółką','Race a swallow','Tävla med en svala'),
  again:t('Ещё гонку','Jeszcze raz','Race again','Tävla igen'),
  racing:t('Лови змеем девять порывов за 15 секунд. Веди его пальцем или стрелками.','Złap dziewięć podmuchów w 15 sekund. Steruj palcem lub strzałkami.','Catch nine gusts in 15 seconds. Steer with a finger or arrow keys.','Fånga nio vindar på 15 sekunder. Styr med fingret eller piltangenterna.'),
  victory:t('Ласточка позади! Брат просит ещё круг.','Jaskółka została w tyle! Brat prosi o jeszcze jedno okrążenie.','You beat the swallow! Your brother wants another round.','Du vann över svalan! Din bror vill ta ett varv till.'),
  flew:t('Ласточка успела раньше! Змей на повороте ещё летит по инерции.','Jaskółka była pierwsza! Latawiec nie skręca od razu.','The swallow won! Start each turn a little sooner.','Svalan vann! Sväng lite tidigare.'),
  title:[
   t('Лён пожелтел','Len już żółty','The flax is gold','Linet är gult'),
   t('На росу','Na rosę','Into the dew','Ut i daggen'),
   t('Роса за росой','Rosa za rosą','Morning dew','Morgondagg'),
   t('На солнышке','Na słońcu','In the sunshine','I solen'),
   t('Тук-тук!','Stuk, stuk!','Clack, clack!','Klapp, klapp!'),
   t('Щепки летят!','Lecą drzazgi!','Chips fly!','Flisorna flyger!'),
   t('Вертится веретено','Wrzeciono tańczy','Spin the spindle','Snurra sländan'),
   t('Лети, лети!','Leć, leć!','Up you go!','Flyg, flyg!')
  ],
  hint:[
   t('Потяни вверх, с корешками. Так волокна длиннее!','Pociągnij w górę, razem z korzeniami. Włókna będą dłuższe!','Pull up, roots and all. That keeps the fibres long!','Dra upp linet med rötterna. Då blir fibrerna långa!'),
   t('Разложи лён по траве. Утром выпадет роса.','Rozłóż len na trawie. Rano spadnie rosa.','Spread the flax on the grass. Dew will fall by morning.','Bred ut linet på gräset. I morgon kommer daggen.'),
   t('Переверни лён или подожди. На каждой стороне хватит двух капель.','Odwróć len albo poczekaj. Wystarczą po dwie krople na stronę.','Turn the flax or wait. Two drops on each side will do.','Vänd linet eller vänta. Två droppar på varje sida räcker.'),
   t('Подними лён в снопики. Пусть ветер высушит стебли.','Postaw snopeczki. Niech wiatr wysuszy łodygi.','Stand the bundles up. Let the wind dry the stems.','Res upp kärvarna. Låt vinden torka stjälkarna.'),
   t('Жми на ручку мялки. Слышишь, как хрустит стебель?','Naciśnij rączkę międlicy. Słyszysz, jak trzeszczy łodyga?','Push the handle down. Hear the woody stems crack?','Tryck ner bråkans handtag. Hör du hur stjälkarna knäcks?'),
   t('Проведи трепалом вниз. Выбей щепки из волокон!','Przesuń trzepak w dół. Wybij drzazgi z włókien!','Sweep the paddle down. Knock the chips out of the fibres!','Stryk skäktkniven nedåt. Slå bort flisorna ur fibrerna!'),
   t('Крути по кругу. Смотри, как волокна свиваются в нитку!','Zakręć wrzecionem. Widzisz, jak z włókien powstaje nitka?','Trace a circle. See the fibres twist into thread!','Rita en cirkel. Ser du hur fibrerna blir till tråd?'),
   t('Веди змея за золотым ветром!','Prowadź latawiec za złotym wiatrem!','Steer into the golden gusts!','Styr draken mot de gyllene vindpustarna!')
  ],
  action:[
   t('Тянуть','Wyciągnij','Pull up','Dra upp'),
   t('Расстелить','Rozłóż','Spread out','Bred ut'),
   t('Перевернуть','Odwróć','Turn over','Vänd'),
   t('Поднять','Podnieś','Lift','Res upp'),
   t('Нажать','Naciśnij','Press','Tryck'),
   t('Трепать','Trzep','Sweep','Stryk'),
   t('Крутить','Zakręć','Spin','Snurra'),
   t('Лови ветер!','Łap wiatr!','Catch it!','Fånga!')
  ],
  next:[
   t('На луг','Na łąkę','To the meadow','Till ängen'),'',
   t('Сушить','Suszymy','Dry it','Torka'),
   t('К мялке','Do międlicy','To the brake','Till bråkan'),
   t('Трепать','Do trzepania','Shake it out','Skäkta'),
   t('Прясть','Przędziemy','Spin','Spinn'),
   t('Запускать!','Puszczamy!','Let it fly!','Släpp upp!'),
   t('К брату','Do brata','To my brother','Till lillebror')
  ],
  done:[
   t('Смотри, какие длинные корешки!','Patrz, jakie długie korzonki!','Look at those long roots!','Vilka långa rötter!'),'',
   t('Теперь волокна легко отделятся от стебля.','Teraz włókna łatwo odejdą od łodygi.','Now the fibres will come away easily.','Nu lossnar fibrerna lätt.'),
   t('Сухие стебли шуршат!','Suche łodygi szeleszczą!','Hear those dry stalks rustle!','De torra stjälkarna prasslar!'),
   t('Стебель раскрошился, а волокна целы!','Łodygi popękały, włókna są całe!','The wood cracked. The fibres are still whole!','Stjälken sprack och fibrerna höll!'),
   t('Мягко, как волосы!','Miękkie jak włosy!','Soft as hair!','Mjukt som hår!'),
   t('Нитка крепкая! Брат уже бежит.','Mocna nitka! Brat już biegnie.','A strong thread! Here comes my brother.','Stadig tråd! Där kommer lillebror.'),
   t('«Гляди, ласточки!» — кричит брат.','„Patrz, jaskółki!” woła brat.','“Look, swallows!” calls my brother.','”Titta, svalor!” ropar lillebror.')
  ],
  turn:t('Другая сторона ещё сухая. Переверни!','Druga strona jest jeszcze sucha. Odwróć len!','The other side is still dry. Turn it over!','Andra sidan är ännu torr. Vänd linet!'),
  weak:t('Лён перележал. Скрутим нитку покрепче!','Len leżał za długo. Skręćmy mocniej!','The flax got too wet. Let’s twist it tighter!','Linet låg för länge. Vi får tvinna hårdare!'),
  twist:(n:number)=>n===5?t('Ещё виток?','Jeszcze raz?','One more spin?','Ett varv till?'):t('Уже можно лететь. Ещё два витка — и нитка крепче!','Już można lecieć. Jeszcze dwa obroty wzmocnią nitkę!','Ready to fly. Two more spins make it stronger!','Dags att flyga. Två varv till ger starkare tråd!'),
  wait:t('Оставить','Zostaw','Leave it','Vänta'),
  dew:t('Роса','Rosa','Dew','Dagg'),rain:t('Дождь','Deszcz','Rain','Regn'),
  side:t('Сторона','Strona','Side','Sida'),
  short:t('Пока держи пониже.','Na razie trzymaj niżej.','Keep it low for now.','Håll draken lite lägre.'),
  high:t('Нитка держит! Выше мельницы!','Nitka trzyma! Wyżej niż wiatrak!','It holds! Higher than the mill!','Tråden håller! Högre än kvarnen!'),
  wind:t('Ветер','Wiatr','Wind','Vind')
 };
 if(l!=='be'&&l!=='uk')return result;
 const translated=localWords('flax-words.flaxWords',result,l);
 translated.twist=n=>localWords(n===5?'flax-words.flaxWords.twist':'flax-words.flaxWords.twistMore',result.twist(n),l);
 return translated;
}
