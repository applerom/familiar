# START_MODULE_CONTRACT: MOD-TREE-CUT
# PURPOSE: Walk the lines of one or more people and open at their meeting.
# PRD_REF: docs/PRD.md#FEATURES
# INVARIANTS:
# - partners are added after descent [test: tests/gate/test_reader_parts.py::test_guest_stops_at_the_cut]
# - adding partners never adds their other relatives [review: engine lead]
# CHANGES_WITH:
# - MOD-TREE-BUILDER (canonical parent links and unions)
# :END_MODULE_CONTRACT
"""A cut decides membership. It never grants access to a person or a paper."""
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from tomllib import loads


def _fold(text):
    return ''.join(c for c in unicodedata.normalize('NFD', text.casefold().replace('ł', 'l'))
                   if not unicodedata.combining(c))


@dataclass(frozen=True)
class Nest:
    root: str
    surnames: frozenset[str]
    villages: frozenset[str]

    @classmethod
    def parse(cls, row, roots):
        if set(row) != {'root', 'surnames', 'villages'} or row['root'] not in roots:
            raise ValueError('A nest needs a clan root, surnames and villages')

        def forms(key):
            values = row[key]
            if not isinstance(values, list) or not values or not all(isinstance(v, str) and v.strip() for v in values):
                raise ValueError(f'A nest needs a list of {key}')
            return frozenset(_fold(v.strip()) for v in values)

        return cls(row['root'], forms('surnames'), forms('villages'))

    def surname(self, person):
        names = [person.get('name'), person.get('namePresentation', {}).get('maidenSurname')]
        names.extend(n.get('surname') or n.get('display') for n in person.get('names', []))
        return any(self.surnames.intersection(re.findall(r'[^\W\d_]+', _fold(n))) for n in names if n)

    def matches(self, person):
        return self.surname(person) and any(
            _fold(part.strip()) in self.villages for event in person.get('events', [])
            for part in (event.get('place') or '').split(','))


@dataclass(frozen=True)
class Cut:
    roots: tuple[str, ...]
    ancestor: str | None = None
    representative: str | None = None
    nests: tuple[Nest, ...] = ()
    guest_generations: int | None = None

    @classmethod
    def read(cls, text):
        return cls.parse(loads(text))

    @classmethod
    def parse(cls, row):
        extra = row.keys() - {'from', 'ancestor', 'representative', 'guest_generations', 'nest', 'title', 'version', 'coverage', 'fact'}
        if extra:
            raise ValueError('Unknown cut fields: ' + ', '.join(sorted(extra)))
        roots = row.get('from')
        if not isinstance(roots, list) or not roots or not all(isinstance(p, str) and p.strip() for p in roots):
            raise ValueError('from needs one or more person ids')
        for key in ('ancestor', 'representative'):
            if key in row and (not isinstance(row[key], str) or not row[key].strip()):
                raise ValueError(f'{key} needs a person id')
        steps = row.get('guest_generations')
        if steps is not None and (type(steps) is not int or steps < 0 or not row.get('ancestor')):
            raise ValueError('guest_generations needs an ancestor and a non-negative generation count')
        return cls(tuple(dict.fromkeys(roots)), row.get('ancestor'), row.get('representative'),
                   tuple(Nest.parse(n, roots) for n in row.get('nest', [])), steps)

    def branch(self, graph):
        return self.audience(graph, graph['people'].keys())[:3]

    def audience(self, graph, opened):
        """Trace the descent first. A local household never supplies a missing link."""
        people = graph['people']
        if not set(self.roots) <= people.keys():
            raise ValueError('The clan starts with an unknown person')
        down, up, partners = defaultdict(set), defaultdict(set), defaultdict(set)
        for kind, a, b in kinship(graph, people):
            if kind == 'parent':
                down[a].add(b)
                up[b].add(a)
            elif kind in ('spouse', 'parents'):
                partners[a].add(b)
                partners[b].add(a)
        clans = defaultdict(set)

        def descend(root, todo):
            while todo:
                pid = todo.pop()
                if root not in clans[pid]:
                    clans[pid].add(root)
                    todo.extend(down[pid])

        for root in self.roots:
            descend(root, [root])
        joined = set(clans).union(*(partners[p] for p in clans))
        if self.representative and self.representative not in clans:
            raise ValueError('The representative must descend from a clan root')
        meeting = next((p for p in people if p in clans and p in opened and any(
            q in clans and clans[p].isdisjoint(clans[q]) for q in partners[p])), self.roots[0])
        for nest in self.nests:
            members = {p for p in people if p not in joined and nest.matches(people[p])}
            # A parent named by the child's record need not have an event of
            # their own in the village. Keep the household without inventing one.
            parents = {q for p in members for q in up[p] if q not in joined and nest.surname(people[q])}
            descend(nest.root, list(members | parents))
        chosen = set(clans).union(*(partners[p] for p in clans))
        if (self.ancestor or meeting) not in chosen:
            raise ValueError('The guest ancestor or clan root is outside the visible cut')

        # Keep both partners' own colours. A child of two lines follows the father.
        fathers = {(r.get('parent'), r.get('child')) for r in [*graph.get('edges', []), *graph.get('associations', [])]
                   if r.get('role') in ('father', 'отец')}
        colour = {p: p for p in self.roots}
        active = set()

        def inherit(pid):
            if pid not in colour:
                active.add(pid)
                parents = sorted((p for p in up[pid] if p in clans and p not in active),
                                 key=lambda p: ((p, pid) not in fathers, (people[p] or {}).get('sex') != 'M', p))
                colour[pid] = inherit(parents[0]) if parents else next(r for r in self.roots if r in clans[pid])
                active.remove(pid)
            return colour[pid]

        groups = {p: [inherit(p)] for p in sorted(chosen) if p in clans}
        for p in chosen - groups.keys():
            if mates := sorted(partners[p] & clans.keys()):
                groups[p] = [inherit(mates[0])]
        return chosen, self.ancestor or meeting, groups, chosen - joined


def kinship(graph, allowed):
    """Canonical endpoints, with uncertainty retained. Co-parents need not have married."""
    links = {}
    parents = defaultdict(set)

    def add(kind, a, b, uncertain):
        if a == b or a not in allowed or b not in allowed:
            return
        if kind != 'parent' and a > b:
            a, b = b, a
        key = kind, a, b
        links[key] = links.get(key, True) and uncertain
        if kind == 'parent':
            parents[b].add(a)

    def tentative(row):
        return bool(row.get('derived') or row.get('status', 'export') not in
                    ('export', 'verified', 'accepted', 'confirmed'))

    for row in [*graph.get('edges', []), *graph.get('associations', [])]:
        if row.get('status') in ('rejected', 'disproved', 'declined') or row.get('identity'):
            continue
        if row.get('parent') and row.get('child'):
            add('parent', row['parent'], row['child'], tentative(row))
        elif row.get('type') in ('spouse', 'sibling'):
            add(row['type'], row.get('from'), row.get('to'), tentative(row))
    for row in graph.get('families', []):
        if row.get('status') not in ('rejected', 'disproved', 'declined'):
            add('spouse', row.get('husband'), row.get('wife'), tentative(row))
    for child, pair in parents.items():
        if len(pair) == 2:
            a, b = sorted(pair)
            if ('spouse', a, b) not in links:
                add('parents', a, b, links['parent', a, child] or links['parent', b, child])
    return links


def household_count(graph, hidden):
    """Count the displayed tree's unjoined components with a named member."""
    remaining = set(graph['people'])
    loose = set(graph['unjoined'])
    allowed = loose | set(hidden)
    neighbours = defaultdict(set)
    for row in [*graph['edges'], *graph['associations'], *graph['families']]:
        a = row.get('parent') or row.get('from') or row.get('husband')
        b = row.get('child') or row.get('to') or row.get('wife')
        if a in remaining and b in remaining:
            neighbours[a].add(b)
            neighbours[b].add(a)
    count = 0
    while remaining:
        family = [remaining.pop()]
        for person in family:
            found = remaining & neighbours[person]
            family.extend(found)
            remaining -= found
        count += graph['root'] not in family and not loose.isdisjoint(family) and allowed.issuperset(family)
    return count


def anonymous_kin(graph, chosen, shown):
    """Number private places by their neighbourhood, without encoding a source id or a sex.

    The same edition must be reproducible for independent review. Refine groups
    by their ties to visible slots and then to other groups. Indistinguishable
    siblings have interchangeable slots. Only neutral endpoints leave here.
    """
    private = chosen - shown.keys()
    if not private:
        return {}, []
    links = [(kind, a, b, unsure) for (kind, a, b), unsure in kinship(graph, chosen).items()
             if kind != 'parents' and (a in private or b in private)]
    near = defaultdict(list)
    for kind, a, b, unsure in links:
        near[a].append((kind, unsure, b))
        near[b].append(('child' if kind == 'parent' else kind, unsure, a))
    groups = {p: 0 for p in graph['people'] if p in private}
    while True:
        signature = {p: (group, tuple(sorted((kind, unsure, shown.get(q, ''), groups.get(q, -1))
                                              for kind, unsure, q in near[p]))) for p, group in groups.items()}
        labels = {s: n for n, s in enumerate(sorted(set(signature.values())))}
        refined = {p: labels[s] for p, s in signature.items()}
        if refined == groups:
            break
        groups = refined
    slots = {p: f'g-{n}' for n, p in enumerate(sorted(groups, key=groups.get), len(shown) + 1)}
    ids = shown | slots
    neutral = []
    for kind, a, b, unsure in links:
        x, y = ids[a], ids[b]
        if kind != 'parent' and x > y:
            x, y = y, x
        neutral.append((kind, x, y, unsure))
    return slots, sorted(neutral)
