# START_MODULE_CONTRACT: MOD-TREE-REVISIONS
# PURPOSE: Apply documentary decisions and archive workshop notes without rewriting their inputs.
# PRD_REF: docs/PRD.md#FORMS
# INVARIANTS:
# - decisions name an existing target and retain prior claims with their retirement reason [review: engine lead]
# - a copy from a later package cannot make an earlier fact replacement ambiguous [test: tests/gate/test_data_guarantees.py::test_contribution_decisions_follow_path_order_after_a_retry]
# - each documentary birth or death replaces earlier events of its own type in package order [test: tests/gate/test_data_guarantees.py::test_contribution_decisions_follow_path_order_after_a_retry]
# - a decision that puts a link below the drawn ones takes it off the main line, unless it states main_line [review: engine lead]
# - documentary relationship acceptance does not promote another relationship or family member [review: engine lead]
# - when a documentary decision confirms a relationship, omitted confidence stays in the prior claim [review: engine lead]
# - archiving is limited to already identifiable workshop text; a legacy instruction keeps its evidence on the card [review: engine lead]
# - coverage, source locators and descriptions of book fields can be filed without filing a personal claim [review: engine lead]
# CHANGES_WITH:
# - MOD-TREE-CONTRIBUTIONS (atomic package application)
# - MOD-READER-GRAPH (finalized events reach the reader)
# :END_MODULE_CONTRACT
import copy
import re

from .identities import DRAWN_LINK


_EDIT_ORDER = re.compile(
    r'(?:^|[.!?]\s+)(?:add|replace|keep|detach|remove|добавить|заменить|оставить|отцепить|удалить)\b',
    re.IGNORECASE,
)
_SEARCH_LABEL = re.compile(
    r'^(?:search (?:coverage|for)|index (?:search|coverage)|(?:nearby )?record coverage|покрытие\s|поиск\s|'
    r'пределы? поиска\b|уточнение локатора\b|рождения \d{4}.*\bпроверены\b)'
    r'|\b(?:индекс пропускает|проверка индекса|пока индекс|книга \d{4}[-–]\d{4})\b'
    r'|[·:]\s*поиск\b', re.IGNORECASE,
)
_SEARCH_TEXT = re.compile(
    r'\b(?:index|catalogue|register|read|searched|checked|holdings|выдач\w*|индекс\w*|каталог\w*|'
    r'указател\w*|прочита\w*|просмотр\w*|проверен\w*|книг\w*|не выявлен\w*|кадр\w*|скан\w*|опись|оригинал\w*)\b',
    re.IGNORECASE,
)
_BOOK_LABEL = re.compile(
    r'^(?:register (?:language|fields|columns)|parish inventory|(?:контекст|история|опись) прихода|приходские книги)\b'
    r'|\b(?:language of (?:act|the register|the .* documents)|confession of parish/book|'
    r'(?:language|nationality|citizenship|confession|self-identification)[ -]fields?|'
    r'язык (?:акта|книги|.*записи|.*заголовка)|графы (?:книги|формуляра)|предел чтения .* в строке|'
    r'контекст (?:документа|источника|.*книги))\b', re.IGNORECASE,
)
_BOOK_TEXT = re.compile(
    r'^(?:[^·\n]{1,30} · ){0,2}(?:the register (?:is written|has columns)|'
    r'(?:the )?parish inventory (?:lists|includes|describes|holds)\b|the source series\b|neither target act\b|'
    r'(?:the |both )?(?:exact |target )*(?:act|originals?)(?: \d+/\d+)? (?:is written|are written|contains no)\b|'
    r'заголовок\b|титул\b|(?:первая )?ячейка\b|текст записи\b|каталог\b|'
    r'(?:в )?официальн\w* указател\w*\b|в опубликованном письме\b|'
    r'в оригинале .*раздел\w*\b|в кадре\b|формуляр\b|граф\w* (?:записи|книги)\b)', re.IGNORECASE,
)


def _workshop_kind(fact):
    scope, text = fact.get('scope'), fact.get('text')
    if (scope not in (None, 'search', 'context') or not isinstance(text, str) or
            any(fact.get(key) for key in ('eventType', 'date', 'record', 'card', 'public_fact', 'assesses_identity'))):
        return None
    label = str(fact.get('label', '')).casefold()
    if ((scope == 'search' and fact.get('assesses_identity') is False) or
            label in {'index coverage gap', 'пробел индекса'}):
        return 'search'
    if (scope in (None, 'search') or fact.get('assesses_identity') is False) and _SEARCH_LABEL.search(label) and _SEARCH_TEXT.search(text):
        return 'search'
    if scope in (None, 'context') and _BOOK_LABEL.search(label) and _BOOK_TEXT.search(text):
        return 'context'
    if (fact.get('status') == 'hypothesis' and
            label in {'accepted working version', 'принятая рабочая версия'} and
            _EDIT_ORDER.search(text)):
        return 'instruction'
    return None


def workshop_target(fact):
    return {'label': fact.get('label'), 'text': fact['text'], 'sources': sorted(set(fact.get('sources', [])))}


def workshop_reason(reason):
    if not isinstance(reason, str) or not reason.strip() or len(reason.splitlines()) != 1:
        raise ValueError('Workshop note needs a one-line reason')


def apply_workshop_note(row, people):
    workshop_reason(row['reason'])
    if 'restored' in row:
        workshop_reason(row['restored']['reason'])
        return
    prior = row['prior']
    if not isinstance(prior.get('text'), str) or not prior['text'].strip():
        raise ValueError('Workshop note needs its literal prior text')
    person = people.get(row['person'], {})
    facts = person.get('facts', [])
    matches = [f for f in facts if f.get('text') == prior['text'] and workshop_target(f) == prior]
    if len(matches) != 1:
        raise ValueError('Workshop note must select one existing fact by label, literal text and source set')
    target, = matches
    kind = _workshop_kind(target)
    if kind is None:
        raise ValueError('Only existing workshop text can be archived; revise a personal claim with a documentary record')
    if kind == 'instruction':
        surviving = {s for f in facts if f is not target and not _workshop_kind(f) for s in f.get('sources', [])}
        surviving.update(s for event in person.get('events', []) for s in event.get('provenance', []))
        if not prior['sources'] or set(prior['sources']) - surviving:
            raise ValueError('Keep the underlying readings in separate card facts or events before archiving the instruction')
    facts.remove(target)


VITAL_EVENT_TAGS = {'birth': 'BIRT', 'death': 'DEAT'}


def _event_fact(event):
    return {'label': 'events', 'eventType': event['type'],
            'text': ' · '.join(str(event[k]) for k in ('date', 'place', 'note', 'cause') if event.get(k)),
            'status': 'verified', 'sources': event['provenance'], 'author': event['author']}


def apply(pack, people, edges, families, sources, check_fact, author, record_ids, later_files):
    from .contributions import Waiting

    def person(pid):
        if pid not in people:
            raise Waiting('Unknown revision person: ' + pid, [pid])
        return people[pid]

    def grounds(row, key='sources'):
        refs = row.get(key)
        if not isinstance(refs, list) or not refs:
            raise ValueError('Revision needs resolved sources')
        if missing := [s for s in refs if s not in sources]:
            raise Waiting('Revision needs resolved sources', missing)
        if not any(sources[s].get('record') in record_ids and sources[s].get('kind') in
                   {'archive-record', 'home-paper', 'record', 'document'} for s in refs):
            records = [sources[s].get('record') for s in refs if sources[s].get('record') not in record_ids]
            if records and all(isinstance(r, str) for r in records):
                raise Waiting('Documentary revision needs a record source', records)
            raise ValueError('Documentary revision needs a record source')
        return refs

    for row in pack.get('relationship_decisions', []):
        check_fact(row)
        refs = grounds(row)
        if bool(row.get('family')) == bool(row.get('parent') or row.get('child')):
            raise ValueError('Select a family union OR a parent/child pair')
        if not row.get('basis') or not row.get('previous_status'):
            raise ValueError('Relationship decision needs basis and previous_status')
        if row.get('family'):
            targets = [f for f in families if f.get('id') == row['family']]
        else:
            person(row['parent']); person(row['child'])
            targets = [e for e in edges if (e.get('parent'), e.get('child')) ==
                       (row['parent'], row['child'])]
        if len(targets) != 1:
            raise ValueError('Relationship decision must select exactly one existing link')
        target = targets[0]
        if target.get('status', 'export') != row['previous_status']:
            raise ValueError('Relationship previous_status changed; inspect the earlier decision')
        links = families if row.get('family') else edges
        at = next(n for n, link in enumerate(links) if link is target)
        target = links[at] = copy.deepcopy(target)  # The accepted link stays as it was if the package fails.
        target.setdefault('history', []).append({k: copy.deepcopy(v) for k, v in target.items() if k != 'history'})
        target.update(status=row['status'], sources=refs, basis=row['basis'],
                      text=row['text'], author=author, derived=False)
        if row['status'] in {'verified', 'accepted', 'confirmed'} and 'confidence' not in row:
            target.pop('confidence', None)
        target.update({key: copy.deepcopy(row[key]) for key in ('confidence', 'weight') if key in row})
        # The story's choice moves with the decision: a link put below the drawn ones, or refused, leaves the main
        # line unless the decision says that the family still tells it.
        weight = target.get('weight')
        if 'main_line' in row:
            target['main_line'] = row['main_line'] is True
        elif target.get('main_line') and (row['status'] in {'conflict', 'rejected', 'disproved'}
                                          or 'weight' in row and type(weight) in (int, float) and weight < DRAWN_LINK):
            target['main_line'] = False
        if row.get('family'):
            target['provenance'] = refs

    for row in pack.get('fact_replacements', []):
        p = person(row['person'])
        prior = row['prior']
        prior_sources = set(prior.get('sources', []))
        matches = [f for f in p.get('facts', []) if f.get('text') == prior.get('text')
                   and set(f.get('sources', [])) == prior_sources]
        # A forward reference can select a later addition. If the prior claim
        # already exists, later copies must not make its selection ambiguous.
        eligible = [f for f in matches if f.get('_contribution_file') not in later_files] or matches
        if len(eligible) != 1 or not row.get('reason'):
            raise ValueError('Fact replacement needs exactly one prior text/source set and a reason')
        fact = row['fact']
        check_fact(fact); grounds(fact)
        p.setdefault('retiredFacts', []).append(dict(eligible[0], retiredBecause=row['reason']))
        for copy_of_prior in matches:
            p['facts'].remove(copy_of_prior)
        p['facts'].append(dict(copy.deepcopy(fact), author=author))

    for pid, events in pack.get('events', {}).items():
        p = person(pid)
        for event in events:
            grounds(event, 'provenance')
            if not event.get('type') or not event.get('date'):
                raise ValueError('Revision event needs type and literal date')
            event = dict(copy.deepcopy(event), author=author, status='verified')
            kind = event['type']
            tag = VITAL_EVENT_TAGS.get(kind)
            event.setdefault('tag', tag or {'marriage': 'MARR'}.get(kind, kind.upper()))
            current = p.setdefault('events', [])
            facts = p.setdefault('facts', [])
            if tag:
                replaced = [old for old in current if old.get('type') == kind or old.get('tag') == tag]
                generated = [_event_fact(old) for old in replaced
                             if all(key in old for key in ('type', 'author', 'provenance'))]
                current[:] = [old for old in current if old not in replaced]
                facts[:] = [fact for fact in facts if fact not in generated]
            if event not in current:
                current.insert(0, event)
                facts.append(_event_fact(event))

    for pid, media in pack.get('media', {}).items():
        p = person(pid)
        for image in media:
            if image.get('sourceSid', image.get('sid')) not in sources or not image.get('asset') or not image.get('title'):
                raise ValueError('Card document needs a source, asset and caption')
            if image not in p.setdefault('media', []):
                p['media'].append(copy.deepcopy(image))
