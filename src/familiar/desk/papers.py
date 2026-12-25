"""Home decisions on requests submitted through the desk's feedback inbox."""

import json
import re
import uuid
from datetime import UTC, datetime

from familiar.checks.engine import life_status, load, record_path
from familiar.instance.paper_withdrawals import KIND, PATH, REASONS, paper_id, rows
from familiar.instance.subjects import explicit_subjects
from familiar.instance.writer import _desk_lock, _replace_input
from familiar.tree.builder import read_graph

from .model import decision, source


def valid_request(data):
    return (data.get('kind') == KIND and paper_id(data.get('subject'))
            and data.get('text') in REASONS and 'files' not in data)


def paper(instance, ident, graph=None):
    if not paper_id(ident):
        raise ValueError('Use the paper ID from its page or the inbox')
    active = source(instance)
    if graph is None:
        graph = read_graph(active, family_display=True)
    sources = graph.get('sources', {})
    key = ident
    if ident.startswith('/'):
        key = next((name for name, row in sources.items() if ident in (row.get('asset'), row.get('image'))), ident)
    sid = sources.get(key, {})
    attached = next((item for person in graph.get('people', {}).values() for item in person.get('media', [])
                     if item.get('asset') == ident and not item.get('photo')), {}) if ident.startswith('/') else {}
    rid = sid.get('record') or attached.get('record') or key
    file = record_path(active, rid)
    record = load(file, {})
    if not record and not attached and not any(sid.get(field) for field in ('asset', 'image', 'local', 'record')):
        raise ValueError('Paper is no longer present in the family catalogue')
    aliases = {ident, rid, key} | {name for name, row in sources.items() if row.get('record') == rid}
    return active, graph, rid, record, aliases


def giver(instance, record):
    locator = (record.get('source') or {}).get('locator', '')
    if not isinstance(locator, str):
        return {}
    match = re.match(r'^family/feedback/inbox/([a-f0-9-]{36})\.json(?:#|$)', locator.replace('\\', '/'))
    if not match:
        return {}
    return load(instance._inside(f'family/feedback/inbox/{uuid.UUID(match[1])}.json'), {}).get('sender', {})


def canonical(graph, person):
    aliases = graph.get('identityAliases', {})
    return aliases.get(person, person)


def judgment(instance, envelope, graph=None):
    if not valid_request(envelope):
        raise ValueError('Invalid paper withdrawal request')
    sender = envelope.get('sender') or {}
    if not sender.get('username') or not (sender.get('sub') or sender.get('loopback') is True):
        return 'ask-owner'
    if sender.get('role') == 'owner':
        return 'carry-out'
    if sender.get('role') != 'reader' or not sender.get('person'):
        return 'ask-owner'
    active, graph, _, record, _ = paper(instance, envelope['subject'], graph)
    donated_by = giver(instance, record)
    if donated_by.get('sub') and donated_by['sub'] == sender['sub']:
        return 'carry-out'
    pid = canonical(graph, sender['person'])
    owner = record.get('person')
    if isinstance(owner, dict):
        owner = owner.get('id')
    subjects = explicit_subjects(record)
    if not owner and len(subjects) == 1:
        owner = subjects[0]
    person = graph['people'].get(pid)
    if (owner and pid == canonical(graph, owner) and person
            and life_status(person, load(active.path('privacy'), {})) == 'living'):
        return 'carry-out'
    return 'ask-owner'


def sole_claims(graph, aliases):
    """The host sees which claims to check before accepting them again."""
    for pid, person in graph.get('people', {}).items():
        for field in ('facts', 'events', 'names', 'notes'):
            for row in person.get(field) or []:
                refs = set([*(row.get('sources') or []), *(row.get('provenance') or [])])
                if row.get('record'):
                    refs.add(row['record'])
                if refs and refs <= aliases:
                    yield {'person': pid, 'kind': field, 'label': row.get('label') or row.get('eventType'),
                           'claim': row.get('text') or row.get('basis') or row.get('display')
                           or row.get('date') or row.get('value')}


def line(row):
    return json.dumps(row, ensure_ascii=False, separators=(',', ':')) + '\n'


def lock(instance):
    return _desk_lock(instance.path('state') / 'paper-withdrawal.lock', 'paper withdrawal', blocking=True)


def save(instance, decisions):
    target = instance._inside(PATH)
    target.parent.mkdir(parents=True, exist_ok=True)
    _replace_input(target, ''.join(map(line, decisions.values())).encode('utf-8'))


def withdraw(instance, ident, *, reason=None, request=None, witness=None, apply=False, graph=None):
    sender = None
    if request:
        request = str(uuid.UUID(request))
        envelope = load(instance._inside(f'family/feedback/inbox/{request}.json'), {})
        if judgment(instance, envelope, graph) != 'carry-out':
            raise ValueError('Ask the owner. The owner can withdraw directly with the paper ID and reason.')
        ident, reason = envelope['subject'], envelope['text']
        sender = envelope['sender']
    if reason not in REASONS:
        raise ValueError('Choose a withdrawal reason')
    _, graph, rid, record, aliases = paper(instance, ident, graph)
    if sender is None:
        sender = {'role': 'owner', 'username': json.loads(decision(instance)[1])['host']}
    row = {'paper': rid, 'reason': reason, 'by': {key: sender[key] for key in ('username', 'person') if sender.get(key)},
           'at': datetime.now(UTC).isoformat(timespec='seconds')}
    if request:
        row['request'] = request
    if reason == 'working-note':
        pid = witness or giver(instance, record).get('person')
        if pid:
            pid = canonical(graph, pid)
            if pid not in graph['people'] or not graph['people'][pid].get('name'):
                raise ValueError('The narrator must be a named person on the tree')
            row['giver'] = {'person': pid, 'name': graph['people'][pid]['name']}
    if apply:
        with lock(instance):
            decisions = rows(instance)
            if rid in decisions:
                row = decisions[rid]
            else:
                decisions[rid] = row
                save(instance, decisions)
    return {'state': 'withdrawn' if apply else 'dry-run', 'decision': row,
            'review': list(sole_claims(graph, aliases)) if reason == 'not-ours' else [],
            'claims': 'research review' if reason == 'not-ours' else 'kept'}


def inbox_row(instance, envelope, graph=None):
    ident = envelope['id']
    recorded = {row.get('request') for row in rows(instance).values()}
    if ident in recorded:
        return f'Paper removal {ident}: withdrawn'
    try:
        if judgment(instance, envelope, graph) == 'carry-out':
            return (f'Paper removal {ident}: run familiar --root "{instance.root}" '
                    f'desk paper withdraw --request {ident} --apply')
        return f'Paper removal {ident}: ask the owner ({envelope["subject"]})'
    except ValueError:
        return f'Paper removal {ident}: paper not found; ask the owner'
