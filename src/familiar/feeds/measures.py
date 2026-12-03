"""Find historical amounts in the authored story, for the scenarist to weigh."""
import re

from familiar.instance.gate import boundary

from .builder import read
from .rhythm import text
from .service import folders
from .studio import Sources, chapter_strips


# A quantity must govern a named unit. Years, ages and head counts have no such unit.
# Keep metric distances and weights out; land areas often still need a comparison.
DIGITS = r'(?:\d{1,3}(?:[ \u00a0\u202f]\d{3})+|\d+)(?:[.,]\d+)?'
NUMBER_WORD = (
    r'од(?:ин|на|но|ну|ного|ной)|дв(?:а|е|ух)|тр(?:и|[её]х)|четыр(?:е|[её]х)|'
    r'(?:пят|шест|сем|восем|девят|десят|\w+надцат|двадцат|тридцат)[ьи]|'
    r'сорока?|(?:пять|шесть|семь|восемь)десят|(?:пяти|шести|семи|восьми)десяти|девяност[ао]|'
    r'двести|триста|четыреста|\w+сот|сто|ста|сотн(?:я|ю|и|ен)|полтор[аы]|'
    r'тыс(?:\.|яч(?:а|у|и)?)|миллион(?:а|ов)?|'
    r'one|two|three|four|five|six|seven|eight|nine|ten|half|'
    r'jeden|jedna|jedną|dwa|dwie|trzy|cztery|pięć|sześć|siedem|osiem|dziewięć|dziesięć|pół|'
    r'en|ett|två|tre|fyra|fem|sex|sju|åtta|nio|tio|halv(?:a|t)?'
)
UNIT = (
    r'в[её]рст(?:а|ы|у|е|ой|ою|ам|ами|ах)?|сажен(?:ь|и|ей|ям|ями|ях)|'
    r'аршин(?:а|ов|у|е|ом|ами|ах)?|десятин(?:а|ы|у|е|ой|ою|ам|ами|ах)?|'
    r'гектар(?:а|ов|у|е|ом|ам|ами|ах)?|акр(?:а|ов|у|е|ом|ам|ами|ах)?|'
    r'морг(?:а|ов|у|е|ом|ам|ами|ах)?|волок(?:а|и|у|е|ой|ою|ам|ами|ах)?|сот(?:ка|ки|ок|ку|кам|ками|ках)|'
    r'(?:кв\.|квадратн(?:ые|ых|ая|ой|ую))\s+сажен(?:ь|и|ей)|'
    r'пуд(?:а|ов|у|е|ом|ами|ах)?|центнер(?:а|ов|у|е|ом|ами|ах)?|'
    r'руб(?:л(?:ь|я|ей|ю|ём|ем|ям|ями|ях)|\.)|коп(?:е(?:йка|йки|ек|йку|йкой|йкам|йками|йках)|\b\.?)|'
    r'грош(?:а|ей|и|у|ами)?|злот(?:ый|ых|ого|ыми|ые|ому|ым)|'
    r'карбован(?:ец|ца|цев|ців|ці|ц[а-я]+)|доллар(?:а|ов|у|ами)?|'
    r'марк(?:а|и|у|ами)|марок|рейхсмар(?:ок|к[а-я]+)|талер(?:а|ов)?|'
    r'versts?|sazhens?|arshins?|des[sy]atinas?|poods?|hectares?|acres?|'
    r'rou?bles?|kope(?:ck|k)s?|thalers?|zlotys?|złot(?:y|ych|e|ego|ymi)|zł|grosz(?:e|y)?|'
    r'wiorst(?:a|y|ę|ach)?|dziesięcin(?:a|y|ę)?|sąż(?:ni|nie|eń)|pud(?:y|ów)?|'
    r'hektar(?:a|y|ów|ach)?|m[oó]rg(?:a|i|ów|ach)?|wł[oó]k(?:a|i|ę|ach)?|włók|'
    r'rubl(?:er|ar|i|e|a|ach)?|kopiej(?:ka|ki|ek)|mark(?:i|ów|er)?|dollar(?:s|ów)?'
)
QUANTITY = rf'(?:{DIGITS}|(?:{NUMBER_WORD}))(?:\s+(?:{NUMBER_WORD})){{0,3}}'
AMOUNT = re.compile(
    rf'(?<!\w)(?:{QUANTITY}(?:(?:\s*[-–—]\s*|\s+до\s+){QUANTITY})?\s*|пол[- ]?)(?:{UNIT})(?!\w)|'
    rf'(?<!\w)[$₽]\s*{DIGITS}|(?<!\w){DIGITS}\s*₽', re.IGNORECASE,
)
# A lowercase word or another amount after a dot can continue a sentence ("12 руб. в месяц").
SENTENCES = re.compile(r'\n+|(?<=[.!?])[^\S\n]+(?=[«“"(]*[A-ZА-ЯЁĄĆĘŁŃÓŚŹŻÅÄÖ])')


def story(source, field, language):
    blocks = source.get('prose', {}).get(field)
    if blocks is None:
        yield text(source.get(field), language)
    else:
        for block in blocks:
            yield text(block['text'], language)
            if 'otherwise' in block:
                yield text(block['otherwise']['text'], language)


def telling(chapter, language):
    for field in ('title', 'text', 'text_kids', 'ask', 'more'):
        for passage in story(chapter, field, language):
            yield {'text_kids': 'kids', 'ask': 'kids', 'more': 'more'}.get(field, 'story'), passage
    for field in ('title', 'text'):
        yield 'kids', text(chapter.get('kids', {}).get(field), language)
    for box in chapter.get('extras', []) + chapter.get('variants', []):
        for field in ('title', 'text', 'kids', 'more'):
            yield {'kids': 'kids', 'more': 'more'}.get(field, 'story'), text(box.get(field), language)


def strip_telling(chapter, assemblies, language):
    yield 'story', chapter['title']
    for tag, item, _ in chapter['flow']:
        if tag == 'T':
            yield 'story', item
        elif tag == 'D':
            if item['kind'] == 'assembly':
                spec = assemblies.get(item['key'], {})
                for field in ('ask', 'after', 'difference'):
                    yield 'kids', text(spec.get(field), language)
            else:
                yield 'kids', item['ask']
    for field in ('kids', 'ask', 'more'):
        yield ('more' if field == 'more' else 'kids'), chapter.get(field, '')
    for box in chapter.get('extras', []) + chapter.get('variants', []):
        for field in ('title', 'text', 'kids', 'more'):
            passage = box.get(field, '')
            yield {'kids': 'kids', 'more': 'more'}.get(field, 'story'), (
                '\n'.join(passage) if field == 'text' else passage)


@boundary('diagnostic')
def inventory(instance, feed=None):
    for folder in folders(instance, feed):
        studio, sources = folder / 'studio', Sources(instance, None)
        strips = (studio / 'chapters').is_dir()
        chapters = (chapter_strips(sources, studio, sources.json(studio / 'import.json', {}))
                    if strips else read(folder / 'chapters.json', []))
        if strips and not chapters:
            strips, chapters = False, read(folder / 'chapters.json', [])
        assemblies = sources.json(folder / 'play.json', {}).get('assemblies', {}) if strips else {}
        matches = []
        for chapter in chapters:
            passages = (strip_telling(chapter, assemblies, instance.source_language) if strips
                        else telling(chapter, instance.source_language))
            for layer, passage in passages:
                for sentence in SENTENCES.split(passage):
                    if amounts := [m[0] for m in AMOUNT.finditer(sentence)]:
                        matches.append({'chapter': chapter['id'], 'layer': layer,
                                        'sentence': sentence.strip(), 'amounts': amounts})
        yield {'feed': folder.name, 'chapters': len(chapters),
               'count': sum(len(row['amounts']) for row in matches), 'matches': matches}
