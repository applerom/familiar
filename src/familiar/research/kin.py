# START_MODULE_CONTRACT: MOD-RESEARCH-KIN
# PURPOSE: Put the household, conditional sibling paths and competing readings within a short private brief.
# PRD_REF: docs/PRD.md#FORMS
# INVARIANTS:
# - only declared unions join spouses and each parent link carries its own standing [review: engine lead]
# - a protected card contributes names and kinship only [review: engine lead]
# - the short view is an excerpt of current working inputs and never certifies a verdict [review: engine lead]
# CHANGES_WITH:
# - MOD-RESEARCH-PACKET (selection, stage and serialized size)
# :END_MODULE_CONTRACT
import re
from collections import defaultdict

from .card_overview import _plain
from .person_card import _names


def _status(row, default='unspecified'):
    status = row.get('status') or row.get('confidence') or default
    parts = [status]
    if row.get('identity'):
        parts.append('via identity?')
    if row.get('derived') or row.get('inferred') or row.get('estimated'):
        parts.append('inferred')
    if row.get('amendment'):
        parts.append('amended')
    if row.get('weight') is not None:
        parts.append(str(row['weight']))
    elif row.get('likelihood'):
        parts.append(row['likelihood'])
    return ' '.join(parts)


def _source(row):
    refs = row.get('sources') or row.get('provenance') or []
    return f' [{refs[0]}]' if refs else ''


def _excerpt(value, language, limit):
    text = _plain(value, language)
    if len(text) <= limit:
        return text
    head = text[:limit - 1]
    return (head.rpartition(' ')[0] or head) + '…'


def _events(person, language, *, cite):
    seen = set()
    priority = {'birth': 0, 'death': 1, 'occupation': 2, 'residence': 3, 'marriage': 4}
    for event in sorted(person.get('events', []), key=lambda e: priority.get(e.get('type'), 5)):
        kind = event.get('type') or event.get('tag', '')
        details = ' '.join(filter(None, (_plain(event.get(k), language, 55) for k in ('date', 'place'))))
        value = _plain(event.get('value'), language, 48)
        if value and value not in ('Y', 'N'):
            details = (details + ' ' + value).strip()
        if details:
            seen.add(kind)
            yield f'{kind} {details} ({_status(event, "event")})' + (_source(event) if cite else '')
    card = person.get('cardPresentation') or {}
    for kind in ('birth', 'death'):
        if kind not in seen and card.get(kind):
            yield f'{kind} {_plain(card[kind], language, 48)} (card {card.get(kind + "Kind", "unspecified")})'


_LIFE = re.compile(r'occup|profess|residen|census|household|mov[ei]|migrat|work|zawód|zamiesz|'
                   r'занят|професс|служб|работ|старшин|жител|жив[её]|жилец|жил[аеи]?\b|двор|переезд|перепис|возраст', re.I)


def _facts(person, language):
    facts = [row for row in person.get('facts', []) if not row.get('detailOnly') and row.get('text')
             and row.get('label') not in ('names', 'events', 'document')]

    def priority(row):
        label = _plain(row.get('label') or row.get('type'), language)
        if re.search('search|catalog|coverage|поиск|каталог|охват', label, re.I):
            return 5
        if re.search('occup|profess|zawód|занят|професс|старшин', label, re.I):
            return -1
        if _LIFE.search(label):
            return 0 if row.get('status') == 'verified' else 1
        if row.get('status') == 'conflict':
            return 2
        return 3 if _LIFE.search(_plain(row['text'], language, 120)) else 4

    for fact in sorted(facts, key=priority):
        label = _excerpt(fact.get('label') or fact.get('type'), language, 42)
        yield ' '.join(filter(None, [label, _excerpt(fact['text'], language, 96),
                                     '(' + _status(fact) + ')'])) + _source(fact)


def _links(graph, focus):
    """Keep the two edges through a shared parent. A list of candidates never makes a couple."""
    people = graph['people']
    focus = set(focus)
    parents = defaultdict(list)
    pairs = []
    edges = {(e['parent'], e['child']) for e in graph['edges']}
    for e in graph['edges']:
        parents[e['child']].append((e['parent'], e))
    for e in graph.get('associations', []):
        a, b = e.get('from'), e.get('to')
        if a not in people or b not in people:
            continue
        if e.get('type') == 'possible_parent':
            parents[b].append((a, e))
        elif e.get('type') == 'possible_ancestor':
            pairs.append((b, a, 'possible_ancestor', e))
        elif e.get('type') in {'spouse', 'sibling', 'same_household', 'possible_identity'}:
            pairs.append((a, b, e['type'], e))
    for family in graph.get('families', []):
        a, b = family.get('husband'), family.get('wife')
        if a and b:
            pairs.append((a, b, 'spouse', family))
        if not (a or b):
            members = set(family.get('children', []))
            for child in sorted(focus & members):
                pairs.extend((child, other, 'family sibling?', family) for other in sorted(members - {child}))
        for child in family.get('children', []):
            for parent in (a, b):
                if parent and (parent, child) not in edges:
                    parents[child].append((parent, dict(family, type='family')))
    for pid in sorted(focus):
        for row in people[pid].get('probableIdentities', []):
            pairs.append((pid, row['alias'], 'possible_identity', row))

    def active(row):
        return row.get('status') not in {'rejected', 'disproved', 'declined'}

    up = {p for child in focus for p, link in parents.get(child, []) if active(link)}
    down = {c for c, links in parents.items() if any(p in focus and active(e) for p, e in links)}
    direct = focus | up | down
    for a, b, kind, e in pairs:
        if {a, b} & focus and active(e):
            direct.update((a, b))
    for child, links in parents.items():
        for parent, e in links:
            if not active(e):
                continue
            if child in focus:
                tier = 0
            elif parent in focus:
                tier = 1
            elif parent in up:
                tier = 2
            elif child in down or child in direct and parent in direct:
                tier = 3
            else:
                continue
            kind = {'possible_parent': 'parent?', 'family': 'family parent'}.get(e.get('type'), 'parent')
            yield tier, child, parent, kind, e
    for a, b, kind, e in pairs:
        if active(e) and ({a, b} & focus or {a, b} <= direct):
            yield (0 if {a, b} & focus or {a, b} <= up else 3), a, b, kind, e


def household(graph, focus, language, aliases, *, compact=False):
    """An ordered stream of whole lines. A prefix never points at a missing name."""
    links = sorted(_links(graph, focus), key=lambda x: (x[0], x[1], x[3], x[2]))
    numbers, details = {}, []

    def name(pid):
        if pid in numbers:
            return
        number = numbers[pid] = len(numbers) + 1
        person = graph['people'][pid]
        names = _names(person)
        if names and any(n.get('type') == 'amended' for n in person.get('names', [])):
            names[0] += ' (amended)'
        shown = names[:1] if compact else names[:2]
        line = f'{number}{"*" if pid in focus else ""} ' + ' / '.join(shown) + f' [{pid}]'
        if pid in aliases:
            line += ' = ' + ', '.join(aliases[pid])
        if person.get('life_assessment', {}).get('status') == 'dead':
            events = list(_events(person, language, cite=pid in focus))
            if events and not compact:
                line += ' ' + events.pop(0)
            facts = list(_facts(person, language))
            if pid in focus:
                details.append((number, events[:1] + facts[:2] + events[1:3] + facts[2:3]))
            elif events or facts:
                details.append((number, (events + facts)[:1]))
        yield line

    yield '* focus' if compact else '* focus. Siblings conditional on both parent links. [] IDs and sample citations.'
    for pid in focus:
        yield from name(pid)
    grouped = defaultdict(list)
    for tier, a, b, kind, row in links:
        grouped[tier, a, kind].append((b, row))
    for (_, a, kind), group in grouped.items():
        yield from name(a)
        endpoints = []
        for b, row in group:
            yield from name(b)
            status = _status(row, 'export' if 'children' in row or 'husband' in row else 'unspecified')
            if kind == 'spouse' and all(graph['people'][p].get('life_assessment', {}).get('status') == 'dead'
                                        for p in (a, b)):
                wedding = next((e for e in row.get('events', []) if e.get('type') == 'marriage'), None)
                if wedding:
                    status += ' ' + next(_events({'events': [wedding]}, language, cite=False), '')
            endpoints.append(f'{numbers[b]} {status}')
        yield f'{kind} of {numbers[a]} · ' + ', '.join(endpoints)
    for selected in (True, False):
        for index in range(6):
            for number, rows in details:
                if (number <= len(focus)) == selected and index < len(rows):
                    yield f'{number} {rows[index]}'


def question(row, language, width):
    """Quote competing labels and the author's numbers. An unknown share remains separate."""
    q = row['data']
    parts = []
    for v in q.get('versions', []):
        label = _excerpt(v.get('label') or v.get('id'), language, width)
        state = v.get('state')
        qualification = f' ({state})' if state in ('rejected', 'disproved', 'withdrawn', 'retired') else ''
        parts.append(f'{v.get("weight", "?")} {label}{qualification}')
    if q.get('unknown_weight') is not None:
        parts.append('unknown ' + str(q['unknown_weight']))
    return q['id'] + ' | ' + ' / '.join(parts)


def grounds(row, language):
    q = row['data']
    for v in q.get('versions', []):
        sides = []
        for side in ('for', 'against'):
            for argument in v.get(side, [])[:1]:
                sides.append(side + ' ' + _excerpt(argument.get('text'), language, 115) + _source(argument))
        if sides:
            yield f'{q["id"]}/{v["id"]} ' + ' | '.join(sides)
