# PURPOSE: Name likely repeats and their competing readings for private editorial review.
import re
from collections import defaultdict
from datetime import datetime
from itertools import combinations

from familiar.instance.gate import boundary
from familiar.research.name_key import key
from familiar.research.search_variants import _entries, norm

from .birth_evidence import choose, from_birth, readings, verified_card_details
from .life import recorded
from .surnames import clan_key, names

MISSING = {'', '?', 'unknown', 'unnamed', 'неизвестно', 'nieznany', 'nieznana', 'nn'}


class Spellings:
    def __init__(self, instance):
        from .builder import read_json

        self.key = key(instance)
        self.variants = defaultdict(set)
        rows = [(e['kind'], e['id'], [e.get('canonical'), *(f['text'] for f in e['forms'])])
                for e in _entries(instance) if e['kind'] in {'given_name', 'surname', 'place', 'patronymic'}]
        rows += [('surname', 'clan:' + row['id'], [row['form'], *row['variants']])
                 for row in read_json(instance.path('tree_metadata'), {}).get('surname_forms', [])]
        for kind, ident, words in rows:
            for word in filter(None, words):
                self.variants[kind, self.word(kind, word)].add('variant:' + ident)

    def word(self, kind, value):
        literal = norm(value)
        if literal in MISSING:
            return ''
        if kind == 'surname':
            return self.key.fold(self.key.stem(value)) if self.key else norm(clan_key(value))
        value = self.key.translit(value) if self.key else value
        return ' '.join(re.findall(r'[^\W_]+', norm(value)))

    def forms(self, kind, values):
        words = {self.word(kind, v) for v in values if isinstance(v, str)} - {''}
        return frozenset(words.union(*(self.variants.get((kind, w), ()) for w in words)))


def _name_parts(person, spellings):
    rows = names(person)
    display = re.sub(r'\([^)]*\)|\[[^]]*\]', '', person.get('name') or '').split()
    given = [n.get('given') for n in rows if n.get('given')]
    surnames = [n.get('surname') for n in rows if n.get('surname')]
    if not given:
        given = display[:1]
    if len(display) > 1 and not surnames and display[-1] not in given:
        surnames = display[-1:]
    return (spellings.forms('given_name', given), spellings.forms('surname', surnames),
            spellings.forms('patronymic', [n.get('patronymic') for n in rows]))


def _full_date(value):
    for form in ('%Y-%m-%d', '%d %b %Y'):
        try:
            return datetime.strptime(value, form).date()
        except ValueError:
            pass
    return None


def _pair(graph, a, b, profiles, parents, spouses, versions):
    x, y = profiles[a], profiles[b]
    agree, differ, conflicts = ['given name / spelling'], [], []
    same_surname = bool(x['surname'] & y['surname'])
    if same_surname:
        agree.append('surname / spelling')
    elif x['surname'] and y['surname']:
        differ.append('surname')
    same_patronymic = bool(x['patronymic'] & y['patronymic'])
    if same_patronymic:
        agree.append('patronymic')
    elif x['patronymic'] and y['patronymic']:
        differ.append('patronymic')

    same_place = bool(x['place'] & y['place'])
    same_yard = bool(x['yard'] & y['yard'])
    if same_place:
        agree.append('village or locality: ' + ' / '.join(
            ', '.join(sorted(place for place, forms in row['places'].items() if forms & (x['place'] & y['place'])))
            for row in (x, y)))
    elif x['place'] and y['place']:
        differ.append('localities: ' + ' / '.join(', '.join(sorted(row['places'])) for row in (x, y)))
    if same_yard:
        agree.append('same household number and locality')
    elif same_place and x['yard'] and y['yard']:
        differ.append('different household references')

    same_year = exact_date = False
    if x['birth'] and y['birth']:
        u, v = x['birth'], y['birth']
        ux, vx = _full_date(u.date), _full_date(v.date)
        exact_date = ux is not None and ux == vx
        gap = max(u.bounds[0], v.bounds[0]) - min(u.bounds[1], v.bounds[1])
        same_year = gap <= (2 if u.age or v.age else 0)
        years = f'birth {u.date} / {v.date}'
        if (ux and vx and ux != vx) or not same_year:
            conflicts.append(years)
        else:
            agree.append(years)

    if x['sex'] in {'m', 'f'} and y['sex'] in {'m', 'f'} and x['sex'] != y['sex']:
        conflicts.append('different recorded sex')
    if b in parents[a] or a in parents[b] or b in spouses[a]:
        conflicts.append('these two cards are recorded relatives')

    kin = 0
    for label, relation in (('father', parents), ('mother', parents), ('spouse', spouses)):
        role = {'father': 'm', 'mother': 'f'}.get(label)
        left = {p for p in relation[a] if role is None or profiles[p]['sex'] == role}
        right = {p for p in relation[b] if role is None or profiles[p]['sex'] == role}
        if not left or not right:
            continue
        compatible = any(profiles[p]['given'] & profiles[q]['given'] and (
                         not profiles[p]['surname'] or not profiles[q]['surname']
                         or profiles[p]['surname'] & profiles[q]['surname']) for p in left for q in right)
        if left & right:
            agree.append('same ' + label + ' card')
            kin += 2
        elif compatible:
            agree.append(label + ' names agree, card IDs differ')
            kin += 1
        else:
            other_ids = ', '.join(sorted(left)) + ' / ' + ', '.join(sorted(right))
            different = f'different {label} ({other_ids})'
            simultaneous = role is None and any(spouses[a][p] & spouses[b][q] for p in left for q in right)
            known = all(profiles[p]['given'] for p in left | right)
            (conflicts if known and (role is not None or simultaneous) else differ).append(different)
    context = sum((same_place, same_patronymic, same_year)) + 2 * same_yard
    if not (kin >= 2 or (same_surname and (kin or context >= 2 or exact_date))
            or same_yard and (same_patronymic or same_year)
            or exact_date and (same_place or same_patronymic)):
        return None
    people = graph['people']
    return {'cards': [{'id': pid, 'name': people[pid].get('name', '')} for pid in (a, b)],
            'status': 'conflict' if conflicts else 'version' if frozenset((a, b)) in versions else 'candidate',
            'agreements': agree, 'differences': differ, 'conflicts': conflicts}


def compare(instance, graph, *, people=None):
    """Compare active cards; with a selection, include only pairs touching the incoming cards."""
    spellings = Spellings(instance)
    incoming = graph['people'].keys() if people is None else people
    if not incoming:
        return []
    locations = defaultdict(list)
    own = readings(instance, graph, locations=locations)
    profiles, by_given = {}, defaultdict(list)
    family_sex = {f.get(role): sex for f in graph.get('families', []) for role, sex in (('husband', 'm'), ('wife', 'f'))}
    for pid, person in graph['people'].items():
        given, surname, patronymic = _name_parts(person, spellings)
        details = verified_card_details(person)
        events = [e for e in person.get('events', []) if recorded(e)]
        places, yards = {}, set()
        locations[pid].append((details.get('place'), None))
        for row in [person, *events]:
            locations[pid].append((row.get('village') or row.get('place'), row.get('household') or row.get('yard')))
        for place, house in locations[pid]:
            house_place = spellings.forms('place', [place])
            if house_place:
                places[place] = house_place
            if isinstance(house, (int, str)) and str(house).strip():
                yards.update((p, norm(str(house))) for p in house_place)
        birth = from_birth(details.get('birth')) or from_birth((person.get('cardPresentation') or {}).get('birth'))
        profiles[pid] = dict(given=given, surname=surname, patronymic=patronymic,
                             sex=str(person.get('sex') or family_sex.get(pid, '')).lower(),
                             place=set().union(*places.values()), places=places,
                             yard=yards, birth=birth or choose(own.get(pid, ())))
        if not person.get('placeholder'):
            for form in given:
                by_given[form].append(pid)
    parents, spouses = defaultdict(set), defaultdict(dict)
    for edge in graph.get('edges', []):
        a, b = edge['child'], edge['parent']
        if a in profiles and b in profiles and recorded(edge):
            parents[a].add(b)
    for family in graph.get('families', []):
        a, b = family.get('husband'), family.get('wife')
        if a in profiles and b in profiles and recorded(family):
            days = {day for e in family.get('events', []) if recorded(e)
                    and (day := _full_date(str(e.get('date') or '')))}
            spouses[a].setdefault(b, set()).update(days)
            spouses[b].setdefault(a, set()).update(days)
    distinct = {frozenset((row['a'], row['b'])) for row in graph.get('distinct', [])}
    versions = {frozenset((pid, row['alias'])) for pid, person in graph['people'].items()
                for row in person.get('probableIdentities', [])}
    pairs = {tuple(sorted((a, b))) for ids in by_given.values() for a, b in combinations(ids, 2)
             if (a in incoming or b in incoming) and frozenset((a, b)) not in distinct}
    return [result for a, b in sorted(pairs)
            if (result := _pair(graph, a, b, profiles, parents, spouses, versions))]


@boundary('research')
def audit(instance):
    from familiar.instance.gate import fixed_inputs
    from .builder import _build

    with fixed_inputs():
        return compare(instance, _build(instance))
