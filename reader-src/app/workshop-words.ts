import {localWords} from './languages';
import type {Language} from './i18n';
export const atPlay=(l:Language)=>{
 const t=(ru:string,pl:string,en:string,sv:string)=>({ru,pl,en,sv,be:ru,uk:ru})[l];
 const result={
  play:t('Игра','Gra','Play','Spel'),back:t('К рассказу','Do opowieści','Story','Berättelsen'),
  sec:t('с','s','s','s'),pause:t('Пауза','Pauza','Pause','Paus'),resume:t('Продолжить','Dalej','Resume','Fortsätt'),
  left:t('Влево','W lewo','Left','Vänster'),right:t('Вправо','W prawo','Right','Höger'),jump:t('Прыжок','Skok','Jump','Hoppa'),
  jumpInfo:t('Зажми стрелку и прыгай за пятёрками. С чемодана достанешь выше!','Trzymaj strzałkę i skacz po banknoty. Z walizki skoczysz wyżej!','Hold an arrow and jump for the bills. Jump from a trunk to reach higher!','Håll ned pilen och hoppa efter sedlarna. Från en koffert når du högre!'),
  goOn:t('Прыгни на чемодан, а с него ещё раз. Можно нажать прямо на купюру.','Wskocz na bagaż, a z niego wyżej. Skok na klawiaturze to spacja.','Jump onto a trunk, then jump again. Space to jump on a keyboard.','Hoppa upp på en koffert och hoppa igen. Mellanslag på tangentbordet.'),
  behind:t('Одна осталась за спиной!','Jedna została za tobą!','One behind you!','En kvar bakom dig!'),
  gust:t('Ветер меняется. Лови попутный порыв!','Wiatr się zmienia. Złap podmuch!','The wind shifts. Jump with the gust!','Vinden vänder. Hoppa i medvind!'),
  storm:t('Шторм','Sztorm','Storm','Storm'),calm:t('Тихая погода','Cisza','Calm sea','Lugnt väder'),
  got:t('Все пять!','Wszystkie pięć!','Got all five!','Alla fem!'),
  shore:t('Пароход у причала. За океаном тебя ждут свои. Последний отрезок пути — в трамвае.','Statek przy nabrzeżu. Rodzina już czeka. Jeszcze tylko tramwaj.','The ship is in. Your family is waiting. Just a streetcar ride to go.','Fartyget ligger vid kajen. Släkten väntar. Bara en spårvagnstur kvar.'),
  ride:t('Поехали!','Ruszamy!','All aboard!','Nu åker vi!'),
  bell:t('Звонок на ходу','Dzwonek w biegu','Ring for your stop','Ring i farten'),
  ring:t('Тебе машут красным платком. Дёрни шнур, когда платок будет чуть правее середины экрана. Трамвай ещё прокатится по инерции.','Wypatruj czerwonej chustki. Pociągnij za sznur na środku ekranu. Tramwaj potrzebuje czasu, żeby stanąć.','Look for a red scarf. Pull the cord as it reaches the middle of the screen. The car will coast before it stops.','Håll utkik efter en röd sjal. Dra i snöret mitt på skärmen. Vagnen rullar en bit till.'),
  early:t('Рановато! До дома ещё идти.','Za wcześnie! Jeszcze kawałek drogi.','Too soon! Still a walk to go.','Lite tidigt! En bit kvar.'),
  late:t('Промчались мимо! К дому придётся вернуться.','Za daleko! Trzeba będzie wrócić.','Sailed right past! You’ll have to walk back.','För långt! Du får gå tillbaka.'),
  knock:t('Остановились у самой двери. Тебя встречают на крыльце.','Tuż pod drzwiami! Już witają cię na ganku.','Right at the door. A hug on the steps!','Precis vid dörren. En kram på trappan!'),
  door:t('Войти в дом','Wejdź do domu','Go inside','Gå in'),walk:t('Дойти пешком','Pójdź pieszo','Walk home','Gå hem'),
  braking:t('Тормозим…','Hamujemy…','Slowing down…','Bromsar…'),pull:t('Дёрнуть за шнур','Pociągnij za sznur','Pull the cord','Dra i snöret'),
  marker:t('Гуди, когда платок пересечёт пунктир.','Zadzwoń, gdy chustka minie linię.','Ring as the scarf crosses the dotted line.','Ring när sjalen når strecket.'),
  stitch:t('Потайной карман','Ukryta kieszeń','A secret pocket','En hemlig ficka'),
  finger:t('Веди иголку пальцем по пунктиру. Сверху оставь вход для руки.','Prowadź igłę palcem po śladzie. Górę zostaw otwartą.','Trace the dots with your finger. Leave the top open for a hand!','Följ prickarna med fingret. Lämna öppet för handen upptill.'),
  needle:t('Стежок','Ścieg','Stitch','Stygn'),retry:t('Подхвати у иголки','Zacznij przy igle','Pick up at the needle','Börja vid nålen'),
  secret:t('Что спрячем внутри?','Co schowamy w środku?','What shall we hide inside?','Vad gömmer vi i fickan?'),
  shell:t('Ракушку','Muszlę','A shell','En snäcka'),whistle:t('Свисток','Gwizdek','A whistle','En visselpipa'),
  call:t('Фью-ить! Во дворе высунулись сразу пять носов. Через минуту снежки полетят прямо в окно.','Fiu! Pięć nosów wychyla się na podwórko. Zaraz w okno polecą śnieżki.','Tweet! Five noses poke out into the yard. Any minute now, snowballs will hit the window.','Fii! Fem näsor tittar ut på gården. Snart flyger snöbollarna mot rutan.'),
  listen:t('«Джо, а правда, что в ней слышно море? Покажи, как гудел твой пароход!»','„Joe, naprawdę słychać w niej morze? Pokaż, jak buczał twój statek!”','“Joe, can you really hear the sea in there? Make the sound your ship made!”','”Joe, hör man verkligen havet i den? Visa hur din båt tutade!”'),
  fitCoat:t('На примерку','Przymiarka','Try it on','Prova'),
  cutNow:t('Взять готовый крой','Weź gotowy wykrój','Use pre-cut pieces','Ta färdiga delar'),
  again:t('Сначала','Od nowa','Start over','Börja om'),undo:t('Стереть мел','Zetrzyj kredę','Rub out chalk','Sudda ut'),
  real:t('Семья','Rodzina','Family','Familjen'),tree:t('Дерево','Drzewo','Tree','Träd'),more:t('Играть дальше','Graj dalej','Play on','Spela vidare'),
  tailor:t('За столом портного','U krawca','At the tailor’s table','Vid skräddarbordet'),
  chalk:t('Разложи три выкройки на ткани. Выбери деталь и коснись клетки для её точки. Дырки обойди.','Rozłóż trzy wykroje. Wybierz część i pole dla kropki. Omiń dziury.','Fit three patterns on the cloth. Pick one and tap the square for its dot. Avoid the holes.','Lägg ut tre mönster. Välj del och tryck där punkten ska hamna. Undvik hålen.'),
  rotate:t('Повернуть','Obróć','Rotate','Vrid'),cut:t('Выкроить','Wytnij','Cut out','Klipp ut'),
  blocked:t('Здесь не помещается. Поверни выкройку или сдвинь её.','Nie mieści się. Obróć lub przesuń wykrój.','It won’t fit here. Turn the pattern or move it.','Den får inte plats. Vrid eller flytta mönstret.'),
  fit:t('Всё помещается! Ещё можно стереть мел.','Wszystko pasuje! Można jeszcze zetrzeć kredę.','It fits! You can still rub out the chalk.','Allt får plats! Du kan fortfarande sudda ut kritan.'),
  made:t('Пальто готово','Płaszcz gotowy','The coat is ready','Kappan är klar'),
  parts:[t('Спинка','Tył','Back','Rygg'),t('Левая полочка','Lewy przód','Left front','Vänster framstycke'),t('Правая полочка','Prawy przód','Right front','Höger framstycke')]
 };
 if(l!=='be'&&l!=='uk')return result;
 return localWords('workshop-words.atPlay',result,l);
};
