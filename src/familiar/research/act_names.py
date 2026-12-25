# START_MODULE_CONTRACT: MOD-ACT-NAMES
# PURPOSE: Read literal participants in the family's transcribed acts as private research evidence.
# PRD_REF: docs/PRD.md#FORMS
# INVARIANTS:
# - a named participant never becomes a tree person or a paper subject [review: engine lead]
# - page extracts with an older acts envelope are not named acts [review: engine lead]
# CHANGES_WITH:
# - MOD-RESEARCH-CIRCLE
# - MOD-INSTANCE-RESEARCH-FORMS
# :END_MODULE_CONTRACT
import json
import re
from dataclasses import dataclass

from familiar.instance.gate import files_under, shared

ROLES = frozenset('child father mother godfather godmother groom bride groom-father groom-mother '
                  'bride-father bride-mother witness guarantor deceased spouse declarant signer signed-for'.split())
GODPARENTS = frozenset({'godfather', 'godmother'})
VISITORS = GODPARENTS | {'witness', 'guarantor', 'declarant', 'signer'}  # signed-for is a party of the act
ACT_TEXT = ('date', 'number', 'place', 'parish')
NAME_TEXT = ('given', 'patronymic', 'surname', 'maiden', 'of', 'place', 'person')
YEAR = re.compile(r'^([0-9]{4})(?![0-9])')
PARISH_BOOK = re.compile(r'parish|register|church|baptis|bapt[êe]me|ksi[eę]g|metryk|chrz|paraf|'
                         r'приход|метрич|крещ|кр[её]ст|кост[её]л|[вѣе]нч[аѣ]', re.I)
NAMED_ROLE = re.compile(r'godparent|godfather|godmother|witness|sponsor|chrzestn|świad|swiad|'
                        r'patrin|matrin|testib|воспр[іи]ем|поручител|кр[её]стн|свид[еѣ]тел', re.I)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def named_act(value):
    return isinstance(value, dict) and ('event' in value or 'named' in value)


def act_entries(record):
    rows = record.get('acts')
    if isinstance(rows, list):
        yield from ((index, row) for index, row in enumerate(rows, 1) if named_act(row))


def act_issue(act, index):
    where = f'acts[{index}]'
    if not isinstance(act, dict) or not text(act.get('event')) or not isinstance(act.get('named'), list):
        return f'{where}: enter an event and a named array'
    for field in ACT_TEXT:
        if field in act and not isinstance(act[field], str):
            return f'{where}.{field}: enter text as read'
    for i, row in enumerate(act['named']):
        slot = f'{where}.named[{i}]'
        if (not isinstance(row, dict) or not text(row.get('written'))
                or not text(row.get('role')) or row['role'] not in ROLES):
            return f'{slot}: enter the literal written name and a role: ' + ' '.join(sorted(ROLES))
        for field in NAME_TEXT:
            if field in row and not isinstance(row[field], str):
                return f'{slot}.{field}: enter text or omit it'
        if 'doubt' in row and type(row['doubt']) is not bool:
            return f'{slot}.doubt: enter true or false'
        if 'order' in row and (type(row['order']) is not int or row['order'] < 1):
            return f'{slot}.order: enter the positive pair number'
    return None


def require_acts(record):
    if 'acts' not in record:
        return
    rows = record['acts']
    if not isinstance(rows, list):
        raise ValueError('acts: enter an array of read acts')
    for index, row in enumerate(rows):
        if issue := act_issue(row, index):
            raise ValueError(issue)


def participants(record):
    for _, act in act_entries(record):
        if isinstance(act.get('named'), list):
            yield from (row for row in act['named'] if isinstance(row, dict))


def needs_acts(record):
    """A hint to find parish acts worth structuring, including old page extracts."""
    if (record.get('kind') != 'archive-record' or record.get('record_role') in {'analysis', 'catalogue', 'research-trace'}
            or any(act_entries(record))):
        return False
    labels = str((record.get('title'), record.get('type'), record.get('source')))
    literal = str((record.get('fields'), record.get('reading')))
    return bool(PARISH_BOOK.search(labels) or PARISH_BOOK.search(literal)) and bool(NAMED_ROLE.search(literal))


@dataclass(frozen=True)
class Act:
    record: str
    index: int
    event: str
    date: str
    number: str
    place: str
    parish: str
    named: tuple
    subjects: tuple = ()

    @property
    def year(self):
        return int(match[1]) if (match := YEAR.match(self.date.strip())) else None

    def roles(self, roles):
        return (row for row in self.named if row['role'] in roles)

    def one(self, role):
        # A doubtful ending does not take a parent out of the act; the reading keeps its mark and weighs less.
        rows = list(self.roles({role}))
        rows = [row for row in rows if not row.get('doubt')] or rows
        return rows[0] if len(rows) == 1 else {}

    def ref(self):
        return {key: getattr(self, key) for key in ('record', 'index', 'event', *ACT_TEXT)} | {'year': self.year}


def read_acts(instance):
    def corpus():
        from familiar.instance.gate import file_bytes
        from familiar.instance.paper_withdrawals import Withdrawals
        from familiar.instance.subjects import explicit_subjects, normalized

        root = instance.path('records')
        withdrawals = Withdrawals(instance)
        acts = []
        for path in files_under(root):
            if path.suffix.casefold() != '.json':
                continue
            rid = normalized(path.stem)
            if (decision := withdrawals.linked(rid)) and decision.get('erased'):
                continue
            try:
                raw = file_bytes(path)
                if b'"acts"' not in raw or b'"named"' not in raw:
                    continue
                record = json.loads(raw)
            except (OSError, ValueError):
                continue
            if not isinstance(record, dict) or record.get('record_role') in {'analysis', 'catalogue', 'research-trace'}:
                continue
            try:
                subjects = tuple(explicit_subjects(record))
            except (TypeError, ValueError, AttributeError):
                subjects = ()  # A separate form problem cannot erase a read act from research.
            for index, row in act_entries(record):
                if not act_issue(row, index - 1):
                    acts.append(Act(rid, index, row['event'], *(row.get(field, '') for field in ACT_TEXT),
                                    tuple(row['named']), subjects))
        return acts

    return shared(instance, 'read-named-acts', corpus)
