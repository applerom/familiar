# START_MODULE_CONTRACT: MOD-FAMILY-WORDS
# PURPOSE: List in plain text what the family itself said about one person, wherever the words were filed.
# PRD_REF: docs/PRD.md#PERSON-CARD
# INVARIANTS:
# - a living or unknown person gets no list, and search-only tellings carry their mark [review: engine lead]
# - words found by a name stem stand apart from words filed under the person [review: engine lead]
# CHANGES_WITH:
# - MOD-PERSON-CARD (person lookup and declared collections)
# - docs/PRD.md#PERSON-CARD
# :END_MODULE_CONTRACT
import json

from familiar.instance.gate import boundary, fixed_inputs
from familiar.instance.memory_visibility import SEARCH_ONLY, _tellings

from .card_sources import collect, fold, locator
from .person_card import _names, _protected, configuration

TOLD = {'memory', 'family-memory'}
WORDS = {
    'ru': {'head': 'Что семья сказала о человеке', 'filed': 'Записано за ним', 'asked': 'Спрашивали', 'near': 'Названо похожее имя, проверьте, он ли это',
           'none': 'Ничего не найдено', 'search': 'только для поиска, не для страницы', 'open': 'ответа нет',
           'where': 'Просмотрено', 'closed': 'жив или неизвестно: только имя и родство',
           'home': 'Для работы дома. Здесь могут быть живые: чужим о них только имя и родство.'},
    'en': {'head': 'What the family said about', 'filed': 'Filed under this person', 'asked': 'Asked', 'near': 'A similar name is mentioned, check whether it is the same person',
           'none': 'Nothing found', 'search': 'for search only, not for a page', 'open': 'no answer',
           'where': 'Read', 'closed': 'living or unknown: name and kinship only',
           'home': 'For work at home. Living people may be named: strangers get only names and kinship.'},
}


def _stems(names):
    """Beginnings that survive a Slavic case ending: a given name and a surname of each form."""
    return {tuple(word[:max(4, len(word) - 2)] for word in (words[0], words[-1]))
            for name in names if len(words := fold(name).split()) > 1}


def _mentions(text, stems):
    words = fold(text).split()
    return any(all(any(word.startswith(stem) for word in words) for stem in pair) for pair in stems)


def _text(value, language):
    if isinstance(value, dict):
        value = value.get(language) or next((v for v in value.values() if v), '')
    return ' '.join(str(value or '').split())


@boundary('diagnostic')
def family_words(instance, query, *, catalog=None, aliases=()):
    from familiar.tree.builder import read_graph, read_json

    language = instance.source_language
    w = WORDS.get(language, WORDS['en'])
    with fixed_inputs():
        graph = read_graph(instance)
        query = graph.get('identityAliases', {}).get(query, query)
        people = graph['people']
        chosen = [query] if query in people else [pid for pid, p in people.items() if fold(query) in map(fold, _names(p))]
        if not chosen:
            raise ValueError(f'no tree person {query!r}; give the exact tree ID or the full name on the card')
        if len(chosen) > 1:
            raise ValueError('several people bear this name, give one ID: '
                             + ', '.join(f'{_names(people[pid])[0]} ({pid})' for pid in chosen))
        pid, = chosen
        person, sources = people[pid], graph['sources']
        title = f'{w["head"]}: {_names(person)[0]} ({pid})'
        if pid in _protected(instance, graph)[0]:
            return f'{title}\n{w["closed"]}'
        own = {pid} | {alias for alias, target in graph.get('identityAliases', {}).items() if target == pid}
        cited, filed, near, asked, seen = set(), [], [], [], set()

        def add(rows, text, where):
            if text and fold(text) not in seen:
                seen.add(fold(text))
                rows.append(f'- {text}\n  [{where}]')

        tellings = [(path, telling) for path, telling in _tellings(instance.path('memory'))]
        for key in ('facts', 'notes', 'events', 'names'):
            for row in person.get(key) or []:
                refs = [*(row.get('sources') or []), *(row.get('provenance') or [])]
                cited.update(refs)
                # A structured name or date is already on the card; here only words.
                if key in {'facts', 'notes'} and row.get('label') != 'names' and (not refs or any(
                        sources.get(ref, {}).get('kind') in {*TOLD, 'import', None} for ref in refs)):
                    add(filed, _text(row.get('text'), language), (row.get('_contribution_file') or ', '.join(refs) or 'tree').replace('\\', '/'))
        stems = _stems([*_names(person), *aliases, *configuration(instance, catalog).get('aliases', {}).get(pid, [])])
        for path, telling in tellings:
            for item in telling.get('items', []):
                text = _text(item.get('text') or item.get('display_text'), language)
                hidden = SEARCH_ONLY in (telling.get('visibility'), item.get('visibility'))
                line = ' · '.join(filter(None, (text, _text(item.get('witness') or telling.get('told_by'), language),
                                               w['search'] if hidden else '')))
                if item.get('id') in cited:
                    add(filed, line, locator(instance, path))
                elif _mentions(text, stems):
                    add(near, line, locator(instance, path))
        answers = {row.get('id'): row for path in sorted(instance.path('answers').glob('*.json'))
                   if isinstance(row := read_json(path, {}), dict)}
        for path in sorted(instance.path('asks').glob('*.json')):
            ask = read_json(path, {})
            about = {ask.get('about', {}).get('person'), *ask.get('aim', {}).get('people', [])}
            if own & about:
                reply = answers.get(ask.get('answer')) or next(
                    (row for row in answers.values() if row.get('request') == ask.get('id')), {})
                add(asked, f'{_text(ask.get("question"), language)} — {_text(reply.get("text"), language) or w["open"]}',
                    locator(instance, path))
        # Notes and tables outside family/memory: a family declares them once, with kind = "memory".
        declared = [row for row in configuration(instance, catalog).get('sources', []) if row.get('kind') in TOLD]
        terms = [*_names(person), *(word for pair in stems for word in pair)]
        rows, coverage = collect(instance, declared, terms) if declared else ([], [])
        for row in rows:
            data = row['data']
            text = data.get('literal') if isinstance(data, dict) and isinstance(data.get('literal'), str) else json.dumps(data, ensure_ascii=False)
            if _mentions(text, stems):
                add(near, _text(text, language), ', '.join(row['locators']))
    lines = [title, w['home']]
    for name, rows in (('filed', filed), ('near', near), ('asked', asked)):
        if rows:
            lines += ['', w[name] + ':', *rows]
    if not (filed or near or asked):
        lines += ['', w['none']]
    read = [f'family/memory {len(tellings)}', *(f'{row["path"]} {row["files"]}' for row in coverage)]
    return '\n'.join([*lines, '', f'{w["where"]}: ' + ', '.join(read)])
