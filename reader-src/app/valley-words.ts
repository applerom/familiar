import {localWords} from './languages';
import type {Language} from './i18n';
const dictionary=`house|Дом|Dom|Home|Hem
chapel|Часовня|Kaplica|Chapel|Kapell
mill|Мельница|Młyn|Windmill|Kvarn
bog|Гать|Grobla|Causeway|Vägbank
kiln|Угольщики|Węglarze|Charcoal camp|Kolmila
wood|Волчья поляна|Wilcza Polana|Wolf Glade|Varggläntan
raft|Сухой затон|Sucha Zatoka|Dry Creek|Torra viken
ferry|Перевоз|Przeprawa|Ferry|Färjan
fair|Торг|Targ|Fair|Marknad
hall|Усадьба|Dwór|Manor|Herrgård
days|Среда,Четверг,Пятница,Суббота,Воскресенье|Środa,Czwartek,Piątek,Sobota,Niedziela|Wednesday,Thursday,Friday,Saturday,Sunday|Onsdag,Torsdag,Fredag,Lördag,Söndag
turn|Ходы|Ruchy|Moves|Drag
day|День|Dzień|Day|Dag
move|Ход|Ruch|Move|Drag
coin|Гроши|Grosze|Pennies|Slantar
bread|Хлеб|Chleb|Bread|Bröd
start|В седло|Wsiadaj|Saddle up|Sitt upp
second|Суровая осень|Sroga jesień|Harsh autumn|Hård höst
tough|Меньше хлеба, гуще лес|Mniej chleba, gęstszy las|Less bread, denser woods|Mindre bröd, tätare skog
quest|Найди сестру до заката в пятницу|Znajdź siostrę do końca piątku|Find your sister by Friday night|Hitta din syster senast fredag kväll
walk|Вернитесь домой до конца субботы|Wróćcie przed końcem soboty|Get home by Saturday night|Kom hem före lördag kväll
last|Плот ушёл! Успей на Перевоз за два хода с утра.|Tratwa odpłynęła! Dotrzyj na przeprawę w dwóch ruchach od świtu.|The raft has left! Reach the ferry within two moves of dawn.|Flotten har gått! Nå färjan inom två drag från gryningen.
track|Успей к плоту в Сухом затоне до заката в пятницу|Dotrzyj do tratwy w Suchej Zatoce do piątku wieczorem|Reach the raft at Dry Creek by Friday night|Nå flotten i Torra viken före fredag natt
clue|Спроси у угольщиков про парня в красном поясе|Zapytaj węglarzy o chłopaka w czerwonym pasie|Ask the charcoal burners about the boy in the red sash|Fråga kolarna om pojken med det röda skärpet
goHome|Отвези бусы домой. Кто помог твоей сестре?|Zawieź korale do domu. Kto pomógł twojej siostrze?|Take the beads home. Who helped your sister?|Ta hem halsbandet. Vem hjälpte din syster?
chapelText|За рекой торгуют. На западе грохочет мельница. К югу от часовни конюх куёт подковы.|Za rzeką targ. Na zachodzie młyn. Na południu stajenny kuje podkowy.|The fair is across the river. Mill to the west. A groom hammers horseshoes south of the chapel.|Marknaden ligger på andra sidan ån. Kvarnen i väster. I söder smider stalldrängen hästskor.
bogText|Впереди дымят угольные кучи. Между досок зацепилась красная нитка.|Dymią kopce węgla. Między deskami czerwona nitka.|Smoke ahead. A thread of red wool caught between two planks.|Rök längre fram. En röd tråd mellan plankorna.
kilnText|Девушки тут не было. Одни плотогоны. На торгу каждого по имени знают.|Dziewczyny tu nie było. Sami flisacy. Na targu znają wszystkich po imieniu.|No girl here. Only rafters. They know every name at the fair.|Ingen flicka här. Bara flottare. På marknaden kan de alla namn.
ferryText|На тот берег грош. Назад даром, не бросать же тебя.|Na drugi brzeg grosz. Powrót za darmo, nie zostawię cię tam.|A penny to cross. Free ride back. I won’t leave you there.|En slant över. Gratis tillbaka. Jag lämnar dig inte där.
free|Я тебя помню. Садись, за проезд уплачено.|Pamiętam cię. Wsiadaj, już zapłacone.|I know you. Hop on, you’ve paid.|Jag minns dig. Hoppa ombord, du har betalat.
hallText|Кого сосчитали, того до весны не ищут. Коня подковать? Со следующего утра по пять ходов верхом.|Kogo policzą, tego do wiosny nie szukają. Podkuć konia? Od jutra po pięć ruchów konno.|Once they count you, nobody checks till spring. Shoe your horse? Five moves a day from tomorrow.|Den de räknat letar de inte efter förrän i vår. Ska jag sko hästen? Fem drag om dagen från i morgon.
shoe|Подковать коня|Podkuj konia|Shoe the horse|Sko hästen
loaf|Купить хлеб|Kup chleb|Buy bread|Köp bröd
buy|Выкупить бусы|Wykup korale|Redeem the beads|Lös ut halsbandet
millJob|Таскать мешки|Noś worki|Haul sacks|Bär säckar
fairJob|Разгрузить воз|Rozładuj wóz|Unload a wagon|Lasta av vagnen
kilnJob|Уложить дрова|Ułóż drewno|Stack logs|Stapla ved
paid|Плата за работу|Zapłata za pracę|Wages earned|Din lön
go|Ехать|Jedź|Ride|Rid
leave|Идти|Idź|Walk|Gå
row|Плыть домой|Płyń do domu|Row home|Ro hem
next|Следующая остановка|Następny przystanek|Next stop|Nästa stopp
night|Заночевать|Przenocuj|Make camp|Slå läger
dusk|До утра|Do rana|Rest until dawn|Vila till gryningen
bare|Голодная ночь. Завтра на два хода меньше.|Głodna noc. Jutro dwa ruchy mniej.|Hungry night. Two fewer moves tomorrow.|En hungrig natt. Två drag mindre i morgon.
trail|Обойти волка|Omiń wilka|Slip past the wolf|Förbi vargen
wolf|Дойди до флажка. Волк повторяет твой шаг. Ель и край его держат. Окажешься рядом — начинай заново.|Dotrzyj do flagi. Wilk powtarza twój krok. Zatrzyma go świerk lub brzeg. Gdy stanie obok, zaczniesz od nowa.|Reach the flag. The wolf mirrors every step. Block him with the spruce or the edge. Side by side? Start again.|Nå flaggan. Vargen härmar varje steg. En gran eller kanten stoppar den. Hamnar ni bredvid varandra börjar du om.
scare|Волк близко! Следующий испуг стоит ход.|Wilk blisko! Kolejny strach kosztuje ruch.|Too close! The next scare costs one move.|För nära! Nästa gång kostar det ett drag.
safe|Волк посторонился. Теперь тропа твоя.|Wilk odszedł. Ścieżka jest twoja.|The wolf steps aside. The path is yours.|Vargen viker undan. Stigen är din.
out|На карту|Na mapę|Back to map|Till kartan
sea|Оставить коня|Zastaw konia|Pledge the horse|Lämna hästen
home|Звать домой|Wracajmy|Call her home|Ta med henne hem
foot|Плот ждёт. Пешком до двух ходов в день.|Tratwa czeka. Pieszo do dwóch ruchów dziennie.|The raft waits. Up to two moves a day on foot.|Flotten väntar. Högst två drag om dagen till fots.
ride|Плот уйдёт. Возвращаемся верхом.|Tratwa odpłynie. Wracamy konno.|The raft leaves. Ride home together.|Flotten går. Rid hem tillsammans.
oath|Я уйду с первым плотом весной. Пообещай, что поможешь.|Wiosną ruszę pierwszą tratwą. Obiecaj, że mi pomożesz.|I’m going on the first raft in spring. Promise you’ll help me.|Jag tar vårens första flotte. Lova att hjälpa mig.
boat|Лодка ждёт. Один ход до дома.|Łódka czeka. Jeden ruch do domu.|Your boat is waiting. One move home.|Båten väntar. Ett drag hem.
long|Дорога через угольщиков|Drogą przez węglarzy|Road via the camp|Vägen via kolarnas läger
short|Тропа через лес|Leśna ścieżka|Forest trail|Skogsstig
miss|Шесть ложек мокрые. Одна сухая.|Sześć mokrych łyżek. Jedna sucha.|Six wet spoons. One dry.|Sex våta skedar. En torr.
missed|Время вышло|Czas minął|Out of time|Tiden är ute
seaEnd|До самого моря|Aż do morza|All the way to the sea|Ända till havet
homeEnd|Семеро за столом|Siedmioro przy stole|Seven at the table|Sju vid bordet
again|Начать заново|Zacznij od nowa|Start over|Börja om
retry|Вернуть утро|Cofnij do poranka|Rewind to morning|Tillbaka till morgonen
more|Продолжить|Kontynuuj|Continue|Fortsätt
tree|Открыть дерево|Otwórz drzewo|Family tree|Släktträd
rules|Как играть|Jak grać|How to play|Så spelar du
help|Выбери место и подтверди поездку. За ход проходишь один участок дороги или работаешь. Золотые точки ведут к цели, красные останутся на завтра.|Wskaż cel i potwierdź jazdę. Jeden ruch to odcinek drogi lub praca. Jasne kropki prowadzą do celu, czerwone zostają na jutro.|Choose a place and confirm. One move buys a stretch of road or a job. Light dots lead the way, red dots wait for tomorrow.|Välj ett mål och bekräfta. Ett drag räcker till en vägsträcka eller ett jobb. Ljusa punkter visar vägen, röda får vänta till i morgon.
food|На торгу, у мельника и у угольщиков платят по два гроша один раз. Вне дома за ночь уходит хлеб. Без хлеба утром потеряешь два хода. Дома запас пополняется.|Na targu, w młynie i u węglarzy zarobisz po dwa grosze, raz w każdym miejscu. Noc kosztuje chleb, bez niego tracisz dwa ruchy. W domu uzupełnisz zapasy.|Earn two pennies once each at the mill, fair and camp. A night out costs one bread. Without it you lose two moves next day. Refill at home.|Tjäna två slantar en gång vardera vid kvarnen, marknaden och kolmilan. En natt ute kostar ett bröd. Utan bröd förlorar du två drag nästa dag. Fyll på hemma.
camera|Приблизь карту колёсиком или двумя пальцами. Поверни правой кнопкой мыши. Нажми на портрет, чтобы найти себя.|Przybliż kółkiem lub dwoma palcami. Obracaj prawym przyciskiem. Portret wskaże twoją pozycję.|Zoom with the wheel or pinch. Right-drag to turn. Press the portrait to find yourself.|Zooma med hjulet eller två fingrar. Vrid med höger musknapp. Tryck på porträttet för att hitta dig själv.
all|Вся долина|Cała dolina|Whole valley|Hela dalen
noCoin|Нужен грош за переправу|Potrzeba grosza na przeprawę|A penny needed for the ferry|En slant behövs till färjan
found|А вот и плот! Канат опущу один раз. Забирай сестру.|Oto tratwa! Opuszczę linę raz. Zabieraj siostrę.|There’s the raft! I’ll lower the rope once. Get your sister.|Där är flotten! Jag sänker repet en gång. Hämta din syster.`;
export function words(l:Language):Record<string,string>{
 const i=Math.max(0,['ru','pl','en','sv'].indexOf(l))+1;
 return Object.fromEntries(dictionary.split('\n').map(line=>{
  const parts=line.split('|'),key=parts[0],path='valley-words.dictionary.'+key;
  return [key,key==='days'?localWords(path,parts[i].split(','),l).join(','):localWords(path,parts[i],l)];
 }));
}
