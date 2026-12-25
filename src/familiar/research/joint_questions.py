# START_MODULE_CONTRACT: MOD-JOINT-QUESTIONS
# PURPOSE: Offer the next searches of a line as questions about the people at its open joint, each with its reason and command.
# PRD_REF: docs/PRD.md#SOURCE-SEARCH
# INVARIANTS:
# - a question names a dead person of the joint, or the patronymic his children carry; a person who may be living is never offered [review: engine lead]
# - a spelling is offered only to a base whose catalogue languages and scripts hold it [review: engine lead]
# - a bare surname is offered only when our own answers show it is rare [review: engine lead]
# - an unrecorded answer leaves the spelling available, including for a rare surname [review: engine lead]
# - the order is what a hit would decide, never how many spellings are left [review: engine lead]
# CHANGES_WITH:
# - MOD-SEARCH-CELLS (what was asked, and which zeros were voided)
# - MOD-SEARCH-MAP (research next)
# - docs/research-coverage.md
# :END_MODULE_CONTRACT
"""What to ask next for a line: who stands at the joint, which base can hold him, and what a hit would tell."""
import re
from collections import namedtuple
from statistics import median

from familiar.tree.name_spelling import local_given
from familiar.tree.surnames import gender_form

from .coverage_context import script_of
from .search_cells import FREE, SOUND, SURNAME, asked, asking, command, holds, line_forms, narrowed, recipes
from .search_variants import _expand, norm

Who = namedtuple('Who', 'pid kind weight given patronymic surnames sex born place countries text')
# How much a hit of this kind of paper tells about parents and the house.
POWER = {'parish-register': 1.0, 'civil-register': 1.0, 'census-revision': .95, 'repression': .85, 'military': .75, 'family-tree': .6,
         'cemetery': .6, 'forced-labour': .55, 'emigration': .55, 'award': .5}
STATE = {'again': 1.05, 'never': 1.0, 'many': .95, 'gap': .8, 'forms': .5, 'asked': .3, 'dubious': .3}
MAIDEN = re.compile(r'(?:ówna|owna|овна|ówną|owną)$', re.IGNORECASE)
RARE, RARE_BASES, READABLE = 25, 2, 60  # median rows a bare surname brings; bases that have said so; rows a person reads through
# Fields of a query that narrow nothing: paging, order, language, the site's own switches.
SWITCH = re.compile(r'^(?:page|lang|op|count|sort.*|per.?page|size|limit|exac.*|mode|adv_search|group|types?|section|title|bdm|w|rid|entityTypes|'
                    r'searchSource|source|olsearch-(?:advform|run)|gv_search_view)$|exact', re.IGNORECASE)
REPRESSED = 1953  # the lists of the repressed hold almost nobody who was a child then
INDEXED = 1920  # later births are closed in most archives: an index of them is rare
PATRONYMIC = re.compile(r'(?:ич|вна|чна)$', re.IGNORECASE)


def allowed(form, languages, scripts):
    """Whether a base written in these languages can hold the spelling."""
    script = script_of(form)
    if scripts and script not in scripts:
        return False
    if script == 'Cyrl':
        if re.search(r'[A-Za-z]', form) or re.search(r'ъ$|[ѣѳѵ]', form):
            return False  # mixed alphabets; pre-reform letters that a typed index does not keep
        own = 'uk' if re.search('[їєґ]', form, re.I) else 'be' if re.search('[іў]', form, re.I) else 'ru'
        return not (known := {x for x in languages if x in {'ru', 'be', 'uk'}}) or own in known
    if script == 'Latn' and 'pl' in languages and not {'en', 'de'} & set(languages):
        return not re.search(r"[vqxčšžäöüß']|(?:ich|sky|aya|tz)$", form, re.I)
    return script == 'Latn'


def belarusian(surname):
    """The regular part of a Belarusian spelling; an unstressed vowel is left as the family writes it."""
    out = re.sub(r'(?<=[аеёиоуыэюя])в(?=[бвгджзйклмнпрстфхцчшщ])', 'ў', surname)
    out = re.sub(r'(?<=[ое])в$', 'ў', out)
    return re.sub(r'ий$', 'і', out).replace('щ', 'шч').replace('и', 'і').replace('И', 'І').replace('же', 'жэ').replace('ше', 'шэ').replace('че', 'чэ').replace('ре', 'рэ')


def first_word(text):
    word = re.match(r'[^\W\d_]{3,}', str(text or '').strip())
    return word[0] if word else ''


def people(data, group):
    """The joint: whose parents are unknown, the child who carries his name, the other children, the people of open questions."""
    from .coverage import line_members, planning_context
    from .research_plan import recorded_places
    from .search_map import line_questions
    graph, living, language = data['tree'].graph['people'], data.get('living', ()), data['language']
    found = {}

    def shown(pid):
        return graph[pid].get('name') or pid

    def add(pid, kind, weight, text, *, via=None, place=''):
        if pid in living or pid not in graph or graph[pid].get('living') and not graph[pid].get('living_basis'):
            return
        person = graph[pid]
        names = person.get('names') or [{}]
        given = first_word(names[0].get('given') or shown(pid))
        family = {norm(n['surname']) for n in names if n.get('surname')}
        patronymic = first_word(next((n['patronymic'] for n in names if n.get('patronymic')), '')
                                or (person.get('namePresentation') or {}).get('patronymic')
                                or next((w for w in shown(pid).split()[1:] if PATRONYMIC.search(w) and norm(w) not in family), ''))
        if kind == 'children':
            given = ''
        # An import may keep the whole name in one field: a bearer of the line's name is known by any word of it.
        words = family or {norm(word) for n in names for key in ('given', 'display') for word in str(n.get(key) or '').split(' ·')[0].split()}
        surnames = next((forms for one in group for forms in [line_forms(data, one)] if words & {norm(f) for f in forms}), None)
        if surnames is None and kind == 'question':
            return  # a neighbour of the question, not a bearer of the line's name
        if surnames is None:
            own = next((n['surname'] for n in names if n.get('surname') and script_of(n['surname'])), '')
            surnames = [own, *_expand(data['instance'], own, 'surname')] if own else []
        if not surnames or not (given or patronymic):
            return
        (born, _), _, countries, _ = data['contexts'].get(pid) or planning_context(data, pid)
        if via and not countries:
            countries = (data['contexts'].get(via) or planning_context(data, via))[2]
        if kind == 'children' and born[0] is not None:
            born = (born[0] - 15, born[1] + 15)
        places = recorded_places(person) or [place] or []
        village = next((v for p in places if (v := first_word(re.sub(r'^(?:д\.|дер\.|деревня|г\.|вероятно,?)\s*', '', p or '')))), '')
        key = (pid, kind)
        if key not in found or found[key].weight < weight:
            found[key] = Who(pid, kind, weight, given, patronymic, list(dict.fromkeys(surnames)), str(person.get('sex') or '').lower()[:1],
                             born, village, countries, text)
    w = WORDS['ru' if language == 'ru' else 'en']
    for one in group:
        members = line_members(data, one.chain)
        questions = line_questions(data, one, members)
        frontier, child = one.chain[-1], one.chain[-2] if len(one.chain) > 1 else None

        def told(pid, questions=questions):
            """The place of the leading version about this person."""
            options = [o for q in questions if pid in q.get('people', []) for o in q.get('versions') or [] if isinstance(o, dict) and first_word(o.get('place'))]
            return max(options, key=lambda o: o['weight'] if type(o.get('weight')) in (int, float) else 0)['place'] if options else ''
        add(frontier, 'self', 1.0, w['self'].format(name=shown(frontier), child=shown(child),
                                                    kin=w['daughter' if str(graph[child].get('sex')).lower()[:1] == 'f' else 'son']) if child and child not in living else shown(frontier),
            via=child, place=told(frontier))
        if child:
            add(child, 'child', .9, w['child'].format(name=shown(child), parent=shown(frontier)))
            add(child, 'children', .8, w['children'].format(parent=shown(frontier), child=shown(child)))
        for question in questions:
            weights = [o['weight'] for o in question.get('versions') or [] if isinstance(o, dict) and type(o.get('weight')) in (int, float)]
            open_part = 1 - max(weights, default=0)
            if open_part < .3:
                continue  # all but settled: a hit would confirm, not decide
            title = str(question.get('title') or question.get('headline') or question.get('id'))
            for pid in dict.fromkeys(data['tree'].aliases.get(p, p) for p in question.get('people', [])):
                add(pid, 'question', .35 + .35 * open_part, w['question'].format(name=shown(pid) if pid in graph else pid, title=title), place=told(pid))
    # A question two generations behind the joint waits for it: the way there leads through him.
    near = min((who.born[0] for who in found.values() if who.kind == 'self' and who.born[0] is not None), default=None)
    for key, who in found.items():
        if who.kind == 'question' and near is not None and who.born[1] is not None and who.born[1] < near - 30:
            found[key] = who._replace(weight=who.weight / 2)
    # One man, one entry: the joint before the question that repeats him.
    joint = {who.pid for who in found.values() if who.kind != 'question'}
    return [who for who in found.values() if who.kind != 'question' or who.pid not in joint]


def fit(source, who):
    """0 when the base cannot hold this person, else how likely his years fall into it."""
    if source.get('countries') and who.countries and not set(source['countries']) & set(who.countries):
        return 0
    lo, hi = who.born
    classes = set(source.get('classes', ()))
    known = 1 if who.countries or not source.get('countries') else .7  # his land is not recorded: a base of one land is a guess
    if lo is None:
        return .5 * known
    if len(source.get('born') or []) == 2:
        window = source['born']
    elif len(source.get('years') or []) == 2:
        first, last = source['years']
        window = ((first, min(last, INDEXED)) if classes & {'parish-register', 'civil-register'} else
                  (max(first, 1900) - 80, last - 16) if 'cemetery' in classes else
                  (first - 75, min(last, REPRESSED) - 16) if 'repression' in classes else (first - 75, last - 16))
    else:
        return .6 * known
    share = (min(hi, window[1]) - max(lo, window[0]) + 1) / (hi - lo + 1)
    # A base that reaches only the last fifth of his window holds people a generation or two younger.
    return 0 if share < .2 else (.3 + .7 * share) * known


def bare_rows(data, rows):
    """Source → the most rows a surname alone has brought there."""
    out = {}
    for ask in rows:
        query, hits = ask['obs']['row'].get('query'), ask['obs']['row'].get('hits')
        if ask['kind'] == 'found' and type(hits) is int and isinstance(query, dict) and not narrowed(ask) and all(
                value in (None, '', [], {}) or SURNAME.search(key) or FREE.match(key) or SWITCH.search(key) for key, value in query.items()):
            out[ask['source']] = max(out.get(ask['source'], 0), hits)
    return out


def outgrown(rows, mends):
    """A base that has since grown or moved whole: what it answered before then, hits as well as zeros, is asked again."""
    whole = [m for m in mends if not m.get('if')]
    return [a | {'stale': a['stale'] or next((m for m in whole if a['at'] and a['at'] < str(m.get('before') or '')), None)} for a in rows]


def state_of(rows, words, main):
    """(state, the row that says so) of a question about these words, or (None, row) when it is answered.

    An answer to the surname alone speaks for everyone only under the main spelling the base would use."""
    sound = [a for a in rows if a['kind'] in SOUND and not a['stale']]
    if done := next((a for a in sound if words & a['words']), None):
        return None, done
    wide = [a for a in sound if not narrowed(a).keys() & {'given', 'place', 'text', 'years'}]
    if done := next((a for a in wide if holds(a, main) and (a['kind'] != 'found' or type(a['obs']['row'].get('hits')) is int and a['obs']['row']['hits'] <= READABLE)), None):
        return None, done
    mine = [a for a in rows if words & a['words'] or not narrowed(a).keys() & {'given', 'place', 'text'}]
    for state, test in (('again', lambda a: a['stale']),
                        ('asked', lambda a: a['kind'] == 'unrecorded' and (words & a['words'] or holds(a, main))),
                        ('dubious', lambda a: a['kind'] == 'query-dubious' and (words & a['words'] or holds(a, main))),
                        ('many', lambda a: a in wide), ('gap', lambda a: a['kind'] == 'gap')):
        if row := next((a for a in mine if test(a)), None):
            return state, row
    return 'never', None


def spelled(who, how, source, known_scripts):
    """(surnames, given name, patronymic) as this base writes them; no surnames when it cannot hold the spelling."""
    languages = source.get('search_languages') or []
    scripts = source.get('search_scripts') or known_scripts
    forms = [f for f in who.surnames if allowed(f, languages, scripts)]
    if 'be' in languages[:1]:
        regular = [belarusian(f) for f in who.surnames if script_of(f) == 'Cyrl' and allowed(f, ['ru'], ['Cyrl'])][:1]
        forms = [f for f in forms if allowed(f, ['be'], ['Cyrl']) and re.search('[іў]', f)] or regular
    if languages[:1] == ['pl']:  # the Polish writing first, then what clerks and ships made of it
        forms.sort(key=lambda f: bool(re.search(r'sh|e[iy](?=[^aeiouy])|dj|ck|oo|v', f, re.IGNORECASE)))
    forms = list(dict.fromkeys(gender_form(f, who.sex) if who.sex in {'m', 'f'} else f for f in forms))
    if not forms:
        return [], '', ''
    language = 'pl' if script_of(forms[0]) == 'Latn' else 'be' if languages[:1] == ['be'] else 'ru'
    # In his own script he is asked as the family and the acts name him.
    given = who.given if language == 'ru' and script_of(who.given or '') == 'Cyrl' else local_given(who.given, language) if who.given else ''
    return forms, '' if '?' in given else given, who.patronymic if language == 'ru' and script_of(who.patronymic or '') == 'Cyrl' else ''


def questions(data, group):
    """The questions of one line, the most deciding first."""
    known, catalogue = recipes(data['instance']), data['resolver'].catalog.sources
    asked(data)
    cast, cells = people(data, group), []
    names = {}  # one recipe, every name its rows carry in the journal; the catalogue's own first
    for sid, how in known.items():
        if 'recipe' in how:
            names.setdefault(how['recipe'], []).append(sid)
    bases = [(sorted(sids, key=lambda s: (s != known[s].get('source'), s not in catalogue))[0], set(sids)) for sids in names.values()]
    by_forms = {}
    for who in cast:
        key = tuple(who.surnames)
        if key not in by_forms:
            ids = asking(data, [norm(f) for f in who.surnames])
            rows = [a for a in asked(data) if id(a) in ids]
            brought = bare_rows(data, rows)
            by_forms[key] = rows, brought, len(brought) >= RARE_BASES and median(brought.values()) <= RARE
        rows, brought, rare = by_forms[key]
        given_words = {norm(x) for x in (who.given, *(local_given(who.given, x) for x in ('ru', 'pl', 'be')), *_expand(data['instance'], who.given, 'given_name'))
                       } if who.given else {norm(who.patronymic)}
        for sid, sids in bases:
            how = known[sid]
            source = (how.get('covers') or {}) | catalogue.get(sid, {})
            if not how.get('person') and source.get('kind') != 'index':
                continue  # a catalogue of files answers about books, not about a man
            if not set(POWER) & set(source.get('classes', ())) or source.get('communities') or not (share := fit(source, who)):
                continue
            forms, given, patronymic = spelled(who, how, source, data['asked_scripts'].get(sid) or ())
            if not forms:
                continue
            here = outgrown([a for a in rows if a['source'] in sids and any(holds(a, norm(f)) for f in forms)], how.get('mends') or ())
            main = norm(forms[0])
            if source.get('search_alike'):  # one spelling answers for all, in either alphabet
                here, forms = [a | {'words': a['words'] | {main}} for a in here], forms[:1]
            fields, power = how.get('person') or {}, max(POWER.get(c, 0) for c in source['classes'])
            cell = {'person': who.pid, 'kind': who.kind, 'who': who.text, 'born': list(who.born), 'source': sid, 'title': source.get('title') or how['recipe'],
                    'gives': next(c for c in POWER if c in source['classes'] and POWER[c] == power), 'access': source.get('access')}
            if rare and max((brought.get(s, 0) for s in sids), default=0) <= READABLE:
                left = [f for f in forms if not MAIDEN.search(f) and not any(holds(a, norm(f)) and a['kind'] in SOUND and not a['stale'] for a in here)]
                if left:
                    state, row = state_of([a for a in here if holds(a, norm(left[0]))], given_words, norm(left[0]))
                    state = 'forms' if left[0] != forms[0] and state == 'never' else state or 'never'
                    cells.append(cell | {'rare': True, 'forms': left, 'state': state, 'row': row, 'score': who.weight * power * share * STATE[state],
                                         'command': command(data['instance'], how, left)})
                continue
            values = {'given': given, 'patronymic': patronymic, 'place': who.place,
                      'from': str(who.born[0]) if who.born[0] is not None and who.born[1] - who.born[0] <= READABLE else '',
                      'to': str(who.born[1]) if who.born[0] is not None and who.born[1] - who.born[0] <= READABLE else ''}
            if who.kind == 'children' and not (patronymic and (fields.get('patronymic') or '{patronymic}' in fields.get('free', ''))):
                continue
            if free := fields.get('free'):
                if '{place}' in free and not who.place:
                    continue
                name = re.sub(r'\s+', ' ', re.sub(r'\{(\w+)\}', lambda m, v=values, f=forms: f[0] if m[1] == 'surname' else v.get(m[1], ''), free)).strip()
                if name == forms[0]:
                    continue
                params, value = [], name
            else:
                params = [(fields[k], values[k]) for k in ('given', 'patronymic', 'place', 'from', 'to') if fields.get(k) and values[k]]
                if not any(fields.get(k) and values[k] for k in ('given', 'patronymic', 'place')):
                    continue  # nothing here would tell him from his namesakes
                value = forms[0]
            told_apart = given_words
            if not free and not any(fields.get(k) and values[k] for k in ('given', 'patronymic')):
                told_apart = {norm(x) for x in (who.place, *_expand(data['instance'], who.place, 'place'))}
            state, row = state_of(here, told_apart, main)
            if state is None:
                continue
            cells.append(cell | {'rare': False, 'forms': [value], 'state': state, 'row': row, 'params': params,
                                 'score': who.weight * power * share * STATE[state] * (.95 if source.get('access') not in (None, 'open') else 1),
                                 'command': command(data['instance'], how, [value, *forms[1:]], params)})
    best = {}
    for cell in sorted(cells, key=lambda c: -c['score']):
        # One question per base and spelling: a rare surname asked once answers for everyone who bears it.
        first = best.setdefault((cell['source'], cell['forms'][0], str(cell.get('params'))), cell)
        if cell['person'] != first['person'] and cell['kind'] != 'children':  # and says who else its answer may hold
            first.setdefault('also', {}).setdefault(cell['person'], (data['tree'].people[cell['person']]['name'], cell['born']))
    out = sorted(best.values(), key=lambda c: (-round(c['score'], 3), c['title']))
    for cell in out:
        row = cell.pop('row')
        cell['score'] = round(cell['score'], 3)
        cell['asked'] = {'at': row['at'], 'hits': row['obs']['row'].get('hits'), 'why': (row['stale'] or {}).get('why', '')} if row else None
    return out


def markdown(name, cells, limit, lang):
    w, out = WORDS[lang], [name]
    for n, cell in enumerate(cells[:limit], 1):

        def years(span):
            return '' if span[0] is None else f", {w['born']} {span[0]}" + (f'–{span[1]}' if span[1] != span[0] else '')
        born = years(cell['born'])
        also = '; '.join(name + years(span) for name, span in list(cell.get('also', {}).values())[:3])
        was = cell['asked'] or {}
        state = w[cell['state']].format(at=was.get('at', ''), hits=was.get('hits'), why=was.get('why', ''))
        what = ', '.join([*cell['forms'][:3], *(v for _, v in cell.get('params', ()))])
        out += [f"{n}. {cell['title']} · {what}",
                f"   {w['why']}: {cell['who']}{born}; {w['gives'][cell['gives']]}. " + (w['also'].format(names=also) + ' ' if also else '') + (w['rare'] + ' ' if cell['rare'] else '') + state,
                f"   {cell['command']}"]
    if not cells:
        out.append(w['none'])
    elif len(cells) > limit:
        out.append(w['more'].format(n=len(cells) - limit))
    return '\n'.join(out)


WORDS = {
    'en': {'self': '{name} ({kin} {child}), whose own parents are unknown', 'son': 'son', 'daughter': 'daughter', 'child': '{name}: a paper about him names {parent} and the house',
           'children': 'brothers and sisters of {child}, by the patronymic: children of {parent}', 'question': '{name}: "{title}"', 'why': 'Why', 'born': 'b.',
           'gives': {'parish-register': 'an act names the parents and the village', 'civil-register': 'an act names the parents', 'census-revision': 'a household shows father and brothers',
                     'repression': 'a file gives patronymic, year and village', 'military': 'a card gives patronymic, year, birthplace and kin', 'family-tree': 'a tree may name the parents',
                     'cemetery': 'a stone gives patronymic and years', 'forced-labour': 'a card often names the parents', 'emigration': 'a list names the place and the nearest kin', 'award': 'a card gives patronymic and year'},
           'also': 'The same answer may hold {names}.', 'rare': 'The surname is rare: ask it bare, read every row.', 'never': 'Not asked yet.', 'forms': 'The main spelling has answered, these have not been asked.', 'again': 'Ask again: the answer of {at} no longer stands ({why}).',
           'many': 'The surname alone brought {hits} rows ({at}): too many to tell him by.', 'gap': 'Did not open on {at}.', 'asked': 'Asked on {at}, the answer was not kept.',
           'dubious': 'Check the wording of the query from {at}.',
           'none': 'Every base with a ready command has answered about the people of the open joint. The next step is a book: research map.', 'more': 'More questions: {n} (-n).'},
    'ru': {'self': '{name} ({kin} — {child}), чьи родители неизвестны', 'son': 'сын', 'daughter': 'дочь', 'child': '{name}: бумага о ребёнке назовёт дом, где родитель — {parent}',
           'children': 'братья и сёстры по отчеству: {child}; родитель — {parent}', 'question': '{name}: «{title}»', 'why': 'Зачем', 'born': 'р.',
           'gives': {'parish-register': 'акт назовёт родителей и деревню', 'civil-register': 'акт назовёт родителей', 'census-revision': 'двор покажет отца и братьев',
                     'repression': 'дело даст отчество, год и деревню', 'military': 'карточка даст отчество, год, место рождения и родных', 'family-tree': 'чужое древо может назвать родителей',
                     'cemetery': 'камень даст отчество и годы', 'forced-labour': 'карта часто называет родителей', 'emigration': 'список назовёт место и ближайшую родню', 'award': 'карточка даст отчество и год'},
           'also': 'Там же может найтись: {names}.', 'rare': 'Фамилия редкая: спросить одной фамилией и прочитать все строки.', 'never': 'Ещё не спрашивали.', 'forms': 'Главное написание ответило, эти не спрашивали.', 'again': 'Спросить заново: ответ от {at} уже не действует ({why}).',
           'many': 'Одной фамилией вышло строк: {hits} ({at}), его среди них не узнать.', 'gap': 'Не открылось {at}.', 'asked': 'Спрошено {at}, ответ не сохранился.',
           'dubious': 'Проверить формулировку запроса от {at}.',
           'none': 'Все базы с готовой командой ответили о людях открытого стыка. Дальше — книга: research map.', 'more': 'Ещё вопросов: {n} (-n).'}}
