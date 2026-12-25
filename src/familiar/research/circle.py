# START_MODULE_CONTRACT: MOD-RESEARCH-CIRCLE
# PURPOSE: Find and compare households from the people named in read acts.
# PRD_REF: docs/PRD.md#SOURCE-SEARCH
# INVARIANTS:
# - a held-out act's parents stay hidden; every ranking keeps an unseen household [review: engine lead]
# - a doubtful reading stays visible, counts with half its weight and never drops the act's household [review: engine lead]
# - the command reads private family evidence and writes no decisions [review: engine lead]
# CHANGES_WITH:
# - MOD-ACT-NAMES
# - MOD-MATCH-SCORE
# :END_MODULE_CONTRACT
from collections import Counter, defaultdict
from functools import cached_property

from familiar.instance.gate import boundary, fixed_inputs
from familiar.tree.builder import people_index

from .act_names import GODPARENTS, VISITORS, read_acts
from .match_score import Context

WINDOW = 15
# In our village trial a later baptism came from a couple not met in the previous 15 years in 15 cases of 55.
UNSEEN = 0.25
# The same godfather by both names came back in 9 of 40 couples and never pointed at a wrong one; the sample is small.
SAME_GUEST = 3
SHOWN, ELSEWHERE = 8, 5
PRINCIPALS = frozenset('child father mother groom bride groom-father groom-mother bride-father bride-mother '
                       'deceased spouse'.split())
PAIRS = (('father', 'mother'), ('groom', 'bride'), ('groom-father', 'groom-mother'),
         ('bride-father', 'bride-mother'), ('deceased', 'spouse'))


def label(row):
    return ' '.join(filter(None, (row.get('given'), row.get('maiden') or row.get('surname')))) or row['written']


def usable(value):
    return value and '?' not in value


def certain(row):
    return not row.get('doubt')


def fullness(act):
    """Of two readings of one act take the one that names more people, then the one that doubts fewer."""
    return len(act.named), sum(map(certain, act.named))


class Circle:
    def __init__(self, names, acts):
        self.names, self.acts = names, acts

    def place(self, text):
        return self.names.act_place(text) if text else ''

    def surname(self, text):
        return self.names.surname_class(text)

    def given(self, text):
        return tuple(sorted(self.names.classes(text))) if usable(text) else ()

    def key(self, act):
        if act.year and act.number and act.parish and act.place:
            return (act.event, act.year, act.number, self.place(act.parish), self.place(act.place))
        return (act.record, act.index)

    @cached_property
    def distinct(self):
        # A second transcription is useful, but a second copy of an act is not a second observation.
        acts = {}
        for act in self.acts:
            key = self.key(act)
            if key not in acts or fullness(act) > fullness(acts[key]):
                acts[key] = act
        return list(acts.values())

    def sponsors(self, act, exclude=()):
        result = {}
        for row in sorted(act.roles(GODPARENTS), key=certain):
            for value in (row.get('surname'), row.get('maiden')):
                if (name := self.surname(value)) and name not in exclude:
                    result[name] = value
        return result

    def guests(self, act):
        """Godfathers known by both names: a man, not only his kin."""
        return {(given, self.surname(row.get('surname'))) for row in act.roles({'godfather'})
                for given in self.given(row.get('given')) if self.surname(row.get('surname'))}

    def unsure(self, act):
        read = {self.surname(row.get(field)) for row in act.roles(GODPARENTS) if certain(row) for field in ('surname', 'maiden')}
        return {name for name in self.sponsors(act) if name not in read}

    @cached_property
    def people(self):
        return people_index(self.names.graph)

    def selectors(self, query):
        # A full written name is also a valid selector for households outside the tree.
        if all(' ' in value.strip() for value in query):
            return [(None, value) for value in query]
        return [(self.people[value]['id'], value) if value in self.people else (None, value) for value in query]

    def names_person(self, row, selector, *, allow_name=True):
        pid, written = selector
        if linked := row.get('person'):
            if pid:
                return self.people.get(linked, {}).get('id', linked) == pid
        if not allow_name:
            return False
        if pid:
            names = self.people[pid].get('names', [])
        else:
            if row.get('written') and self.names.place_letters(row['written']) == self.names.place_letters(written):
                return True
            names = [dict(zip(('given', 'surname'), written.split(maxsplit=1)))]
        return any(self.given(row.get('given')) and self.given(row['given']) == self.given(name.get('given'))
                   and self.surname(name.get('surname')) in {self.surname(row.get(field)) for field in ('surname', 'maiden')}
                   and self.surname(name.get('surname')) for name in names)

    def anchors(self, pid):
        for family in self.names.graph.get('families', []):
            husband, wife = family.get('husband'), family.get('wife')
            if husband and wife and pid in (husband, wife, *family.get('children', [])):
                yield ((husband, husband), (wife, wife))

    def matches_pair(self, act, pair, roles=PAIRS):
        for ro, other in roles:
            for left, right in ((ro, other), (other, ro)):
                if self.names_person(act.one(left), pair[0]) and self.names_person(act.one(right), pair[1]):
                    return True
        return False

    def select(self, *, person=None, couple=None, surname=None, place=None):
        pool = [act for act in self.distinct if not place or self.place(act.place) == self.place(place)]
        if not pool:
            return []
        if person:
            if person not in self.people:
                raise ValueError(f'unknown tree person {person!r}')
            pid = self.people[person]['id']
            pairs = list(self.anchors(pid))
            return [act for act in pool if any(self.names_person(row, (pid, person), allow_name=any(
                    self.people.get(subject, {}).get('id') == pid for subject in act.subjects))
                    for row in act.roles(PRINCIPALS)) or any(self.matches_pair(act, pair) for pair in pairs)]
        if couple:
            pair = self.selectors(couple)
            return [act for act in pool if self.matches_pair(act, pair)]
        target = self.surname(surname)
        if not target:
            raise ValueError('enter a surname as read')
        return [act for act in pool if any(target in {self.surname(row.get('surname')),
                self.surname(row.get('maiden'))} for row in act.roles(PRINCIPALS))]

    def mentions(self, act, roles=None):
        for row in act.roles(roles) if roles else act.named:
            for value in dict.fromkeys(filter(None, (row.get('surname'), row.get('maiden')))):
                if group := self.surname(value) or self.names.surname_letters(value):
                    yield group, value, row | act.ref() | {'person_place': row.get('place')}

    def profile(self, acts):
        own = {self.key(act) for act in acts}
        groups = defaultdict(list)
        unnamed_surnames = []
        for act in acts:
            mother = self.surname(act.one('mother').get('maiden'))
            for group, value, row in self.mentions(act, VISITORS):
                groups[group].append(row | {'form': value, 'maternal': group == mother})
            unnamed_surnames.extend(row | act.ref() | {'person_place': row.get('place')}
                                    for row in act.roles(VISITORS) if not (row.get('surname') or row.get('maiden')))
        elsewhere = defaultdict(list)
        for act in self.distinct:
            if self.key(act) in own:
                continue
            for group, value, row in self.mentions(act):
                if group in groups:
                    elsewhere[group].append(row | {'form': value})
        result = []
        for group, mentions in groups.items():
            count = len({(row['record'], row['index']) for row in mentions if usable(row['form'])})
            mentions.sort(key=mention_order)
            result.append({'surname': mentions[0]['form'], 'own': any(group == self.surname(act.one(role).get('surname'))
                                                                      for act in acts for role in ('father', 'groom')), 'forms': sorted({row['form'] for row in mentions}),
                           'acts': count, 'returns': count > 1, 'maternal': any(row['maternal'] for row in mentions),
                           'appearances': mentions, 'elsewhere': sorted(elsewhere[group], key=mention_order)})
        return {'mode': 'profile', 'acts': [act.ref() for act in acts],
                'surnames': sorted(result, key=lambda group: (-group['acts'], group['surname'])),
                'without_surname': sorted(unnamed_surnames, key=mention_order)}

    @cached_property
    def households(self):
        return self.group_households(self.distinct)

    def group_households(self, acts, *, marriages=False):
        """An ambiguous incomplete pair cannot anchor a household."""
        pools = defaultdict(list)
        linked_names = defaultdict(Counter)
        observations = []
        for act in acts:
            if (act.event != 'baptism' and not (marriages and act.event == 'marriage')) or not act.place or not act.year:
                continue
            father, mother = couple_in(act)
            parts = (self.given(father.get('given')), self.surname(father.get('surname')), self.given(mother.get('given')))
            clues = (self.surname(mother.get('maiden')), father.get('person', ''), mother.get('person', ''))
            place = self.place(act.place)
            link = (place, *clues[1:]) if all(clues[1:]) else None
            names = parts if all(parts) else None
            if link and names:
                linked_names[link][names] += 1
            if link or names:
                observations.append((place, link, names, clues, act))
        for place, link, names, clues, act in observations:
            if link:
                preferred = linked_names[link].most_common(1)
                names = preferred[0][0] if preferred else (('person:' + link[1],), '', ('person:' + link[2],))
            pools[(place, *names)].append((clues, act))
        result = {}
        for base, rows in pools.items():
            clues = {clue for clue, _ in rows}
            anchors = {a for a in clues if not any(a != b and fits(a, b) for b in clues)}
            for partial, act in rows:
                matches = [anchor for anchor in anchors if fits(partial, anchor)]
                if len(matches) == 1:
                    result.setdefault((*base, *matches[0]), []).append(act)
        return result

    def target(self, locator):
        record, sep, index = locator.partition(':')
        if sep and (not index.isascii() or not index.isdecimal() or int(index) < 1):
            raise ValueError('use RECORD or RECORD:INDEX with a one-based act index')
        matches = [act for act in self.acts if act.record == record and (not sep or act.index == int(index))]
        if not matches:
            raise ValueError(f'no structured act at {locator!r}')
        if len(matches) != 1:
            raise ValueError('record has several structured acts, use RECORD:INDEX (one-based)')
        return matches[0]

    def rank(self, target, *, place=None, window=WINDOW, past_only=False, exclude=()):
        place = place or target.place
        if target.event != 'baptism' or not place or not target.year:
            raise ValueError('ranking needs a baptism with a known place and year')
        excluded = {self.surname(value) for value in (*exclude, target.one('child').get('surname'))}
        target_marks, unsure, guests = self.sponsors(target, excluded), self.unsure(target), self.guests(target)
        options = [act for act in self.distinct if self.key(act) != self.key(target) and act.year
                   and self.place(act.place) == self.place(place) and in_window(target.year, act.year, window, past_only)]
        rows = []
        # The child's surname is read more often than its parents: another surname's household is no candidate.
        surname = self.surname(target.one('child').get('surname'))
        homes = {home: acts for home, acts in self.group_households(options, marriages=True).items()
                 if not surname or not home[2] or home[2] == surname}
        for seen in homes.values():
            maiden = {self.surname(couple_in(act)[1].get('maiden')) for act in seen} - excluded - {''}
            seen.sort(key=lambda act: (not bool(couple_in(act)[1].get('maiden')), abs(target.year - act.year), act.record))
            repeat = defaultdict(list)
            for act in seen:
                for name in self.sponsors(act, excluded):
                    if name in target_marks:
                        repeat[name].append(act.ref())
            again = {name for act in seen if act.event == 'baptism' for _, name in guests & self.guests(act)}
            matched = [{'surname': value, 'maternal': key in maiden, 'doubt': key in unsure, 'same_guest': key in again,
                        'appearances': repeat.get(key, [])}
                       for key, value in target_marks.items() if key in maiden or key in repeat]
            baptised = any(act.event == 'baptism' and self.sponsors(act, excluded) for act in seen)
            rows.append({'kind': 'seen', 'parents': [label(parent) for parent in couple_in(seen[0])],
                         'score': len(matched), 'ratio': self.weigh(place, matched, bool(maiden), baptised) if target_marks else 1.0,
                         'matches': matched, 'acts': [act.ref() for act in seen]})
        total = UNSEEN + (1 - UNSEEN) * sum(row['ratio'] for row in rows) / len(rows) if rows else 1
        for row in rows:
            row['share'] = round((1 - UNSEEN) * row['ratio'] / len(rows) / total, 3)
        rows.append({'kind': 'unseen', 'score': 0, 'ratio': 1.0, 'share': round((UNSEEN if rows else 1) / total, 3),
                     'matches': [], 'acts': [], 'parents': []})
        rows.sort(key=lambda row: (-row['share'], row['kind'] != 'unseen', row['parents']))
        leading = rows[0] if rows[0]['kind'] == 'seen' and rows[0]['share'] >= 0.5 else None
        return {'mode': 'rank', 'target': target.ref(), 'place': place, 'sponsors': sorted(target_marks.values()),
                'window': window, 'past_only': past_only, 'households': rows,
                'leading': leading}

    def weigh(self, place, matched, maiden_known, baptised):
        """How much likelier these godparents are for this household than for another one of the place."""
        def sign(name):
            return self.names.sign_ratios(name, [self.place(place)], self)
        maternal = [row for row in matched if row['maternal']]
        returning = sorted((row for row in matched if not row['maternal']), key=lambda row: row['doubt'])
        ratio = float(SAME_GUEST) if any(row['same_guest'] for row in matched) else 1.0
        if maiden_known:
            present, absent, _ = sign('maternal_surname')
            ratio *= present ** (0.5 if all(row['doubt'] for row in maternal) else 1) if maternal else absent
        if returning:
            present, _, _ = sign('nonmaternal_surname')
            for i, row in enumerate(returning):
                again = min(len(row['appearances']), 3)  # a surname that came back twice is more than a chance guest
                ratio *= max(present, 1) ** (0.5 ** (i + row['doubt']) * (1 + again) / 2)
        elif baptised and not maternal:
            ratio *= sign('nonmaternal_surname')[1]
        return ratio

    def predict(self, acts, couple, year, window):
        prior = [act for act in acts if act.year and in_window(year, act.year, window, True)]
        baptisms = [act for act in prior if act.event == 'baptism']
        profile = self.profile(baptisms)
        counts = Counter()
        names = {}
        for act in baptisms:
            marks = self.sponsors(act)
            counts.update(marks.keys())
            names.update(marks)
        pair = self.selectors(couple) if prior else ()
        maternal = [(act, act.one('mother').get('maiden')) for act in baptisms]
        maternal.extend((act, act.one('bride').get('maiden')) for act in prior if act.event == 'marriage'
                        and self.matches_pair(act, pair, (('groom', 'bride'),)))
        maiden_basis = [act.ref() | {'surname': surname} for act, surname in maternal if usable(surname)]
        mothers = sorted({row['surname'] for row in maiden_basis})
        expected = [{'surname': names[key], 'acts': count} for key, count in counts.most_common()]
        return profile | {'mode': 'predict', 'year': year, 'window': window, 'expected': expected,
                          'maternal': mothers, 'maiden_basis': maiden_basis,
                          'baptisms_with_surnames': sum(bool(self.sponsors(act)) for act in baptisms)}


def fits(partial, full):
    return all(not p or p == f for p, f in zip(partial, full))


def couple_in(act):
    left, right = ('groom', 'bride') if act.event == 'marriage' else ('father', 'mother')
    return act.one(left), act.one(right)


def mention_order(row):
    return (row['year'] or 0, row['record'], row['index'], row['role'])


def in_window(target, other, window, past_only):
    gap = target - other
    return (1 <= gap <= window) if past_only else abs(gap) <= window


@boundary('research')
def circle(instance, *, person=None, couple=None, surname=None, place=None, act=None, predict=None, rates=False,
           window=WINDOW, past_only=False, exclude=()):
    if window < 1:
        raise ValueError('--window must be at least one year')
    with fixed_inputs():
        index = Circle(Context(instance), read_acts(instance))
        if rates:
            from .act_rates import rates_table
            result = rates_table(index, place=place, window=window, exclude=exclude)
        elif act:
            result = index.rank(index.target(act), place=place, window=window, past_only=past_only, exclude=exclude)
        else:
            acts = index.select(person=person, couple=couple, surname=surname, place=place)
            result = index.predict(acts, couple, predict, window) if predict else index.profile(acts)
        return result | {'structured_acts': len(index.distinct)}


def format_circle(result):
    mode = result['mode']
    if mode == 'rates':
        from .act_rates import format_rates
        yield from format_rates(result)
    elif mode == 'rank':
        yield f"{reference(result['target'])} · {result['place']} · {result['window']} years"
        yield 'Godparent surnames: ' + (', '.join(result['sponsors']) or 'none read')
        shown = [row for i, row in enumerate(result['households']) if i < SHOWN or row['matches'] or row['kind'] == 'unseen']
        for row in shown:
            name = ' / '.join(row['parents']) or 'Household not yet seen'
            marks = ', '.join(m['surname'] + (' (maternal)' if m['maternal'] else '')
                              + (' (the same godfather)' if m['same_guest'] else '') + (' [?]' if m['doubt'] else '')
                              for m in row['matches'])
            yield f"  {row['share']:.0%}  {name}" + (f' · {marks}' if marks else '')
            if row['matches']:
                yield '     ' + ', '.join(reference(act) for act in row['acts'])
        if rest := len(result['households']) - len(shown):
            yield f'  and {rest} more households without a common surname'
        if result['leading'] is None:
            yield 'The recorded households give no single lead.'
    else:
        yield ', '.join(reference(act) for act in result['acts']) or (
            'No earlier baptisms in the window.' if mode == 'predict' else 'No matching structured acts.')
        if mode == 'predict':
            yield f"Prediction for {result['year']} from {result['baptisms_with_surnames']} earlier baptisms with surnames"
            for row in result['expected']:
                yield f"  {row['surname']} · {row['acts']} act(s)"
            if result['maternal']:
                yield '  Mother’s maiden surname: ' + ', '.join(result['maternal'])
                yield '  Read in ' + ', '.join(reference(act) for act in result['maiden_basis'])
        for group in result['surnames']:
            marks = (' · recurs' if group['returns'] else '') + (' · maternal' if group['maternal'] else '')
            yield f"{group['surname']} · {group['acts']} act(s){marks}"
            years = [act['year'] for act in result['acts'] if act['year']]
            near = sorted(group['elsewhere'], key=lambda row: min((abs((row['year'] or 0) - y) for y in years), default=0))
            near = [] if group['own'] else sorted(near[:ELSEWHERE], key=mention_order)
            for label_, rows in (('here', group['appearances']), ('elsewhere', near)):
                for row in rows:
                    doubt = ' [?]' if row.get('doubt') else ''
                    yield f"  {label_} {reference(row)} · {row['role']} · {row['written']}{doubt}"
            if rest := len(group['elsewhere']) - len(near):
                yield f'  and {rest} more elsewhere, --json lists them'
        if result['without_surname']:
            yield 'Participants without a read surname'
            for row in result['without_surname']:
                doubt = ' [?]' if row.get('doubt') else ''
                yield f"  {reference(row)} · {row['role']} · {row['written']}{doubt}"
    yield f"Structured acts in the family: {result['structured_acts']}"


def reference(row):
    return f"{row['record']}:{row['index']}" + (f" ({row['year']})" if row['year'] else '')
