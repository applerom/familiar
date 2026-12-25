# START_MODULE_CONTRACT: MOD-TREE-READER-NAMES
# PURPOSE: Compose the family's saved reader name in each language and marriage.
# PRD_REF: docs/PRD.md#FORMS
# INVARIANTS:
# - reader forms and clan spellings never change attributed names or readings [review: engine lead]
# - missing forms are written only on an explicit edit; a build fills display gaps in memory [review: engine lead]
# CHANGES_WITH:
# - MOD-TREE-SURNAMES
# - MOD-PUBLICATION
# :END_MODULE_CONTRACT

import csv
import re
from functools import lru_cache

from familiar.instance.gate import shared

from .builder import read_json
from .name_spelling import EQUIVALENTS, LANGUAGES, cyrillic, given_form, given_row, local_given, transliterate
from .surnames import gender_form, is_woman


def _family_rows(graph, rows):
    aliases = graph.get('identityAliases', {})
    resolved = {}
    for pid, row in rows.items():
        target = aliases.get(pid, pid)
        if target == pid or target not in resolved:
            resolved[target] = row
    return resolved


def _clan_form(clans, clan, language, feminine):
    value = clans.get(clan, {}).get(language, '')
    if isinstance(value, dict):
        return value.get('feminine' if feminine else 'masculine', '')
    return gender_form(value, 'f' if feminine else 'm', language)


def family_table(instance):
    """Index the family's spellings. Only the matching name can reach a reader."""
    def read():
        path = instance.path('name_table')
        surnames, places = {}, {}
        if not path.is_file():
            return (), surnames, places
        with path.open(encoding='utf-8-sig', newline='') as file:
            table = csv.DictReader(file, delimiter='\t')
            languages = tuple(lang for lang in LANGUAGES if lang in (table.fieldnames or ()))
            for row in table:
                forms = {lang: row[lang].strip() for lang in languages if row.get(lang)}
                if row['kind'] == 'place':
                    for spelling in forms.values():
                        places.setdefault(spelling, forms)
                elif row['kind'] in ('surname', 'clan'):
                    parts = {lang: text.split(' / ') for lang, text in forms.items()}
                    for sex in (0, 1):
                        names = {lang: pair[min(sex, len(pair)-1)] for lang, pair in parts.items()}
                        for spelling in names.values():
                            surnames.setdefault((spelling.casefold(), bool(sex)), names)
        return tuple(lang for lang in languages if lang in ('be', 'uk')), surnames, places
    return shared(instance, 'family-name-table', read)


def _home_name(person, forms, original):
    """Only name evidence from home, never a spelling difference between two acts."""
    shown = person.get('namePresentation', {})
    given = forms.get('ru', {}).get('given', '')
    for name in person.get('names', []):
        if name.get('type') in ('nickname', 'home') and name.get('given'):
            return name['given']
    if not (shown.get('decided') and forms.get('ru', {}).get('origin') == 'edited'):
        return ''
    # Parentheses after a surname can name a household. Only the given field
    # can attest a home name. Some family notes identify a child by a parent
    # after a separator. Never copy that relationship into the name.
    first = next((n.get('given') for n in person.get('names', []) if n.get('type') == 'as-written'), '')
    first, _, note = (first or '').partition(' · ')
    if not original and not (note == shown.get('note') and re.match(r'^(сын|дочь|реб[её]нок) ', note)):
        return ''
    variants = re.split(r'\s*[,()]\s*', first)
    return ', '.join(dict.fromkeys(part for part in variants
                                   if part != given and re.fullmatch(r'[А-ЯЁІЎЄЇҐ][а-яёіўєїґ’\'-]+', part)))


def apply(instance, graph, metadata, *, fallbacks=None):
    rows = shared(instance, 'reader-name-input', lambda: read_json(instance.path('reader_names'), {}))
    _, spellings, _ = family_table(instance)
    languages = instance.reader_languages
    if not rows and not spellings and len(languages) == 1:
        return
    clans = {row['id']: row.get('by_language', {}) for row in metadata.get('surname_forms', [])}
    aliases = graph.get('identityAliases', {})
    saved = _family_rows(graph, rows)

    nearest = {'be': 'ru', 'uk': 'ru', 'en': 'pl', 'sv': 'pl'}

    def surname(pid, forms, clan, language, female, edited=()):
        def stored(lang):
            return forms[lang] if lang in forms else _clan_form(clans, clan, lang, female)

        if language in edited:
            return forms[language]
        bases = [stored(lang) for lang in dict.fromkeys(('ru', 'pl', instance.source_language, *forms))]
        base = next((value for value in bases if value), '')
        local = next((row for value in bases if value and (row := spellings.get((value.casefold(), female), {}))), {})
        if language in local:
            return local[language]
        from .name_fill import surname_form

        def native(lang):
            if lang in edited:
                return forms[lang]
            return local.get(lang) or stored(lang) or surname_form(base, lang, feminine=female)

        if source := nearest.get(language):
            value = native(source)
            if value and fallbacks is not None:
                fallbacks.setdefault(pid, set()).add((language, value))
            return value
        return native(language)

    for pid, person in graph['people'].items():
        if person.get('placeholder'):
            continue
        row = saved.get(pid, {})
        forms = row.get('forms', {})
        shown = person.setdefault('namePresentation', {})
        woman = is_woman(person)
        clan = row.get('clan', person.get('surnameDisplay', {}).get('clan'))
        marriages = {
            aliases.get(spouse, spouse): {
                language: value for language in languages
                if (value := surname(pid, parts, parts.get('clan'), language, True))
            }
            for spouse, parts in row.get('marriages', {}).items()
        }
        default = marriages.get(aliases.get(row.get('default_spouse'), row.get('default_spouse')))
        if default is None:
            default = next(iter(marriages.values()), {})
        titles, birth_names, given_names, birth_surnames = {}, {}, {}, {}
        original = graph.get('cardStatuses', {}).get(pid, {}).get('in_original_tree')
        home = row.get('home') or _home_name(person, forms, original)
        if home and re.fullmatch(r"[^\W\d_]+(?:[-’'][^\W\d_]+)*(?:, [^\W\d_]+)*", home):
            shown['homeName'] = home
        families = {k: v['surname'] for k, v in forms.items() if 'surname' in v}
        edited = {lang for lang in families if forms[lang].get('origin') == 'edited'}
        base = next((forms[lang]['given'] for lang in ('ru', 'pl', instance.source_language)
                     if forms.get(lang, {}).get('given')), '')
        polish = row.get('language') == 'pl'
        # A previously generated expansion of a diminutive is not a family decision.
        ambiguous = any(n.get('given') == 'Маня' for n in person.get('names', [])) and not shown.get('decided')
        if not forms:
            from .name_fill import split
            first, last = split(shown.get('display') or person.get('name'))
            if not first:
                continue
            polish = not cyrillic(first)
            base = first
            if last:
                families['ru' if cyrillic(last) else 'pl'] = last
        for language in languages:
            form = forms.get(language, {})
            if not form and shown.get('byLanguage', {}).get(language) and language not in shown.get('givenByLanguage', {}):
                continue  # Keep a whole form entered in the tree.
            if ambiguous and form.get('origin') != 'edited':
                given = 'Mania' if language in ('pl', 'sv', 'en') else 'Маня'
            elif 'given' in form:
                given = form['given']
            elif language in ('be', 'uk'):
                given = local_given(base, language, row.get('tradition', row.get('language', '')),
                                    alternate=forms.get('pl', {}).get('given', ''))
            else:
                given = given_form(base, language, polish=polish)
            family = surname(pid, families, clan, language, woman, edited)
            birth_name = ' '.join(filter(None, (given, family)))
            married = default.get(language, '')
            title = ' '.join(filter(None, (given, married))) if married else birth_name
            if not title:
                continue
            titles[language], birth_names[language] = title, birth_name
            given_names[language], birth_surnames[language] = given, family
        shown.setdefault('byLanguage', {}).update(titles)
        shown.update(givenByLanguage=given_names, birthNameByLanguage=birth_names,
                     birthSurnameByLanguage=birth_surnames, marriedBySpouse=marriages)
        if clan:
            shown['readerClan'] = clan
        if title := shown['byLanguage'].get(instance.source_language):
            person['treeName'] = title


def picture_captions(graph, languages, source_language):
    """Keep the names of identified people in authored illustrations aligned with their cards."""
    people = graph['people']

    def values(row):
        return row.values() if isinstance(row, dict) else ()

    def add(aliases, spellings, target):
        for spelling in spellings:
            if isinstance(spelling, str) and spelling.strip():
                spelling = spelling.strip()
                if spelling in aliases and aliases[spelling] != target:
                    aliases[spelling] = None
                else:
                    aliases[spelling] = target

    def label(part, lang, aliases):
        if part in aliases:
            return aliases[part]
        pair = EQUIVALENTS.get(part.casefold())
        table = given_row(part) or (given_row(pair[1]) if pair else None)
        if not table:
            return part
        return aliases.get(table['ru']) or table.get(lang) or table['pl']

    def for_collection(names):
        @lru_cache(maxsize=256)
        def replacements(ids, lang, short):
            aliases = {}
            for pid in ids:
                person = people.get(pid, {})
                shown = person.get('namePresentation', {})
                titles = shown.get('byLanguage', {})
                target = titles.get(lang)
                if not target:
                    continue
                legacy = names.get(pid, {})
                written = person.get('names', [])
                add(aliases, [person.get('name'), shown.get('display'), shown.get('sourceName'),
                              *values(titles), *values(legacy), *(n.get('display') for n in written)], target)
                given = shown.get('givenByLanguage', {})
                if short and given.get(lang):
                    add(aliases, [*values(given), *values(legacy.get('short')),
                                  *(n['given'] for n in written if n.get('given') and ' ' not in n['given'])], given[lang])
            # Match full names first, including ambiguous or already correct ones,
            # so that a shorter given name cannot replace half of a full name.
            aliases = {key: value or key for key, value in aliases.items()}
            pattern = (re.compile(r'(?<!\w)(?:' + '|'.join(map(re.escape, sorted(aliases, key=len, reverse=True)))
                                  + r')(?!\w)') if aliases else None)
            return pattern, aliases

        def walk(node, cast=()):
            if isinstance(node, list):
                for child in node:
                    walk(child, cast)
                return
            if not isinstance(node, dict):
                return
            if node.get('kind') in {'document-scan', 'derived-paper'} or node.get('record'):
                return  # A paper and its presentation retain the literal names.
            subjects = tuple(dict.fromkeys([*(node.get('subjects') or []), *(node.get('owners') or [])]))
            field = 'who' if 'who' in node and 'at' in node else 'caption'
            if (caption := node.get(field)) and (subject_ids := subjects or cast):
                old = caption if isinstance(caption, dict) else {source_language: caption}
                updated = dict(old)
                for lang, text in old.items():
                    if lang not in languages or lang == source_language:
                        continue
                    if not isinstance(text, str):
                        continue
                    pattern, aliases = replacements(subject_ids, lang, bool(subjects) or field == 'who')
                    if field == 'who':
                        # A generation heading is a list of names. A word may be a
                        # different spelling from the card or name a person without a card.
                        new = ''.join(label(part, lang, aliases) for part in re.split(r'( · | → )', text))
                    else:
                        new = pattern.sub(lambda m: aliases[m[0]], text) if pattern else text
                    if new != text:
                        updated[lang] = new
                if updated != old:
                    node[field] = updated
            for key, child in node.items():
                if key not in {'records', 'caption', 'read', 'reading', 'snippets'}:
                    walk(child, subjects or cast)
        return walk

    for feed in graph.get('feeds', []):
        walk = for_collection(feed.get('names', {}))
        walk(feed.get('poster'), tuple(feed.get('people', [])))
        for chapter in feed['chapters']:
            cast = tuple(dict.fromkeys(filter(None, (chapter.get('person'), *chapter.get('people', [])))))
            walk(chapter, cast)
            # Some small diagrams name a child who has no independent tree card.
            for field in ('parents', 'children', 'descend', 'right'):
                for node in (chapter.get('tree') or {}).get(field, []):
                    if not isinstance(node, dict) or node.get('id') or not (value := node.get('name')):
                        continue
                    forms = value if isinstance(value, dict) else {source_language: value}
                    if name := forms.get(source_language):
                        node['name'] = {lang: label(name, lang, {}) for lang in languages} | forms
    walk = for_collection({})
    for pid, person in people.items():
        walk(person.get('portrait'), (pid,))
        walk(person.get('illustrations'), (pid,))
