"""Measure the reading order in the family's source language."""
import copy
import re
from collections import Counter, defaultdict
from itertools import groupby
from statistics import median

from .flow import drafts


SETTINGS = {
    'words': ('max_words', 'chapter words'),
    'paragraph': ('max_paragraph_words', 'paragraph length'),
    'run': ('max_text_run', 'consecutive paragraphs'),
    'beats': ('min_look_do', 'visual or interactive beats'),
    'kids': ('max_kids_words', "children's text length"),
    'quiet': ('max_no_do_run', 'consecutive chapters without an activity'),
}
COLUMNS = ('words', 'characters', 'kids', 'paragraphs', 'look', 'do', 'frame', 'run', 'speech')
WORDS = re.compile(r"[^\W_]+(?:[’'\-][^\W_]+)*")


# Opening quote marks and dialogue dashes are cues. Apostrophes and in-word
# dashes are ordinary prose, and quoted terms still need a reader's judgement.
SPEECH = re.compile(r'["“«„]|(?m:^\s*[—–]\s+)')
CHAPTER_PARAGRAPHS = (4, 7)
CHAPTER_CHARACTERS = 1200


# These cues invite a reading. Date and name patterns deliberately count mentions.
YEAR_ALLOWANCE = 2
YEAR = re.compile(r"\b[12]\d{3}\b")
DAY = r"(?:0?[1-9]|[12]\d|3[01])"
MONTH = r"(?:0?[1-9]|1[0-2])"
DATE = re.compile(
    rf"(?<![\d./-])[12]\d{{3}}-{MONTH}-{DAY}(?!\d)|"
    rf"(?<![\d./-])(?:{DAY}\.{MONTH}|{MONTH}/{DAY})(?!\d)"
    rf"(?:[./](?:[12]\d{{3}}|\d{{2}})(?!\d))?(?![./]\d)"
)
EN_MONTH = (
    r"Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?"
)
RU_MONTH = (
    r"января|февраля|марта|апреля|мая|июня|июля|августа|"
    r"сентября|октября|ноября|декабря"
)
UNITS_EN = (
    r"(?:(?:rifle|guards|infantry|cavalry|artillery|armou?red|airborne|tank|"
    r"reserve|engineer|motorized|motorised)\s+)*"
    r"(?:regiment|battalion|brigade|division|corps|army|infantry|artillery|"
    r"company|squadron|battery|fleet|platoon)"
)
UNITS_RU = (
    r"(?:(?:стрелков|гвардейск|танков|кавалерийск|артиллерийск|десантн|запасн)\w+\s+)*"
    r"(?:полк\w*|батальон\w*|бригад\w*|дивизи\w*|корпус\w*|арми\w*|рот[аеуы]|"
    r"эскадрон\w*|эскадриль\w*|батаре[еяию]\w*|взвод\w*|воинск\w+\s+част[ьи])"
)
INSTITUTIONS_EN = (
    r"(?:(?:field|military|general)\s+)?hospital|school|infirmary|clinic|prison|camp|orphanage|"
    r"factory|plant|station|office|ward|shelter"
)
INSTITUTIONS_RU = (
    r"(?:военн\w+\s+)?(?:эвако|воен)?госпитал\w*|больниц\w*|школ\w*|поликлиник\w*|"
    r"лазарет\w*|лагер[ьяюе]\w*|тюрьм\w*|детдом\w*|завод\w*|фабрик\w*|"
    r"училищ\w*|интернат\w*|отделени\w*|станци\w*"
)
PROSE_COLUMNS = {
    'title': 'Relative title',
    'dates': 'Day & month',
    'years': 'Years over two',
    'units': 'Numbered military units',
    'institutions': 'Numbered institutions',
    'paper': 'Paper introductions',
    'memory': 'Memory attribution',
    'absence': 'Stated gaps',
}


def numbered(nouns, ordinal, marker):
    return rf"\b\d+{ordinal}\s+(?:{nouns})\b|\b(?:{nouns})\s+(?:(?:{marker})\s*)?\d+\b"


CUES = {
    'en': {
        'dates': (rf"\b(?:{EN_MONTH})\.?\s+{DAY}(?:st|nd|rd|th)?\b|"
                  rf"\b{DAY}(?:st|nd|rd|th)?\s+(?:of\s+)?(?:{EN_MONTH})\b"),
        'units': numbered(UNITS_EN, r"(?:st|nd|rd|th)", r"No\.?|Number|[#№]"),
        'institutions': numbered(INSTITUTIONS_EN, r"(?:st|nd|rd|th)", r"No\.?|Number|[#№]"),
        'title': r"\w[\s,]+\b(?:that|who|whom|whose|which|where|when)\s+\w",
        'paper': (
            r"^\s*(?:look\s*[:,]|(?:look at|take a look at|let['’]s look at|read|see|here is|here['’]s)\s+"
            r"(?:this|the)\s+(?:entry|line|row|name|age|signature)\b)|"
            r"\b(?:look at|here is|here's|this is)\s+(?:this|the|a|his|her|their)\s+"
            r"(?:paper|form|card|list|page|record|certificate)\b|"
            r"\b(?:paper|form|card|list|register|certificate|entry|record)\s+"
            r"(?:says|answers|shows|gives|names|notes|lists|records|carries|links|showed|"
            r"carried|linked|had|named|listed|recorded)\b|"
            r"\b(?:room|a column|a field|a box)\s+in\s+(?:the|this)\s+(?:printed\s+)?"
            r"(?:form|register|record|card)\b|"
            r"\b(?:there (?:is|was)|look for)\s+(?:a|the)\s+(?:line|entry)\s+"
            r"(?:about|for|on)\b|\b(?:drew up|filled in|filled out)\s+(?:a|the)\s+"
            r"(?:form|card|list|register)\b"
        ),
        'memory': (
            r"\b(?:according to|by|from|in)\s+(?:the|his|her|their|our)?\s*"
            r"(?:family(?:['’]s)?\s+(?:account|memory|story|recollection)|"
            r"(?:family['’]s|his|her|their|our)\s+(?:memory|account|recollection))\b|"
            r"\b(?:family|mother|father|grandmother|grandfather|she|he|they)\s+"
            r"(?:still\s+)?(?:remembers?|remembered|recalls?|recalled)\b|"
            r"\b(?:remembered|recalled)\s+(?:that|how)\b|"
            r"\bas (?:the|his|her|their) family tells it\b"
        ),
        'absence': (
            r"\b(?:nothing (?:more |else )?(?:is|was) known|(?:we|the family) (?:do not|don['’]t) know|"
            r"it (?:is|was) (?:not known|unknown)|remains? unknown)\b|"
            r"\b(?:(?:the )?(?:papers|records) (?:do not|don['’]t) (?:say|tell|show)|"
            r"no (?:paper|record|document) (?:says|tells|shows|survives|records))\b"
        ),
    },
    'ru': {
        'dates': rf"\b{DAY}(?:-(?:е|го|му))?\s+(?:{RU_MONTH})\b",
        'units': numbered(UNITS_RU, r"(?:-[а-яё]+)?", r"№|номер"),
        'institutions': numbered(INSTITUTIONS_RU, r"(?:-[а-яё]+)?", r"№|номер"),
        'title': r"\w[,\s]+\b(?:котор\w+|чей|чь[яёиею]\w*|где|куда|откуда|когда)\s+\w",
        'paper': (
            r"^\s*(?:посмотр(?:и|ите|им)|взглян(?:и|ите|ем))\s*[:,]|"
            r"\b(?:вот|посмотр(?:и|ите|им) на|взглян(?:и|ите|ем) на)\s+(?:эт[уо]\s+|этот\s+|эта\s+)?"
            r"(?:бумаг\w*|справк\w*|бланк\w*|спис\w*|запис\w*|карточк\w*|формуляр\w*|"
            r"строк\w*|подпис\w*|имя|возраст\w*|фамили\w*)\b|"
            r"\b(?:бумаг[аи]|справк[аи]|запись|бланк|список|документ|ведомость|карточка)\s+"
            r"(?:показыва\w*|называ\w*|соединя\w*|связыва\w*|связал[аио]?|"
            r"отвеча\w*|подтвержда\w*|содерж\w*)\b|"
            r"\bв\s+(?:(?:поздней|этой|этой же)\s+)?(?:справк[еи]|бумаг[еи]|записи|"
            r"списке|бланке|карточке|графе)\b[^.!?]*\b"
            r"(?:стоял[аио]?|записан[аоы]?|записали|назван[аоы]?|оставил[аио]?|"
            r"остал(?:ся|ась|ось|ись)|есть строка)\b|"
            r"\b(?:составил[аи]?|заполнил[аи]?)\s+(?:список|бланк|карточку)\b"
        ),
        'memory': (
            r"\b(?:по (?:воспоминаниям|памяти|рассказам?|словам)|"
            r"в семейн(?:ой памяти|ых преданиях|ом рассказе)|"
            r"(?:семья|родные|он|она|бабушка|дедушка)\s+(?:ещ[её]\s+)?"
            r"(?:помнил[аи]?|помнят|помнит|вспоминал[аи]?|вспоминает)|"
            r"запомнил[аи]?)\b"
        ),
        'absence': (
            r"\b(?:неизвестно|ничего (?:больше |более )?не известно|(?:мы|семья) не знаем?|"
            r"(?:бумаги|документы|записи) не (?:говорят|сообщают|указывают)|"
            r"не сохранил(?:ось|ась|ись|ся)\s+"
            r"(?:бумаг\w*|запис\w*|документ\w*|сведени\w*))\b"
        ),
    },
}
CUES = {
    language: {key: re.compile(pattern, re.I) for key, pattern in patterns.items()}
    for language, patterns in CUES.items()
}
SENTENCES = re.compile(r"(?<=[.!?])\s+|\n+")


def prose_counts(paragraphs, kids, title, language, *, kids_title=''):
    cues = CUES.get(language.lower().split('-')[0], {})

    def count(layer, heading):
        sentences = [sentence for p in layer for sentence in SENTENCES.split(p)]
        counts = {'dates': sum(len(DATE.findall(p)) for p in layer),
                  'years': max(0, sum(len(YEAR.findall(p)) for p in layer) - YEAR_ALLOWANCE)}
        if 'title' in cues:
            counts['title'] = int(bool(cues['title'].search(heading)))
        for key in ('dates', 'units', 'institutions'):
            if key in cues:
                counts[key] = counts.get(key, 0) + sum(len(cues[key].findall(p)) for p in layer)
        for key in ('paper', 'memory', 'absence'):
            if key in cues:
                counts[key] = sum(bool(cues[key].search(sentence)) for sentence in sentences)
        return counts

    return {'story': count(paragraphs, title), 'kids': count([kids], kids_title)}


def story_counts(paragraphs, kids, strip, *, title, language, kids_title=''):
    paragraphs = [p.strip() for p in paragraphs if p.strip()]
    lengths = [len(WORDS.findall(p)) for p in paragraphs]
    runs = (sum(1 for _ in group) for is_text, group in groupby(
        beat == 'text' for beat in strip if beat != 'do') if is_text)
    return {
        'words': sum(lengths), 'characters': sum(map(len, paragraphs)),
        'kids': len(WORDS.findall(kids)), 'paragraphs': len(paragraphs),
        'paragraph': max(lengths, default=0), 'run': max(runs, default=0),
        'speech': sum(len(SPEECH.findall(p)) for p in [*paragraphs, kids]),
        'prose': prose_counts(paragraphs, kids, title, language, kids_title=kids_title),
    }


def text(value, language):
    if isinstance(value, dict):
        value = value.get(language)
    return str(value) if value is not None else ''


def chapter_strip(chapter, language, feed):
    paragraphs = re.split(r'\n{2,}', text(chapter.get('text'), language))
    figures = chapter.get('figures', [])
    records = chapter.get('records', [])
    placed = defaultdict(list)
    for beat in chapter.get('flow', []):
        if type(beat.get('after')) is int and -1 <= beat['after'] < len(paragraphs):
            placed[beat['after']].append(beat)
    activities = [beat['do'] for beats in placed.values() for beat in beats if 'do' in beat]
    moved = {(item['kind'], item['key']) for item in activities
             if item.get('game') or item.get('picture')}
    shown_figures, shown_records = set(), set()

    def picture(image):
        if image:
            yield 'look'
            visible = image.get('ours') or image
            for kind in ('spots', 'pano'):
                if visible.get(kind) and (kind, visible.get('asset')) not in moved:
                    yield 'do'

    strip = list(picture(chapter.get('picture')))
    for index in range(-1, len(paragraphs)):
        if index >= 0 and paragraphs[index].strip():
            strip.append('text')
        for beat in placed[index]:
            if index >= 0 and type(beat.get('figure')) is int and 0 <= beat['figure'] < len(figures):
                shown_figures.add(beat['figure'])
                strip.extend(picture(figures[beat['figure']]))
            if index >= 0 and type(beat.get('record')) is int and 0 <= beat['record'] < len(records):
                shown_records.add(beat['record'])
                strip.append('look')
            if beat.get('placeholder', {}).get('ratio'):
                strip.append('frame')
            if (activity := beat.get('do')) and (activity.get('game') or activity.get('picture') or activity.get('assembly')):
                strip.append('do')
    if chapter.get('game') and ('game', f"{feed}/{chapter['id']}") not in moved:
        strip.append('do')
    for index, image in enumerate(figures):
        if index not in shown_figures:
            strip.extend(picture(image))
    strip.extend(['look'] * (len(records) - len(shown_records)))
    block = chapter.get('kids') or {}
    kids = block.get('text') or chapter.get('text_kids')
    counts = Counter(strip)
    has_cut = any(type(beat.get('record')) is int and 0 <= beat['record'] < len(records)
                  and records[beat['record']].get('kind') != 'index'
                  for beat in chapter.get('flow', []))
    title = text(chapter.get('title'), language) or chapter['id']
    return {'id': chapter['id'], 'title': title, 'paper_cut': has_cut,
            **story_counts(paragraphs, text(kids, language), strip, title=title, language=language,
                           kids_title=text(block.get('title'), language)),
            **{k: counts[k] for k in ('look', 'do', 'frame')}, 'strip': strip}


def measure(instance, feed, registry):
    from familiar.checks.engine import _known_people
    from familiar.reader.experiences import play

    feed = copy.deepcopy(feed)
    play(instance, {'feeds': [feed]})
    language = instance.source_language
    people = _known_people(instance)
    names = set()
    for person in people.values():
        names.update(text(value, language) for value in (person.get('name'), person.get('treeName')))
        for name in person.get('names', []):
            if name and name.get('given') and name.get('surname'):
                names.update((f"{name['given']} {name['surname']}", f"{name['surname']} {name['given']}"))
    patterns = sorted({r'\s+'.join(map(re.escape, name.split())) for name in names if len(name.split()) > 1})
    person_name = re.compile(r'(?<!\w)(?:' + '|'.join(patterns) + r')(?!\w)', re.I) if patterns else None
    rows = []
    for chapter in feed['chapters']:
        row = chapter_strip(chapter, language, feed['id'])
        blocks = chapter.get('_prose', {}).get('text', [])
        opening = next((p for p in re.split(r'\n{2,}', text(chapter.get('text'), language)) if p.strip()), '')
        first = next((block for block in blocks if text(block.get('text'), language).strip()), {})
        row['opening_person'] = bool(people.keys() & set(first.get('people', []))
                                     or person_name and person_name.search(opening))
        rows.append(row)
    return rows, notes_for_rows(registry, 'feed:' + feed['id'], rows)


def notes_for_rows(registry, scope, rows):
    limits = {key: registry.resolve_setting('story.' + setting, scope).value
              for key, (setting, _) in SETTINGS.items()}
    warnings = []
    quiet = 0
    for row in rows:
        for key in ('words', 'paragraph', 'run', 'kids'):
            if row[key] > limits[key]:
                warnings.append((row['id'], key, f'{row[key]} > {limits[key]}'))
        low, high = CHAPTER_PARAGRAPHS
        if not low <= row['paragraphs'] <= high:
            warnings.append((row['id'], 'paragraphs', f"{row['paragraphs']}, aim {low}–{high}"))
        if row['characters'] > CHAPTER_CHARACTERS:
            warnings.append((row['id'], 'characters', f"{row['characters']}, aim for about {CHAPTER_CHARACTERS}"))
        if row['speech']:
            warnings.append((row['id'], 'speech', str(row['speech'])))
        beats = row['look'] + row['do'] + row['frame']
        if beats < limits['beats']:
            warnings.append((row['id'], 'beats', f"{beats} < {limits['beats']}"))
        quiet = 0 if row['do'] else quiet + 1
        if quiet > limits['quiet']:
            warnings.append((row['id'], 'quiet', f"{quiet} > {limits['quiet']}"))
    return warnings


def report(rows, warnings, *, feed_counts=False):
    def line(values):
        return '| ' + ' | '.join(map(str, values)) + ' |'

    lines = ['Notes for the writer. The story can take its own pace.']
    if feed_counts:
        lines.extend((f"Chapters naming a person from the family tree in the first paragraph: {sum(row['opening_person'] for row in rows)}/{len(rows)}",
                      f"Chapters with a paper cut (R:): {sum(row['paper_cut'] for row in rows)}/{len(rows)}"))
    labels = {key: label for key, (_, label) in SETTINGS.items()}
    labels.update(characters='chapter characters', paragraphs='chapter paragraphs',
                  speech='speech marks in story and children’s text')
    lines.extend(f'{chapter}: {labels[key]} ({value})' for chapter, key, value in warnings)
    lines.append('')
    lines.extend([line(('Chapter', 'Words', 'Characters', 'Kids words', 'Paragraphs', 'Look', 'Do', 'Frames', 'Text run', 'Speech marks')),
                  line(['---'] * (len(COLUMNS) + 1))])
    lines.extend(line([row['id'], *(row[key] for key in COLUMNS)]) for row in rows)
    lines.append(line(['Median', *(f'{median(row[key] for row in rows):g}' if rows else '–' for key in COLUMNS)]))
    lines.extend(('', 'Prose cues by chapter. Each pair gives story / children. '
                      'A shared title counts in the story. '
                      'A dash means no pattern for the source language.',
                  line(('Chapter', *PROSE_COLUMNS.values())),
                  line(['---'] * (len(PROSE_COLUMNS) + 1))))

    def cue(value):
        return '–' if value is None else str(value)

    for row in rows:
        prose = row['prose']
        lines.append(line((row['id'],
                           *(f"{cue(prose['story'].get(key))} / {cue(prose['kids'].get(key))}"
                             for key in PROSE_COLUMNS))))
    return '\n'.join(lines)


def advice(feed, rows, warnings):
    notes = len(warnings)
    pending = len(drafts([feed]))
    return (f"Rhythm · {len(rows)} chapters · {notes} notes for the writer"
            + (f" (familiar feed rhythm {feed['id']})" if notes else '')
            + (f" · {pending} chapters with home-only draft frames" if pending else ''))
