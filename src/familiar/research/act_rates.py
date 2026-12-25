# START_MODULE_CONTRACT: MOD-ACT-RATES
# PURPOSE: Measure surname and naming evidence against other households in the same locality.
# PRD_REF: docs/PRD.md#SOURCE-SEARCH
# INVARIANTS:
# - rates average households before reporting ratios; pairs of their acts are not independent [review: engine lead]
# - doubt and incomplete sponsor readings do not count as absent surnames [review: engine lead]
# - a small corpus shrinks to a stated prior, and identity scoring uses positive matches only [review: engine lead]
# CHANGES_WITH:
# - MOD-RESEARCH-CIRCLE
# - MOD-MATCH-SCORE
# - regions/belarus-podlasie/evidence.toml
# :END_MODULE_CONTRACT
from bisect import bisect_left, bisect_right
from collections import defaultdict
from dataclasses import dataclass
from statistics import mean

from .act_names import GODPARENTS
from .circle import WINDOW, certain

SIGNS = {'maternal_surname': 'Mother’s maiden surname among the godparents',
         'shared_surname': 'Two baptisms share a godparent surname',
         'nonmaternal_surname': 'Two baptisms share a godparent surname outside either mother’s maiden surname',
         'godparent_given': 'Child bears a same-sex godparent’s given name',
         'grandfather_given': 'Grandson bears his paternal grandfather’s given name'}
SURNAME_SIGNS = tuple(SIGNS)[:3]
MIN_HOUSEHOLDS = 5
PRIOR_HOUSEHOLDS = 8
DEFAULT_RATES = {'maternal_surname': (0.25, 0.125), 'shared_surname': (0.30, 0.15),
                 'nonmaternal_surname': (0.20, 0.10)}


class Rate:
    def __init__(self):
        self.matches = self.observations = 0
        self.households = defaultdict(lambda: defaultdict(lambda: [0, 0]))

    def add(self, home, other, matched, *, symmetric=False):
        self.matches += int(matched)
        self.observations += 1
        pairs = [(home, other), (other, home)] if symmetric and home != other else [(home, other)]
        for a, b in pairs:
            count = self.households[a][b]
            count[0] += int(matched)
            count[1] += 1

    def result(self):
        rate = mean(mean(n / d for n, d in peers.values()) for peers in self.households.values()) if self.households else None
        return {'matches': self.matches, 'observations': self.observations,
                'households': len(self.households), 'rate': rate}


@dataclass
class Birth:
    home: tuple
    year: int
    maiden: str
    sponsors: set | None
    given: set
    sex: str = ''
    godparents: set | None = None
    grandfather: set | None = None


def known_names(circle, place):
    sexes, fathers = defaultdict(set), defaultdict(set)
    roles = {'M': {'father', 'godfather', 'groom', 'groom-father', 'bride-father'},
             'F': {'mother', 'godmother', 'bride', 'groom-mother', 'bride-mother'}}
    for act in circle.distinct:
        if not place or circle.place(act.place) == place:
            for sex, allowed in roles.items():
                for row in act.roles(allowed):
                    if certain(row):
                        for name in circle.given(row.get('given')):
                            sexes[name].add(sex)
        for person, parent in (('child', 'father'), ('groom', 'groom-father'), ('bride', 'bride-father')):
            if (pid := act.one(person).get('person')) and (given := circle.given(act.one(parent).get('given'))):
                fathers[pid].add(given)
    return sexes, {pid: set(next(iter(names))) for pid, names in fathers.items() if len(names) == 1}


def births_by_place(circle, place, exclude, naming):
    sexes, fathers = known_names(circle, place) if naming else ({}, {})
    omitted = {circle.surname(value) for value in exclude}
    grouped = defaultdict(list)
    for home, acts in circle.households.items():
        if place and home[0] != place:
            continue
        for act in acts:
            father, mother, child = (act.one(role) for role in ('father', 'mother', 'child'))
            sponsors = list(act.roles(GODPARENTS))
            all_read = ({row['role'] for row in sponsors} == GODPARENTS and all(any(
                        circle.surname(row.get(f)) for f in ('surname', 'maiden')) for row in sponsors))
            skip = omitted | {circle.surname(father.get('surname')), circle.surname(child.get('surname'))}
            marks = set(circle.sponsors(act, skip)) if all_read else None
            child_given = set(circle.given(child.get('given')))
            possible = set().union(*(sexes.get(name, set()) for name in child_given))
            sex = next(iter(possible)) if len(possible) == 1 else ''
            role = {'M': 'godfather', 'F': 'godmother'}.get(sex)
            godparents = set().union(*(circle.given(row.get('given')) for row in sponsors
                                       if role == row['role'] and certain(row)))
            grandfather = fathers.get(father.get('person')) if sex == 'M' else None
            grouped[home[0]].append(Birth(home, act.year, circle.surname(mother.get('maiden')), marks,
                                         child_given, sex, godparents, grandfather))
    return grouped


def measure(circle, place=None, window=WINDOW, exclude=(), *, naming=False):
    signs = SIGNS if naming else SURNAME_SIGNS
    counts = {key: {'same': Rate(), 'other': Rate()} for key in signs}
    if naming:
        counts['godparent_given'].update(siblings_observed=Rate(), siblings_shuffled=Rate())
    coverage = defaultdict(int)
    houses = set()
    for data in births_by_place(circle, place, exclude, naming).values():
        data.sort(key=lambda row: row.year)
        years = [row.year for row in data]
        coverage['baptisms_with_parents'] += len(data)
        houses.update(row.home for row in data)
        for i, a in enumerate(data):
            lo, hi = bisect_left(years, a.year - window), bisect_right(years, a.year + window)
            if a.sponsors is not None:
                coverage['baptisms_with_surnames'] += 1
                if a.maiden:
                    counts['maternal_surname']['same'].add(a.home, a.home, a.maiden in a.sponsors)
                peers = defaultdict(set)
                for b in data[lo:hi]:
                    if a.home != b.home and b.maiden:
                        peers[b.home].add(b.maiden)
                for home, surnames in peers.items():
                    if len(surnames) == 1:
                        counts['maternal_surname']['other'].add(a.home, home, bool(a.sponsors & surnames))
                for b in data[i + 1:hi]:
                    if b.sponsors is None:
                        continue
                    side = 'same' if a.home == b.home else 'other'
                    shared = a.sponsors & b.sponsors
                    counts['shared_surname'][side].add(a.home, b.home, bool(shared), symmetric=True)
                    if a.maiden and b.maiden:
                        counts['nonmaternal_surname'][side].add(a.home, b.home, bool(shared - {a.maiden, b.maiden}),
                                                                symmetric=True)
            if naming:
                named_comparisons(counts, a, data[lo:hi], coverage)
    return ({key: {side: rate.result() for side, rate in sides.items()} for key, sides in counts.items()},
            {'baptisms_with_parents': 0, 'baptisms_with_surnames': 0, 'households': len(houses)} | dict(coverage))


def named_comparisons(counts, a, peers, coverage):
    if not a.sex:
        coverage['baptisms_without_resolved_sex'] += 1
    for key, names in (('godparent_given', a.godparents), ('grandfather_given', a.grandfather)):
        if not names:
            continue
        counts[key]['same'].add(a.home, a.home, bool(a.given & names))
        for b in peers:
            if b.sex == a.sex and b.home != a.home:
                counts[key]['other'].add(a.home, b.home, bool(b.given & names))
    if a.godparents:
        siblings = [b for b in peers if b.home == a.home and b.sex == a.sex and b.godparents]
        if len(siblings) > 1:
            name_rate = counts['godparent_given']
            name_rate['siblings_observed'].add(a.home, a.home, bool(a.given & a.godparents))
            # A random reassignment within the family can also leave a godparent with their own child.
            for b in siblings:
                name_rate['siblings_shuffled'].add(a.home, a.home, bool(a.given & b.godparents))


def quotient(numerator, denominator):
    return numerator / denominator if numerator is not None and denominator else None


def rates_table(circle, place=None, window=WINDOW, exclude=()):
    rates, coverage = measure(circle, circle.place(place), window, exclude, naming=True)
    rows = []
    for key, sides in rates.items():
        p, q = (sides[side]['rate'] for side in ('same', 'other'))
        rows.append({'key': key, 'sign': SIGNS[key], **sides, 'present_ratio': quotient(p, q),
                     'absent_ratio': quotient(1 - p, 1 - q) if p is not None and q is not None else None})
    return {'mode': 'rates', 'place': place, 'window': window, 'coverage': coverage, 'rates': rows}


def enough(sides):
    return all(sides[side]['households'] >= MIN_HOUSEHOLDS for side in ('same', 'other'))


def calibrated(key, prior, sides=None):
    defaults = DEFAULT_RATES[key]
    p, q = (prior.get(key + '_' + side, d) for side, d in zip(('same', 'other'), defaults))
    basis = prior.get('basis', 'engine default for sparse parish-book traces')
    if sides is None or not enough(sides):
        return p, q, f'prior {p:.1%} / {q:.1%}; {basis}'
    estimates = []
    for side, default in (('same', p), ('other', q)):
        n = sides[side]['households']
        estimates.append((sides[side]['rate'] * n + default * PRIOR_HOUSEHOLDS) / (n + PRIOR_HOUSEHOLDS))
    p, q = estimates
    n, m = (sides[side]['households'] for side in ('same', 'other'))
    return p, q, f'family acts {p:.1%} / {q:.1%} after shrinkage ({n} / {m} households; prior weight {PRIOR_HOUSEHOLDS})'


def format_rates(result):
    c = result['coverage']
    yield f"{result['place'] or 'Family corpus'} · {c['households']} households · {c['baptisms_with_parents']} dated baptisms with parents · {result['window']} years"
    yield 'Raw matches / comparisons and household-weighted rates. Controls come from the same locality.'
    for row in result['rates']:
        cells = []
        for side in ('same', 'other'):
            rate = row[side]
            pct = '' if rate['rate'] is None else f" = {rate['rate']:.1%} over {rate['households']} households"
            cells.append(f"{rate['matches']}/{rate['observations']}{pct}")
        present, absent = (f"×{row[key]:.2f}" if row[key] is not None else '—'
                           for key in ('present_ratio', 'absent_ratio'))
        yield f"{row['sign']} · observed {cells[0]} · control {cells[1]} · present {present}, absent {absent}"
        if (siblings := row.get('siblings_observed')) and siblings['observations']:
            shuffled = row['siblings_shuffled']
            yield (f"  Within {siblings['households']} households, {siblings['matches']}/{siblings['observations']} "
                   f"children matched · household-weighted {siblings['rate']:.1%} observed, {shuffled['rate']:.1%} shuffled")
    yield 'Given-name comparisons require a sex supported by named roles; grandfathers additionally require a linked father.'
