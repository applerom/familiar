# PURPOSE: Read a person's birth or stated age from their own events and adopted papers.
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from .life import UNCERTAIN, _adopted_records, _birth_bounds, recorded

BIRTH_ROLES = {'child', 'son', 'daughter', 'infant'}
BIRTH = {'birth', 'BIRT'}
CANDIDATE = {'hypothesis', 'possible', 'probable', 'candidate'}
AGE = re.compile(r'(\d{1,3})(?:\s*(?:(?:years?|y\.?|лет|год(?:а)?|л\.|lat|lata|rok|år)'
                 r'|(?P<months>months?|mo\.?|мес\.?|месяц(?:а|ев)?|mies\.?|mån(?:ader)?)'
                 r'|(?P<days>days?|дн\.?|д(?:ень|ня|ней)|dni|д\.|dagar)))?', re.I)
APPROX_AGE = re.compile(r'^(?:около|about|circa|ca\.|około|ok\.|cirka|[~≈])\s*', re.I)


@dataclass(frozen=True)
class BirthReading:
    date: str
    bounds: tuple[int, int]
    age: bool = False
    candidate: bool = False


def candidate(row):
    claims = {row.get(key) for key in ('status', 'confidence', 'testimony')}
    return bool(claims & CANDIDATE and not claims & (UNCERTAIN - CANDIDATE)
                and not any(row.get(key) for key in ('derived', 'identity', 'amendment', 'inferred', 'estimated', 'guess')))


def from_birth(when):
    if not isinstance(when, str) or not (bounds := _birth_bounds(when)):
        return None
    if not recorded({'date': when}):
        return None
    return BirthReading(when, bounds)


def from_age(when, age):
    if not isinstance(when, (str, int)) or not isinstance(age, (str, int)):
        return None
    age = str(age).strip()
    approximate = bool(APPROX_AGE.match(age))
    match = AGE.fullmatch(APPROX_AGE.sub('', age))
    birth = from_birth(str(when))
    if not match or not birth:
        return None
    low, high = birth.bounds
    if not low or high - low > 10:
        return None
    count = int(match[1])
    if count > (1500 if match['months'] else 366 if match['days'] else 125):
        return None
    years = count // 12 if match['months'] else count // 365 if match['days'] else count
    center = (low + high) // 2 - years
    spread = 3 if approximate else 0
    return BirthReading(f'ABT {center}', (low - years - 1 - spread, high - years + spread), True)


def choose(readings):
    """Prefer a literal birth. For ages, prefer a tighter reading agreeing with other observations."""
    rows = list(dict.fromkeys(readings))
    if not rows:
        return None
    return min(rows, key=lambda a: (a.candidate, a.age, -sum(b.bounds[0] <= a.bounds[1] and a.bounds[0] <= b.bounds[1]
                                            for b in rows), a.bounds[1] - a.bounds[0]))


def verified_card_details(person):
    details = {}
    for fact in person.get('facts', []):
        if fact.get('status') in {'verified', 'export'} and fact.get('sources'):
            details.update({key: value for key, value in (fact.get('card_details') or {}).items()
                            if key != 'birth' or from_birth(value)})
    return details


def readings(instance, graph, *, host_private=True, projected=False, locations=None, candidates=False):
    """From explicit participant attributions. A citation alone does not date its card."""
    from familiar.instance.subjects import protected_record, recorded_match

    people, sources = graph['people'], graph.get('sources', {})
    aliases = graph.get('identityAliases', {})
    visible = {sid for sid, source in sources.items() if not projected or source.keys() - {'id', 'kind', '_research_trace'}}
    visible_records = {sources[sid].get('record') for sid in visible if not sources[sid].get('excerpt')}
    result = defaultdict(list)

    def accepts(row):
        return recorded(row) or candidates and candidate(row)

    def add(pid, when, age=None, *, birth=False, provisional=False):
        pid = aliases.get(pid, pid)
        if pid not in people or (not host_private and people[pid].get('living') is not False):
            return
        if reading := from_birth(when) if birth else from_age(when, age):
            if provisional:
                value = reading.date
                if re.fullmatch(r'\d{4}|\d{1,2} [A-Z]{3} \d{4}', value, re.I):
                    value = 'ABT ' + value[-4:]
                reading = BirthReading(value, reading.bounds, reading.age, candidate=True)
            result[pid].append(reading)

    def usable(row, *, required=False):
        refs = row.get('provenance') or row.get('sources') or []
        return accepts(row) and (not required or bool(refs)) and (not projected or all(s in visible for s in refs))

    def place(pid, row, fields=None):
        pid = aliases.get(pid, pid)
        if locations is not None and pid in people:
            fields = fields or {}
            locality = row.get('village') or fields.get('village') or row.get('place') or fields.get('place')
            yard = row.get('household') or row.get('yard') or fields.get('household') or fields.get('yard')
            if isinstance(locality, str):
                locations[pid].append((locality, yard))

    for pid, person in people.items():
        for event in person.get('events', []):
            kind = event.get('type') or event.get('tag')
            own_birth = kind in BIRTH and (event.get('role') or 'child') in BIRTH_ROLES
            if usable(event, required=not own_birth or candidate(event)):
                add(pid, event.get('date'), event.get('age'), birth=own_birth, provisional=candidate(event))
        for fact in person.get('facts', []):
            detail = (fact.get('card_details') or {}).get('birth_age')
            if (isinstance(detail, dict) and fact.get('scope', 'person') == 'person' and usable(fact, required=True)
                    and (fact.get('status') in {'verified', 'export'} or candidates and candidate(fact))):
                add(pid, detail.get('date'), detail.get('age'), provisional=candidate(fact))

    for record in _adopted_records(instance, accepts=accepts):
        if (projected and (protected_record(record) or
                not host_private and record.get('id') not in visible_records)):
            continue
        primary = record.get('person') or {}
        pid = primary if isinstance(primary, str) else primary.get('id') if isinstance(primary, dict) and accepts(primary) else None
        pid = pid or recorded_match(record)
        fields = record.get('fields') or {}
        if pid and isinstance(fields, dict):
            provisional = candidate(record) or isinstance(primary, dict) and candidate(primary)
            add(pid, fields.get('birth'), birth=True, provisional=provisional)
            add(pid, record.get('date') or fields.get('death') or fields.get('marriage'),
                fields.get('age'), provisional=provisional)
            place(pid, record, fields)
        events = [event for event in record.get('events', []) if accepts(event)]
        for node in [record, *events]:
            for subject in node.get('subjects', []):
                if not isinstance(subject, dict) or not accepts(subject):
                    continue
                act = node
                if node is record and not node.get('date') and len(events) == 1 and not events[0].get('subjects'):
                    act = events[0]
                kind = act.get('type') or act.get('tag')
                role = subject.get('role')
                own_birth = kind in BIRTH and role in BIRTH_ROLES
                add(subject.get('person'), act.get('date'), subject.get('age'), birth=own_birth,
                    provisional=any(map(candidate, (record, act, subject))))
                place(subject.get('person'), act | subject,
                      fields if act is record and isinstance(fields, dict) else None)
            if node is not record and pid and not node.get('subjects'):
                kind = node.get('type') or node.get('tag')
                add(pid, node.get('date'), node.get('age'), birth=kind in BIRTH and
                    (node.get('role') or 'child') in BIRTH_ROLES,
                    provisional=candidate(record) or candidate(node) or isinstance(primary, dict) and candidate(primary))
    return result
