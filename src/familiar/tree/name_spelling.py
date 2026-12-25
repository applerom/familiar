"""Spelling conventions for making a stored reader form at the family's desk."""

import csv
import re
import unicodedata
from functools import cache
from pathlib import Path


LANGUAGES = ('ru', 'pl', 'en', 'sv', 'be', 'uk')
UNKNOWN = dict(zip(LANGUAGES, ('Имя не записано', 'Imienia nie zapisano',
                              'Name not recorded', 'Namnet är inte antecknat',
                              'Імя не запісана', 'Ім’я не записано')))

# Polish spellings and the Russian forms used for Polish-rooted given names.
# Extra columns are equivalents found in older readings and import spellings.
_EQUIVALENTS = """
Adam Адам
Agata Агата Агафия
Agnieszka Агнешка Агнесса
Aleksander Александр
Aleksandra Александра
Anastazja Анастасия Анастазия Nastazja Наста
Andrzej Андрей Анджей
Aniela Анеля
Anna Анна Anny Анны
Antoni Антон Антоний
Antonina Антонина
Apolonia Аполлония Аполония Апполония
Barbara Барбара Варвара
Bartłomiej Варфоломей Бартломей Bartlomiej
Bazyli Василий
Błażej Блажей Власий
Bolesław Болеслав Boleslaw
Bronisław Бронислав Bronislaw
Bronisława Бронислава Bronislawa
Brygida Бригида Брыгида Brygyda
Cecylia Цецилия
Czesław Чеслав Czeslaw
Daniel Даниил Данило Данила
Daria Дарья Дария
Dominik Доминик
Dorota Дорота
Dymitr Дмитрий Димитрий
Edward Эдвард Эдуард
Eliasz Илья
Elżbieta Елизавета Елисавета Elzbieta
Emilia Эмилия
Ewa Эва Ева Евка
Feliks Феликс
Felicjan Фелициан
Felicja Фелиция
Filip Филипп Филип
Franciszek Франциск Францишек Франц
Franciszka Франциска Францишка Франтишка
Gabriel Габриэль Гавриил
Grzegorz Григорий Григор Григоръ
Helena Елена Хелена Гелена
Hieronim Иероним
Ignacy Игнатий Игнаций Игнацы Игнат
Irena Ирена Ирина
Izabela Изабела
Jadwiga Ядвига
Jakub Якуб Яков Якуба
Jan Ян Иоанн Иван Янук
Janina Янина
Jerzy Ежи Юрий Георгий
Joanna Иоанна Иоганна Johanna
Józef Юзеф Иосиф Осип Jozef
Józefa Юзефа Jozefa
Julia Юлия Юля Yulia Julja
Justyna Юстина Юстына
Kajetan Каетан
Karol Кароль Карл
Karolina Каролина
Katarzyna Катажина Катерина Екатерина
Kazimierz Казимир Казимеж
Klara Клара
Konstancja Констанция
Konstanty Константин
Krystyna Кристина Крыся
Leon Леон
Leokadia Леокадия
Lidia Лидия
Lucja Люция
Łucja Луция
Ludwik Людвик Людвиг
Ludwika Людвика Ludowika
Łukasz Лукаш Лука Lukasz
Maciej Мацей Матвей
Magdalena Магдалена
Marcela Марцела Марцелла Марцеля Marcella
Marcin Мартин Марцин
Maria Мария Marysia Марыся Маша Marja
Marian Марьян Мариан
Marianna Марианна Марьянна Маріянна Maryanna
Marta Марта
Mateusz Матеуш Матей Матуш
Michał Михаил Михал Михайло Михась Michal
Michalina Михалина
Mieczysław Мечислав Mieczyslaw
Mikołaj Миколай Николай Mikolaj
Mirosław Мирослав Miroslaw
Mirosława Мирослава Miroslawa
Natalia Наталья Наталия Natalya
Onufry Онуфрий Ануфрий
Paweł Павел Pawel
Paulina Паулина Павлина
Petronela Петронела Петронелла Петронеля Петрунеля
Piotr Пётр Петр
Prakseda Пракседа
Paraskewa Параскева Параска
Regina Регина
Roman Роман
Romualda Ромуальда
Rozalia Розалия
Stanisław Станислав Stanislaw
Stanisława Станислава Stanislawa
Siergiej Сергей
Stefan Стефан Степан
Stefania Стефания
Szymon Шимон Сымон Симон Семён Сымона
Tadeusz Тадеуш Фаддей
Tekla Текля Фёкла Фекла
Teodor Теодор Тодор Феодор Фёдор
Teodora Теодора Феодора Тодора
Teodozja Феодосия
Teofila Теофила Теофиля Теофилия
Teresa Тереза
Tomasz Томаш Фома
Urszula Уршула Урсулла
Ulana Ульяна
Wacław Вацлав Waclaw
Wawrzyniec Лаврентий Вавжинец
Wiktor Виктор
Wiktoria Виктория Викторыя Wiktorya
Wincenty Викентий Винцентий
Wioletta Виолетта Violetta
Wit Вит
Witold Витольд
Władysław Владислав Wladyslaw
Włodzimierz Владимир Wlodzimierz
Zachariasz Захарий Захар
Zenon Зенон
Zofia Зофия Зофья София Соня
Zygmunt Зигмунт Сигизмунд
"""

_RU_TO_EN = dict(zip('абвгдежзийклмнопрстуфхцчшщъыьэюяё',
                    'a b v g d e zh z i y k l m n o p r s t u f kh ts ch sh shch - y - e yu ya yo'.split()))
_RU_TO_PL = _RU_TO_EN | dict(zip('вгёжйхцчшщлэюя',
                                'w g io ż j ch c cz sz szcz ł e ju ja'.split()))
_PL_TO_RU = dict(zip('abcdefghijklmnopqrstuvwxząćęłńóśźż',
                     'а б ц д э ф г х и й к л м н о п к р с т у в в кс з он ч эн л нь у сь зь ж'.split()))
_PL_TO_RU.update({'y': 'ы', 'ch': 'х', 'cz': 'ч', 'dz': 'дз', 'dź': 'дзь', 'dż': 'дж',
                  'sz': 'ш', 'szcz': 'щ', 'rz': 'ж', 'si': 'си', 'ci': 'ци',
                  'ia': 'я', 'ie': 'е', 'io': 'ё', 'iu': 'ю', 'ja': 'я', 'je': 'е',
                  'jo': 'ё', 'ju': 'ю', 'ni': 'ни', 'zi': 'зи'})
_PL_LETTERS = re.compile('|'.join(sorted(_PL_TO_RU, key=len, reverse=True)), re.IGNORECASE)
_CYRILLIC = re.compile(r'[\u0400-\u052f]')
_OLD = str.maketrans('іІѣѢѳѲѵѴўЎєЄїЇґҐ', 'иИеЕфФиИуУеЕиИгГ')


def cyrillic(value):
    return bool(_CYRILLIC.search(value))


def modern(value):
    return re.sub(r'[ъЪ]\b', '', unicodedata.normalize('NFC', value).translate(_OLD))


def _case(source, target):
    return target[:1].upper() + target[1:] if source[:1].isupper() else target


def transliterate(value, language):
    if language in ('be', 'uk'):
        return value if cyrillic(value) else transliterate(value, 'ru')
    value = modern(value)
    if language == 'ru':
        value = re.sub(r'l(?=[bcdfghjklmnprstvwz]|\b)', lambda m: _case(m[0], 'ль'), value,
                       flags=re.IGNORECASE)
        converted = _PL_LETTERS.sub(lambda m: _case(m[0], _PL_TO_RU[m[0].lower()]), value)
        return re.sub(r'([жшчщ])ы', r'\1и', converted, flags=re.IGNORECASE)
    table = _RU_TO_PL if language == 'pl' else _RU_TO_EN
    result = []
    for i, char in enumerate(value):
        ch = char.lower()
        after = value[i + 1:i + 2].lower()
        before = value[i - 1:i].lower()
        letters = table.get(ch, ch)
        if language == 'pl' and ch == 'л' and after in {'е', 'ё', 'и', 'ь', 'ю', 'я'}:
            letters = 'l'
        if ch in {'ъ', 'ь'}:
            letters = ''
        if ch == 'е' and (not before or not before.isalpha() or before in 'аеиоуыэюяёъь'):
            letters = 'je' if language == 'pl' else 'ye'
        elif language == 'pl' and ch in {'е', 'ё', 'ю', 'я'} and before and before in 'бвгдзклмнпрстфх':
            letters = {'е': 'e' if before in 'йл' else 'ie', 'ё': 'io', 'ю': 'iu', 'я': 'ia'}[ch]
        result.append(_case(char, letters))
    return ''.join(result)


EQUIVALENTS = {modern(form).casefold(): (pl, ru) for line in _EQUIVALENTS.strip().splitlines()
               for pl, ru, *aliases in [line.split()] for form in (pl, ru, *aliases)}


@cache
def given_table():
    table = {}
    with Path(__file__).with_name('given-names.tsv').open(encoding='utf-8-sig') as file:
        for row in csv.DictReader(file, delimiter='\t'):
            for key in ('ru', 'pl'):
                if row[key]:
                    table.setdefault((row[key].casefold(), row.get('tradition', '')), row)
    return table


def given_row(value, tradition=''):
    key = value.casefold()
    if key == 'johanna':
        key = 'joanna'
    return given_table().get((key, tradition)) or given_table().get((key, ''))


def local_given(value, language, tradition='', *, alternate=''):
    def one(name):
        row = given_row(name, tradition)
        return row and row.get(language)

    def word(match):
        spelling = match[0]
        pair = EQUIVALENTS.get(spelling.casefold())
        return one(spelling) or (pair and one(pair[1])) or transliterate(spelling, language)

    if value in UNKNOWN.values():
        return UNKNOWN[language]
    return one(value) or one(alternate) or re.sub(r'[^\W\d_]+', word, value)


def given_form(value, language, *, polish=False):
    """Keep Polish forms in Latin-script languages. Transliterate unmapped names."""
    if language in ('be', 'uk'):
        return local_given(value, language, 'pl' if polish else '')

    def word(spelling):
        if polish and (pair := EQUIVALENTS.get(modern(spelling).casefold())):
            return pair[1] if language == 'ru' else pair[0]
        if cyrillic(spelling) != (language == 'ru'):
            return transliterate(spelling, language)
        return modern(spelling)

    return re.sub(r'[^\W\d_]+', lambda m: word(m[0]), value)
