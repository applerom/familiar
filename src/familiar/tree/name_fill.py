"""Prepare missing reader names on explicit request, without rewriting name evidence."""

import re
from dataclasses import dataclass

from familiar.instance.gate import boundary, fixed_inputs

from .builder import _build, read_json
from .name_spelling import EQUIVALENTS, UNKNOWN, cyrillic, given_form, modern, transliterate
from .surnames import clan_key, decisions, gender_form, is_woman, shown_first


_MAIDEN = re.compile(r'\s+(?:z d\.|z domu|née|född|ур\.|урождённая)\s+|\s+z\s+', re.IGNORECASE)
_ROLES = re.compile(r'^.*?\b(?:сын(?:овья)?|сестра|сестры|дочь|дочеры|жена|мать|теща)\b\s*[:\]]?\s+', re.IGNORECASE)
_DECORATION = re.compile(r'\s*\([^)]*\)|\s+·.*$|\s+[·,]?\d{4}.*$|,\s*(?:жена|вдова|муж)\s+.*$', re.IGNORECASE)
_UNKNOWN = {v.casefold() for v in UNKNOWN.values()} | {'имя не указано', 'без имени'}


def clean(value):
    value = _DECORATION.sub('', value or '')
    value = re.sub(r'\[(?:имя|отчество)\b[^]]*\]', '', value, flags=re.IGNORECASE)
    # Language-specific letters belong to the reading until its target is known.
    return ' '.join(value.split()).strip(' ,;:')


def split(value):
    value = clean(value)
    if not value or value.casefold() in _UNKNOWN or not any(c.isalpha() for c in value):
        return '', ''
    reading = _ROLES.sub('', value).strip('[] ')
    reading = re.sub(r'\s+вновь рожден$', '', reading, flags=re.IGNORECASE)
    parts = reading.split()
    if len(parts) == 1 or all(modern(part).casefold() in EQUIVALENTS for part in parts):
        return reading, ''
    if parts[0].casefold() in {'племянник', 'выхованец'}:
        parts = parts[1:]
    if len(parts) < 2:
        return ' '.join(parts), ''
    return parts[0], parts[-1]


@dataclass
class Parts:
    given: str
    surname: str
    maiden: str
    married: list


def person_parts(person):
    shown = person.get('namePresentation', {})
    title = clean(shown.get('display') or person.get('name'))
    head, *maiden_phrase = _MAIDEN.split(title, maxsplit=1)
    display_given, display_surname = split(head)
    first = next((n for n in shown_first(person) if n.get('given') or n.get('surname')), {})
    given, surname = clean(first.get('given')), clean(first.get('surname'))
    if not surname:
        given, surname = split(given)
    if given.endswith(' ' + surname) and surname:
        given = given.removesuffix(' ' + surname)
    patronymic = clean(first.get('patronymic'))
    if patronymic:
        given = given.removesuffix(' ' + patronymic)
    given = display_given if not given or shown.get('decided') else given
    birth = next((n['surname'] for n in person.get('names', []) if n.get('type') == 'birth' and n.get('surname')), '')
    maiden = clean(shown.get('maidenSurname') or birth or (maiden_phrase[0] if maiden_phrase else ''))
    married = list(dict.fromkeys(clean(n.get('married_name') or (n.get('surname') if n.get('type') == 'married' else ''))
                                  for n in person.get('names', [])))
    married = [s for s in married if s]
    if maiden_phrase:
        married_title = display_surname or split(person.get('treeName'))[1]
        if married_title and married_title != maiden:
            married.append(married_title)
    if maiden and display_surname and clan_key(maiden) != clan_key(display_surname) and shown.get('isWife'):
        married.append(display_surname)
    surname = maiden or surname or display_surname
    if not given and clean(person.get('name')).casefold() in _UNKNOWN:
        surname = ''
    if not maiden and first.get('type') == 'married':
        surname = ''
    return Parts(given, surname, maiden, list(dict.fromkeys(married)))


def surname_form(value, language, *, feminine=False):
    if not value:
        return ''
    if language in ('be', 'uk'):
        return transliterate(value, language)
    if cyrillic(value) and language != 'ru':
        if language != 'pl' and value.casefold().endswith(('ский', 'цкий')):
            return transliterate(value[:-2], language) + 'y'
        if language == 'pl' and value.casefold().endswith(('ский', 'цкий')):
            return transliterate(value[:-1], language)
    if language == 'ru' and not cyrillic(value):
        endings = {'ska': 'ская', 'cka': 'цкая'} if feminine else {'ski': 'ский', 'cki': 'цкий'}
        for ending, russian in endings.items():
            if value.casefold().endswith(ending):
                return transliterate(value[:-len(ending)], language) + russian
    return transliterate(value, language) if cyrillic(value) != (language == 'ru') else modern(value)


def spouse_index(graph):
    result = {}

    def add(a, b):
        if a in graph['people'] and b in graph['people'] and a != b:
            partners = result.setdefault(a, [])
            if b not in partners:
                partners.append(b)

    for row in graph.get('families', []):
        if row.get('status') not in {'rejected', 'disproved'}:
            add(row.get('wife'), row.get('husband'))
    for row in graph.get('associations', []):
        if row.get('type') == 'spouse' and row.get('status') not in {'rejected', 'disproved'}:
            add(row.get('from'), row.get('to'))
            add(row.get('to'), row.get('from'))
    return result


def fill(graph, metadata, saved, languages, *, parts=None, surname_forms=surname_form):
    """Keep saved fields and populate gaps. Family editing may supply exact spellings first."""
    people = graph['people']
    if parts is None:
        parts = {pid: person_parts(p) for pid, p in people.items()}
    spouses = spouse_index(graph)
    clans = {row['id']: row for row in decisions(metadata)}
    for row in clans.values():
        local = row.setdefault('by_language', {})
        for language in languages:
            if language not in local:
                base = gender_form(row['form'], 'm')
                masc = surname_forms(base, language)
                fem = surname_forms(gender_form(base, 'f'), language, feminine=True)
                local[language] = masc if masc == fem else {'masculine': masc, 'feminine': fem}
    for pid, person in people.items():
        row = saved.setdefault(pid, {})
        forms = row.setdefault('forms', {})
        if all(language in forms for language in languages):
            continue
        part = parts[pid]
        clan = clans.get(person.get('surnameDisplay', {}).get('clan'), {})
        local = person.get('namePresentation', {}).get('byLanguage', {})
        polish = row.get('language') == 'pl' or ('language' not in row and (
            bool(clan and not cyrillic(clan['form'])) or not cyrillic(part.given) and part.given.casefold() in EQUIVALENTS))
        woman = is_woman(person)
        matches = {clan_key(parts[spouse].surname): spouse for spouse in spouses.get(pid, ()) if parts[spouse].surname}
        married = row.get('marriages', {})
        if woman and not married:
            for surname in part.married:
                spouse = matches.get(clan_key(surname))
                if not spouse and len(spouses.get(pid, ())) == 1:
                    spouse = spouses[pid][0]
                married.setdefault(spouse or '', {}).update({lang: surname_forms(surname, lang, feminine=True)
                                                              for lang in languages})
            if married:
                row['marriages'] = married
        for language in languages:
            if language in forms:
                continue
            given = given_form(part.given, language, polish=polish)
            source = local.get(language)
            if isinstance(source, str):
                local_given, _ = split(_MAIDEN.split(source, maxsplit=1)[0])
                if local_given and cyrillic(local_given) == (language in ('ru', 'be', 'uk')):
                    given = local_given
            surname = part.surname
            if not part.maiden and surname in part.married:
                surname = ''
            form = {'given': given, 'origin': 'generated'}
            if not clan:
                form['surname'] = surname_forms(surname, language, feminine=woman)
            if not (given or surname or clan):
                form['given'] = UNKNOWN.get(language, UNKNOWN['en'])
            forms[language] = form
    return saved


@boundary('diagnostic')
def save_missing(instance):
    from familiar.instance.edition import apply as edition
    from familiar.instance.writer import mutate

    paths = instance.path('reader_names'), instance.path('tree_metadata')
    expected = {p: p.read_bytes() for p in paths if p.is_file()}
    with fixed_inputs():
        from .surnames import apply as surnames
        graph = _build(instance)
        edition(instance, graph)
        saved, metadata = (read_json(p, {}) for p in paths)
        surnames(instance, graph, metadata)
        before = sum(len(row.get('forms', {})) for row in saved.values())
        from .reader_names import family_table
        _, spellings, _ = family_table(instance)

        def surname(value, language, *, feminine=False):
            local = spellings.get((value.casefold(), feminine), {})
            return local.get(language) or surname_form(value, language, feminine=feminine)

        fill(graph, metadata, saved, instance.languages, surname_forms=surname)
    made = sum(len(row['forms']) for row in saved.values()) - before
    changes = {p: value for p, value in zip(paths, (saved, metadata))
               if (read_json(p, {}) != value if p in expected else bool(value))}
    if changes:
        mutate(instance, changes, exclusive=changes.keys() - expected.keys(),
               expect={p: expected[p] for p in changes if p in expected})
    return {'people': len(graph['people']), 'generated': made}


@boundary('diagnostic')
def set_name(instance, pid, language, given=None, surname=None, spouse=None):
    from familiar.instance.writer import mutate

    if language not in instance.reader_languages or given is None and surname is None:
        raise ValueError('Choose a reader language and supply a given name or surname')
    if spouse and (given is not None or not surname or not surname.strip()):
        raise ValueError('Supply only a nonempty surname for this marriage')
    path = instance.path('reader_names')
    expected = path.read_bytes()
    saved = read_json(path, {})
    graph = _build(instance)
    aliases = graph.get('identityAliases', {})
    pid = aliases.get(pid, pid)
    if pid not in graph['people'] or not saved.get(pid, {}).get('forms'):
        raise ValueError('Unknown person or reader form. Run tree names fill for a new card.')
    row = saved[pid]
    if spouse:
        spouse = aliases.get(spouse, spouse)
        if spouse not in spouse_index(graph).get(pid, ()):
            raise ValueError('This spouse is not joined to the person in the tree')
        row.setdefault('marriages', {}).setdefault(spouse, {})[language] = surname.strip()
    else:
        form = row['forms'].setdefault(language, {})
        if given is not None:
            form['given'] = given.strip()
        if surname is not None:
            form['surname'] = surname.strip()
        form['origin'] = 'edited'
    mutate(instance, {path: saved}, expect={path: expected})
    return {'person': pid, 'language': language, **row}
