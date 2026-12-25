# The personal feedback handler, composed with auth, access and the shared file rules.
# ruff: noqa: F821 -- the functions are defined in the composed sources.
import base64
import json
import os
import uuid
import re
from urllib.parse import unquote
from datetime import datetime, timezone
import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
s3 = boto3.client('s3', config=Config(connect_timeout=2, read_timeout=4,
                  retries={'mode': 'standard', 'total_max_attempts': 2}))
def reply(status, value):
    return {'statusCode': status, 'headers': {'content-type': 'application/json',
        'cache-control': 'no-store', 'x-content-type-options': 'nosniff'},
        'body': json.dumps(value)}
ASK_FIELDS = {'wants', 'private', 'tender', 'via_child', 'ask_state', 'ask_context'}
GUEST_REMARKS_PER_DAY = 20
GUEST_REPLY_SECONDS = 10
GUEST_PERSON_FIELDS = {'surname', 'given', 'maiden_surname', 'birth', 'birth_place', 'death', 'death_place', 'note'}
GUEST_PERSON_RELATIONS = {'father', 'mother', 'child', 'spouse', 'sibling'}


def guest_anchors(principal):
    key = f"site/g/{principal['guest_cut']}/{principal['door']}/{principal['edition']}/proposal-anchors.json"
    try:
        with storage('get_object', Key=key)['Body'] as body:
            return json.load(body)
    except ClientError as error:
        if error.response['Error']['Code'] not in MISSING_OBJECT | {'AccessDenied'}:
            raise
        return {}


def guest_person_payload(data):
    person = data.get('new_person')
    return (data.get('relation') in GUEST_PERSON_RELATIONS and isinstance(person, dict)
            and not set(person) - GUEST_PERSON_FIELDS
            and all(isinstance(value, str) for value in person.values())
            and bool(person.get('given', '').strip() or person.get('surname', '').strip()))


def guest_person_change(principal, previous, identity, data):
    current = own_message(principal, identity)
    fields = ('kind', 'previous', 'new_person', 'relation', 'anchor', 'text')
    if current:
        return reply(200, {'id': identity, 'duplicate': True}) if all(
            current.get(k) == data.get(k) for k in fields) else reply(409, {'error': 'proposal_changed'})
    marks, _ = object_json('site/desk/feedback.json')
    if (marks or {}).get(previous['id'], {}).get('status') in {'read', 'addressed'}:
        return reply(409, {'error': 'proposal_changed'})
    if data['kind'] != 'withdraw_person':
        reserve_guest_remark(principal, identity)
    if not write_inbox(principal, identity, data):
        return reply(409, {'error': 'proposal_changed'})
    return reply(201, {'id': identity})

def ask_valid(data):
    kind = data['kind']
    if kind not in {'ask_answer', 'ask_state'}:
        return not any(k in data for k in ASK_FIELDS)
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,119}', data.get('ask_id', '')):
        return False
    wants = data.get('wants', {})
    state = data.get('ask_state', '')
    context = data.get('ask_context', '')
    if not all(type(data.get(k, False)) is bool for k in ('private', 'tender', 'via_child')):
        return False
    if not isinstance(context, str) or context and not re.fullmatch('[0-9a-f]{16}', context):
        return False
    if kind == 'ask_answer':
        return (not state and isinstance(wants, dict)
                and not set(wants) - {'name', 'patronymic', 'maiden', 'place', 'date', 'photo', 'story'}
                and all(isinstance(v, str) and len(v) <= 1000 for v in wants.values()))
    return (not wants and isinstance(state, str) and (state in ('dont_know', 'private')
            or state.startswith('will_ask:') and 0 < len(state[9:]) <= 200))

def owner_only(data):
    try:
        page = unquote(data.get('page', ''), errors='strict').lower().split('?', 1)[0]
        if '%' in page or '\\' in page or any(ord(c) < 32 for c in page):
            return True
        parts = []
        for part in page.split('/'):
            if part == '..':
                if parts:
                    parts.pop()
            elif part and part != '.':
                parts.append(part.rstrip('.'))
        page = '/' + '/'.join(parts)
    except (TypeError, ValueError, UnicodeError, AttributeError):
        return True
    return (data.get('kind') in {'correspondence_sent', 'correspondence_reply'}
            or data.get('screen', '').lower() == 'correspondence'
            or page.startswith('/desk/correspondence'))


def choice_person(subject, principal):
    if not subject or len(subject) > 200 or principal.get('role') not in {'owner', 'reader'}:
        return {}, principal, False
    index, _ = object_json('site/desk/photo-people.json')
    people = index['people']
    return people, principal | {'person': people.get(principal.get('person'), '')}, index['default']


def guest_remarks(principal, query):
    """Only this guest's inbox, in bounded pages. Never return account or correspondent metadata."""
    if set(query) - {'guest_cut', 'edition', 'cursor', 'ids'}:
        return reply(403, {'error': 'guest_scope'})

    def admit_read(ledger, now):
        if ledger.get('next', 0) > now:
            return ledger, False
        return {'next': now + GUEST_REPLY_SECONDS}, True

    if not update_quota(f"feedback-rate/v2/guest-replies/{principal['sub']}.json", admit_read):
        return reply(429, {'error': 'replies_rate'})
    prefix = inbox_prefix(principal)
    options = {'ContinuationToken': query['cursor']} if query.get('cursor') else {}
    page = storage('list_objects_v2', Prefix=prefix, MaxKeys=30, **options)
    ids = set(query.get('ids', '').split(',')) - {''}
    try:
        marks, _ = object_json('site/desk/feedback.json')
    except ClientError:
        marks = {}
    items = []
    aliases = None
    for obj in page.get('Contents', []):
        if not obj['Key'].startswith(prefix):
            continue
        item, _ = object_json(obj['Key'])
        if not item or not belongs(principal, item) or ids and item['id'] not in ids:
            continue
        mark = (marks or {}).get(item['id'], {})
        visible = {k: item[k] for k in ('id', 'text', 'received_at', 'where') if k in item}
        if item.get('kind') == 'add_person':
            if aliases is None:
                aliases = {person: alias for alias, person in guest_anchors(principal).items()}
            visible.update({k: item[k] for k in ('new_person', 'relation', 'previous', 'kind') if k in item},
                           anchor=aliases.get(item['anchor'], ''), file_count=item.get('file_count', 0))
        elif item.get('kind') == 'withdraw_person':
            visible = {k: item[k] for k in ('id', 'previous', 'kind', 'received_at')}
        items.append(visible | {k: mark[k] for k in ('reply', 'status') if k in mark})
    return reply(200, {'items': items, 'cursor': page.get('NextContinuationToken', '')})


def reserve_guest_remark(principal, identity):
    def reserve(ledger, now):
        recent = {key: at for key, at in ledger.items() if at + UPLOAD_SECONDS > now}
        if identity not in recent:
            if len(recent) >= GUEST_REMARKS_PER_DAY:
                raise Refused('remarks_day')
            recent[identity] = now
        return recent, None

    update_quota(f"feedback-rate/v2/guest-remarks/{principal['sub']}.json", reserve)


def refused(refusal):
    body = refusal.body()
    return reply({'edition_changed': 409, 'remarks_day': 429}.get(body['error'], 400), body)


def feedback_handler(event, context):
    principal = desk_session(event)
    if not principal.get('sub') or principal['sub'] != event.get('headers', {}).get('x-familiar-user'):
        return reply(403, {'error': 'principal'})
    method = event.get('requestContext', {}).get('http', {}).get('method')
    route = event.get('rawPath')
    headers = event.get('headers', {})
    if headers.get('origin') and headers['origin'] != 'https://' + headers.get('x-familiar-host', ''):
        return reply(403, {'error': 'origin'})
    query = event.get('queryStringParameters') or {}
    guest = principal.get('role') == 'guest'
    if guest:
        slug = principal['guest_cut']
        edition = headers.get('x-familiar-edition', '')
        if (headers.get('x-familiar-role') != 'guest' or not re.fullmatch('[0-9a-f]{64}', edition)
                or not re.fullmatch('[a-z0-9][a-z0-9-]{0,62}', slug) or query.get('guest_cut') != slug
                or not principal.get('correspondent_id') or not re.fullmatch('[0-9a-f]{32}', principal.get('door', ''))
                or (route, method) not in {('/api/feedback', 'GET'), ('/api/feedback', 'POST'),
                                           ('/api/feedback/files', 'POST'), ('/api/feedback/file', 'PUT')}):
            return reply(403, {'error': 'guest_scope'})
        if query.get('edition') != edition:
            return reply(409, {'error': 'edition_changed'})
        principal = principal | {'edition': edition}
        if route == '/api/feedback':
            if files_signed_out(principal):
                return reply(403, {'error': 'session_required'})
            if method == 'GET':
                return guest_remarks(principal, query)
    elif principal.get('role') not in {'owner', 'reader'} or 'guest_cut' in query:
        return reply(403, {'error': 'principal'})
    if (route, method) in {('/api/feedback/files', 'POST'), ('/api/feedback/file', 'PUT'),
                           ('/api/feedback/receipt', 'GET')}:
        try:
            if files_signed_out(principal):
                return reply(403, {'error': 'session_required'})
            if method == 'GET':
                identity = str(uuid.UUID(query['id']))
                return reply(200, {'accepted': files_receipt(principal, identity)})
            content_type = headers.get('content-type', '').split(';')[0].strip().lower()
            if method == 'PUT' and content_type == 'application/octet-stream':
                return reply(201, files_put(principal, query, event))
            if method != 'POST' or content_type != 'application/json':
                return reply(415, {'error': 'file_failed'})
            raw = event.get('body') or ''
            if len(raw) > 28000:
                return reply(413, {'error': 'file_failed'})
            result = files_slots(principal, base64.b64decode(raw, validate=True)
                                 if event.get('isBase64Encoded') else raw.encode('utf-8'))
            if guest:
                for part in result.get('uploads', []):
                    part['url'] += '&guest_cut=' + slug + '&edition=' + edition
            return reply(200, result)
        except Refused as refusal:
            return refused(refusal)
        except (ValueError, TypeError, KeyError, UnicodeError):
            return reply(400, {'error': 'file_failed'})
    if event.get('rawPath') != '/api/feedback' or method not in {'POST', 'GET'}:
        return reply(404, {'error': 'not_found'})
    if method == 'GET':
        subject = query.get('subject', '')
        identities = set(query.get('ids', '').split(',')) - {''}
        kind = next((k for k in (GUEST_MEDIA, RESEARCH_SHARE) if query.get(k) == '1'), PHOTO_CHOICE)
        choosing = query.get(kind) == '1'
        people, sender, default = choice_person(subject, principal) if choosing else ({}, principal, False)
        mode = choice_capacity(subject, sender, kind=kind) if subject in people and people[subject] == subject else None
        if choosing and (not mode or files_signed_out(principal)):
            return reply(403, {'error': 'principal'})
        if not identities and (not subject or len(subject) > 200):
            return reply(400, {'error': 'subject_required'})
        items = []
        try:
            marks = json.loads(s3.get_object(Bucket=os.environ['BUCKET'], Key='site/desk/feedback.json')['Body'].read())
        except ClientError:
            marks = {}
        for page in s3.get_paginator('list_objects_v2').paginate(Bucket=os.environ['BUCKET'], Prefix='feedback/inbox/'):
            for obj in page.get('Contents', []):
                if obj['Key'].startswith('feedback/inbox/guest/'):
                    continue
                try:
                    item, _ = object_json(obj['Key'])
                    if not isinstance(item, dict):
                        continue
                except (ValueError, ClientError):
                    continue
                if choosing:
                    if item.get('kind') == kind and (kind != PHOTO_CHOICE or people.get(item.get('subject')) == subject):
                        items.append(item)
                    continue
                if item.get('kind') in CHOICE_KINDS | {'ask_answer', 'ask_state', 'paper_withdrawal'} or amendment_reply(item) or (principal['role'] != 'owner' and (owner_only(item) or item.get('sender', {}).get('sub') != principal['sub'])):
                    continue
                if item.get('id') in identities or subject and any(item.get(k) == subject for k in ('subject', 'anchor', 'question', 'ask_id', 'person')):
                    items.append({k: v for k, v in item.items() if k not in {'status', 'reply'}} | marks.get(item['id'], {}))
        current = family_choice(items, people, kind=kind) if kind != PHOTO_CHOICE else choice_state(items, people, kind=kind).get(subject)
        return reply(200, {'mode': mode, 'choice': current,
                           'default': kind == GUEST_MEDIA or kind == PHOTO_CHOICE and default} if choosing else {'items': items})
    headers = event.get('headers', {})
    if headers.get('content-type', '').split(';')[0].strip().lower() != 'application/json':
        return reply(415, {'error': 'json_required'})
    raw = event.get('body') or ''
    if len(raw) > 28000:
        return reply(413, {'error': 'too_large'})
    try:
        body = base64.b64decode(raw, validate=True) if event.get('isBase64Encoded') else raw.encode('utf-8')
        if len(body) > 20000:
            return reply(413, {'error': 'too_large'})
        data = json.loads(body)
        files = declared(data['files']) if isinstance(data, dict) and 'files' in data else None
        single = isinstance(data, dict) and data.get('file_upload') is True
        allowed = ['amendment_revision', 'anchor', 'ask_id', 'build', 'client_time', 'engine_version', 'feed', 'finding', 'id', 'kind', 'language', 'page', 'person', 'place', 'question', 'relation', 'screen', 'selection', 'step', 'subject', 'text', 'text_mode', 'viewport', 'where']
        if not isinstance(data, dict):
            raise ValueError()
        previous = None
        if guest:
            kind = data.get('kind')
            fields = {'id', 'page', 'kind', 'text', 'where', 'build'}
            if kind in {'remark', 'add_person'}:
                fields.add('files')
            if kind == 'add_person':
                fields.update(('anchor', 'relation', 'new_person', 'previous'))
            if kind == 'withdraw_person':
                fields.add('previous')
            if (kind not in {'remark', 'add_person', 'withdraw_person'} or data.get('page') != '/g/' + slug + '/'
                    or set(data) - fields or 'previous' in data and files
                    or not re.fullmatch(r'(?:\d{1,6}|names|papers|versions|coverage|facts|story|research|g-[1-9]\d{0,5}(?: · [^\r\n<>]{1,200})?)', data.get('where', '0'))):
                return reply(403, {'error': 'guest_scope'})
            check_edition(principal, data.get('build'))
            if 'previous' in data or kind == 'withdraw_person':
                previous = own_message(principal, str(uuid.UUID(data.get('previous', ''))))
                if not previous or previous.get('kind') != 'add_person':
                    return reply(403, {'error': 'guest_scope'})
                data['previous'] = previous['id']
                allowed.append('previous')
            if kind == 'add_person':
                if not guest_person_payload(data):
                    raise ValueError()
                alias = data.get('anchor', '')
                if alias and not re.fullmatch(r'g-[1-9]\d{0,5}', alias):
                    raise ValueError()
                anchor = guest_anchors(principal).get(alias) if alias else (previous or {}).get('anchor')
                if not anchor or previous and anchor != previous['anchor']:
                    return reply(403, {'error': 'guest_scope'})
                data.update(anchor=anchor, subject=anchor)
            elif kind == 'withdraw_person':
                data.update(anchor=previous['anchor'], subject=previous['anchor'], text='')
        elif data.get('kind') == 'withdraw_person':
            return reply(403, {'error': 'guest_scope'})
        if not all(isinstance(data.get(k, ''), str) for k in allowed):
            raise ValueError()
        if not (0 if files or data.get('kind') == 'withdraw_person' else 1) <= len(data.get('text', '').strip()) <= 6000 or len(data.get('text', '')) > 6000:
            raise ValueError()
        if not data.get('kind', '').strip() or not ask_valid(data):
            raise ValueError()
        if data['kind'] == 'paper_withdrawal' and ('files' in data or
                not re.fullmatch(r'[\w.:-]+|/(?:[\w.-]+/)*[\w.-]+', data.get('subject', '')) or
                {'.', '..'}.intersection(data.get('subject', '').split('/')) or
                data.get('text') not in {'working-note', 'private-document', 'not-ours'}):
            raise ValueError()
        if data.get('kind') == 'add_person' and (not data.get('anchor') or data.get('relation') not in {'child', 'spouse', 'parent', 'father', 'mother', 'sibling', 'relative', 'self'}):
            raise ValueError()
        person = data.get('new_person')
        if person is not None and (data.get('kind') != 'add_person' or not isinstance(person, dict) or set(person) - {'surname', 'given', 'patronymic', 'maiden_surname', 'birth', 'birth_place', 'living', 'death', 'death_place', 'known_from', 'told_by', 'kin_words', 'note'}
                or not all(isinstance(v, str) and len(v) <= (4000 if k == 'note' else 200) for k, v in person.items())
                or person.get('living', '') not in {'', 'alive', 'dead', 'unknown'} or person.get('known_from', '') not in {'', 'memory', 'told', 'document'}):
            raise ValueError()
        if any(len(data.get(k, '')) > limit for k, limit in
               [('page', 2048), ('person', 200), ('question', 200), ('ask_id', 200), ('finding', 1000), ('client_time', 40), ('subject', 200), ('anchor', 200), ('relation', 40), ('place', 200), ('where', 1000), ('screen', 80), ('feed', 200), ('step', 40), ('text_mode', 40), ('language', 40), ('selection', 300), ('viewport', 40), ('engine_version', 80), ('build', 100), ('amendment_revision', 64)]):
            raise ValueError()
        if not data.get('page', '').startswith('/') or data['page'].startswith('//'):
            raise ValueError()
        if data['kind'] == RESEARCH_SHARE:
            research_share_payload(data)
        identity = message_id(principal, str(uuid.UUID(data['id'])))
        if previous:
            identity = str(uuid.uuid5(uuid.UUID(previous['id']), 'guest-person-change'))
    except Refused as refusal:
        return refused(refusal)
    except (ValueError, TypeError, KeyError, UnicodeError):
        return reply(400, {'error': 'invalid_feedback'})
    if data['kind'] == 'paper_withdrawal' and (principal['role'] not in {'owner', 'reader'} or files_signed_out(principal)):
        return reply(403, {'error': 'session_required'})
    if (owner_only(data)) and (principal['role'] != 'owner' or not data.get('subject')):
        return reply(403, {'error': 'owner_required'})
    kind = data['kind']
    if kind in CHOICE_KINDS:
        subject = data.get('subject', '')
        people, sender, _ = choice_person(subject, principal)
        if (subject not in people or people[subject] != subject or files
                or not choice_allowed(data, sender) or files_signed_out(principal)):
            return reply(403, {'error': 'principal'})
        principal = sender
        allowed += [kind + '_mode', kind + '_allowed']
        if kind == RESEARCH_SHARE:
            allowed.append('research_share_years')
    data = {k: v for k, v in data.items() if k in allowed or k == 'new_person' or k in ASK_FIELDS}
    if amendment_reply(data):
        if files or not (principal['role'] == 'owner' or principal['role'] == 'reader' and principal.get('person')):
            return reply(403, {'error': 'invalid_feedback'})
        try:
            links, _ = object_json('site/desk/asks-links.json')
        except (ValueError, ClientError):
            return reply(409, {'error': 'invalid_feedback'})
        if not amendment_offered(data, links):
            try:
                previous = own_message(principal, identity)
            except Refused:
                previous = None
            if previous and amendment_reply(previous):
                return reply(200, {'id': identity, 'duplicate': True})
            return reply(409, {'error': 'invalid_feedback'})
        data['amendment_offered'] = True
    data['sender'] = {k: principal.get(k, '') for k in ('sub', 'username', 'role', 'person')}
    if guest:
        data.update(guest_cut=slug, correspondent_id=principal['correspondent_id'], build=edition, screen='guest')
        if kind == 'add_person':
            data['file_count'] = previous.get('file_count', 0) if previous else len(files or [])
    data.setdefault('text', '')
    data.update({'schema_version': 1, 'id': identity, 'received_at': datetime.now(timezone.utc).isoformat()})
    try:
        if previous:
            # Keep scan provenance on the original proposal when its words are corrected.
            data['proposal'] = previous.get('proposal', previous['id'])
            return guest_person_change(principal, previous, identity, data)
        if guest:
            reserve_guest_remark(principal, identity)
        if files:
            if not guest and files_signed_out(principal):
                return reply(403, {'error': 'session_required'})
            created = (single_commit if single else files_commit)(principal, identity, data, files)
        else:
            previous = own_message(principal, identity)
            created = not previous and write_inbox(principal, identity, data)
            if not previous and not created:
                previous = own_message(principal, identity)
            if previous:
                check_edition(principal, previous.get('build'))
                if kind in CHOICE_KINDS and choice_conflict(previous, data):
                    return reply(409, {'error': 'id_conflict'})
    except Refused as refusal:
        return refused(refusal)
    if created:
        return reply(201, {'id': identity})
    return reply(200, {'id': identity, 'duplicate': True} | (
        {'text': previous.get('text', '')} if not files and previous and not amendment_reply(previous) else {}))


def write_inbox(principal, identity, data):
    key = inbox_prefix(principal) + identity + '.json'
    return put_once(key, (json.dumps(data, ensure_ascii=False) + '\n').encode('utf-8'),
                    ContentType='application/json; charset=utf-8')


def handler(event, context):
    if event.get('rawPath', '').startswith('/auth/'):
        return auth(event)
    if event.get('rawPath', '').startswith('/api/access'):
        return access_handler(event, context)
    try:
        return feedback_handler(event, context)
    except (ClientError, BotoCoreError):
        return reply(503, {'error': 'file_failed'})
    except (ValueError, KeyError, TypeError):
        return reply(403, {'error': 'session_required'})
