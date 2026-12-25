import hashlib
import json
import runpy
import sys
import uuid
from pathlib import Path
from shutil import copytree
from textwrap import dedent
from threading import Lock
from types import SimpleNamespace as NS

import pytest

from familiar.desk.asks import project
from familiar.desk.model import words
from familiar.instance.asks import migrate
from familiar.instance.gate import publication


def test_personal_login_flow_is_not_replaced_by_ambient_requests(monkeypatch):
    monkeypatch.setitem(sys.modules, 'boto3', NS(client=lambda _: None))
    monkeypatch.setitem(sys.modules, 'botocore.exceptions', NS(ClientError=RuntimeError))
    for key in ('SESSION_KEY', 'USER_POOL', 'SESSION_STORE', 'COGNITO_DOMAIN', 'USER_CLIENT'):
        monkeypatch.setenv(key, 'fictional')
    auth = runpy.run_path(str(Path(__file__).parents[2] / 'src/familiar/desk/aws/accounts-auth.py'))
    monkeypatch.setenv('CUSTOM_DESK_HOST', 'house.example.org')
    event = {'rawPath': '/auth/start', 'headers': {'x-familiar-host': 'house.example.org'}}
    started = auth['auth'](event)
    event['cookies'] = [started['cookies'][0].split(';')[0]]
    assert started['statusCode'] == 302 and 'code_challenge=' in started['headers']['location']
    assert 'redirect_uri=https%3A%2F%2Fhouse.example.org%2Fauth%2Fcallback' in started['headers']['location']
    assert 'Domain=' not in started['cookies'][0] and '; Path=/; Secure;' in started['cookies'][0]
    assert auth['auth'](event | {'headers': {'x-familiar-host': 'sibling.example.org'}})['statusCode'] == 400
    assert 'cookies' not in auth['auth'](event | {'rawPath': '/auth/login'})
    event.update(rawPath='/auth/callback', queryStringParameters={'code': 'fictional', 'state': 'wrong'})
    assert auth['auth'](event)['statusCode'] == 400


@pytest.mark.full
def test_family_asks_carry_over_and_private_memory(family, capsys):
    from familiar.cli import main; from familiar.instance.host_cli import deliver
    from familiar.desk.build import assemble, build, hosted_files
    from familiar.instance.writer import desk_upload, payload_bytes
    with pytest.raises(ValueError, match='recorded host decision'): assemble(family)
    fixture = Path(__file__).with_name('fixtures') / 'asks'
    copytree(fixture / 'family', family.root / 'family', dirs_exist_ok=True)
    assert migrate(family) == 2 and migrate(family) == 0
    envelope = json.loads(next((fixture / 'inbox').glob('*.json')).read_bytes())
    copytree(fixture / 'inbox', family.root / 'family/feedback/inbox')
    cli = lambda *args: main(['--root', str(family.root), *args])
    assert cli('intake', 'feedback-draft', envelope['id'], '--output', 'inputs/reply.toml', '--id', 'private-telling') == 0
    assert cli('intake', 'memory', str(family.root / 'inputs/reply.toml')) == 0
    assert json.loads((family.path('memory') / 'private-telling.json').read_bytes())['visibility'] == 'search-only'
    (family.root / 'family/feedback/inbox/state.json').write_text(json.dumps({'id': 'state', 'kind': 'ask_state', 'ask_id': 'witness', 'ask_state': 'private', 'received_at': '2026-11-18T12:00:00+00:00'}), encoding='utf-8')
    assert {w for w in ('remember', 'bell', 'called') if w in deliver(family, 'requests')} == {'remember'} and deliver(family, 'next') and deliver(family, 'summary')
    bad = family.root / 'family/feedback/inbox/broken.json'; bad.write_text('{', encoding='utf-8'); assert cli('family', 'requests') == 2 and str(bad) in capsys.readouterr().err; bad.unlink()
    film = 'films/ferrolho.mp4'
    mp4 = b'\0\0\0\x0cftypisom\0\0\0\x08moov\0\0\0\x08mdat'
    movie = family.path('media') / film
    movie.parent.mkdir()
    movie.write_bytes(mp4)
    folder = family.path('feeds') / 'ferrolho'
    pictures = json.loads((folder / 'pictures.json').read_bytes())
    samples = json.loads((fixture.parent / 'film.json').read_bytes())
    first, second = samples['film']['frames']
    pictures.update({key: pictures[key] | fields for key, fields in samples['pictures'].items()})
    def save(name, value):
        (folder / name).write_text(json.dumps(value), encoding='utf-8')
    save('pictures.json', pictures)
    manifest = samples['film'] | {'sha256': hashlib.sha256(mp4).hexdigest()}
    cleared = manifest | {'frames': [first], 'shareText': 'The old workshop'}
    save('film.json', cleared)
    edition = family.path('edition')
    edition.parent.mkdir(exist_ok=True)
    words = 'The private kitchen-table note'
    edition.write_text(json.dumps({'people': {'p-daniel': {'ownerNotes': [words]}}}), encoding='utf-8')
    desk = assemble(family).files
    shared = hosted_files(desk, personal=False, feedback_ids={envelope['id']})
    assert words.encode() in desk['desk/card-notes.json'] and words.encode() not in desk['graph.json']
    assert desk['desk/card-notes.json'] == hosted_files(desk, personal=True)['desk/card-notes.json']
    shown = json.loads(shared['graph.json'])['feeds'][0]['film']
    assert film in shared and shown['shareable'] and shown['frames'][0]['holder'] == 'Familiar'
    audio = (fixture.parent / 'short-tone.mp4').read_bytes()
    movie.write_bytes(audio)
    sound = cleared | {'sha256': hashlib.sha256(audio).hexdigest()}
    save('film.json', sound | {'music': samples['music']})
    held = json.loads(assemble(family).files['graph.json'])['feeds'][0]['film']
    assert not held['shareable'] and 'shareText' not in held and 'Fictional waltz' in capsys.readouterr().err
    artwork, alias, derivative = 'plates/door-bolt.png', 'plates/bolt-copy.png', 'plates/ferrolho-name.png'
    media = family.path('media') / 'manifest.json'
    catalog = json.loads(media.read_bytes())
    original = next(row for row in catalog['assets'] if row['export'] == artwork)
    paper = family.path('records') / 'home/doc-helena-baptism.json'
    held = next(row for row in catalog['assets'] if row['export'] == derivative)
    held['origin'].update(record=paper.stem, original='/' + artwork, sha256=original['sha256'])
    catalog['assets'].append(original | {'id': 'bolt-copy', 'export': alias})
    media.write_text(json.dumps(catalog), encoding='utf-8')
    pictures['bolt-copy'] = pictures[first['picture']] | {'asset': '/' + alias}
    save('pictures.json', pictures)
    chapters = json.loads((folder / 'chapters.json').read_bytes())
    save('chapters.json', [chapters[0] | {'figures': [*chapters[0]['figures'], 'bolt-copy']}, *chapters[1:]])
    build(family)
    local = json.loads((family.root / '.secrets/desk-build.json').read_bytes())['files']
    protected = {artwork, alias, derivative}
    assert protected <= local.keys()
    before = paper.read_bytes()
    record = json.loads(before)
    record['source']['rights'] = {'redistribution': False}
    paper.write_text(json.dumps(record), encoding='utf-8')
    for personal in (True, False):
        with desk_upload(family, personal=personal, remote=('sha256', local)) as (root, _, _, stale, files):
            assert protected <= set(stale) and not protected & files.keys() and 'plates/quarry-parish.png' in files
            assert all(name.encode() not in (root / 'graph.json').read_bytes() for name in protected)
    paper.write_bytes(before)
    save('keepsakes.json', {'unplaced': next(iter(samples['keepsakes'].values()))})
    reader = publication(family, 'reader', for_review=True).files()
    home = publication(family, 'reader-private').files()
    assert all('desk/card-notes.json' not in files for files in (shared, reader, home))
    for protected in (artwork, alias, derivative):
        assert protected in home and protected not in reader and protected.encode() not in reader['graph.json']
    assert film not in reader
    for payload in (*shared.values(), *reader.values()):
        assert envelope['text'].encode() not in payload_bytes(payload)
    pictures[first['picture']]['subjects'] = ['p-daniel']
    movie.write_bytes(mp4)
    save('film.json', manifest)
    (folder / 'keepsakes.json').unlink()
    save('pictures.json', pictures)
    private = assemble(family).files
    assert film in private and not json.loads(private['graph.json'])['feeds'][0]['film']['shareable']
    messages = capsys.readouterr().err
    assert f"0s ({first['picture']})" in messages and f"3s ({second['picture']}): its rights" in messages
    movie.write_bytes(mp4.replace(b'isom', b'mp42'))
    with pytest.raises(ValueError, match='sha256'):
        assemble(family)


@pytest.mark.full
def test_attached_files_are_taken_by_content_within_bounds(monkeypatch):
    import base64, io
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from familiar.desk.accounts import template
    from familiar.desk.attachments import ATTACH_LIMITS, original_key, remote_attachment_key
    from familiar.desk.aws import shared_template
    jpeg, html = b'\xff\xd8\xff\xe0' + b'0' * 60, b'<html><script>alert(1)</script>'

    class ClientFailure(Exception):
        def __init__(self, code):
            self.response = {'Error': {'Code': code}}

    stored, lock = {}, Lock()
    broken = set()
    parallel_reads = None
    def put(Key, Body, IfMatch=None, IfNoneMatch=None, ChecksumSHA256=None, **_):
        if Key in broken:
            raise ClientFailure('ServiceUnavailable')
        raw = Body.read() if hasattr(Body, 'read') else Body
        with lock:
            if (IfNoneMatch and Key in stored) or (IfMatch and stored[Key][1] != IfMatch):
                raise ClientFailure('PreconditionFailed')
            if ChecksumSHA256:
                assert base64.b64encode(hashlib.sha256(raw).digest()).decode() == ChecksumSHA256
            stored[Key] = (raw, hashlib.sha256(raw).hexdigest())
    def get(Key, **_):
        with lock:
            found = stored.get(Key)
        if parallel_reads and Key.startswith('feedback-rate/v2/') and not getattr(get, 'released', False):
            parallel_reads.wait(timeout=3)
        if not found:
            raise ClientFailure('NoSuchKey')
        return {'Body': io.BytesIO(found[0]), 'ETag': found[1]}
    def listing(Prefix, **_):
        with lock:
            return {'Contents': [{'Key': key, 'Size': len(row[0])} for key, row in stored.items() if key.startswith(Prefix)]}
    s3 = NS(put_object=put, get_object=get, list_objects_v2=listing,
            get_paginator=lambda _: NS(paginate=lambda **kw: [listing(**kw)]))
    monkeypatch.setitem(sys.modules, 'boto3', NS(client=lambda *a, **kw: s3))
    monkeypatch.setitem(sys.modules, 'botocore.exceptions', NS(ClientError=ClientFailure, BotoCoreError=RuntimeError))
    monkeypatch.setitem(sys.modules, 'botocore.config', NS(Config=lambda **kwargs: kwargs))
    for key in ('SESSION_KEY', 'BUCKET', 'COGNITO_DOMAIN', 'USER_CLIENT'):
        monkeypatch.setenv(key, 'fictional')
    runtime = {}; exec(json.loads(template())['Resources']['Feedback']['Properties']['Code']['ZipFile'], runtime)
    sub, identity = str(uuid.uuid4()), str(uuid.uuid4())
    claims = {'sub': sub, 'role': 'reader', 'login': 'x' * 16, 'exp': 2 ** 40}
    def send(path, method='POST', body=None, *, query=None, signed=True, handler=runtime['handler']):
        binary = isinstance(body, bytes)
        return handler({'rawPath': path, 'requestContext': {'http': {'method': method}},
            'cookies': ['__Host-familiar=' + runtime['signed'](claims)] if signed else [], 'queryStringParameters': query,
            'headers': {'content-type': 'application/octet-stream' if binary else 'application/json',
                        'x-familiar-role': claims['role'], 'x-familiar-edition': 'b' * 64,
                        'x-familiar-user': sub, 'x-familiar-host': 'fictional.cloudfront.net'},
            'body': base64.b64encode(body).decode() if binary else json.dumps(body), 'isBase64Encoded': binary}, None)
    request_row = {'size': len(jpeg), 'name': '../photo.jpg', 'sha256': hashlib.sha256(jpeg).hexdigest(),
                   'head': base64.b64encode(jpeg).decode()}
    slots = '/api/feedback/files'
    ask = {'id': identity, 'files': [request_row]}
    assert send(slots, body=ask, signed=False)['statusCode'] == 403
    assert send(slots, body=ask)['statusCode'] == 200
    query = {'id': identity, 'n': '1', 'part': '0'}
    assert json.loads(send('/api/feedback/file', 'PUT', html.ljust(len(jpeg)), query=query)['body']) == {'error': 'file_kind', 'file': 1}
    assert send('/api/feedback/file', 'PUT', jpeg, query=query)['statusCode'] == 201
    declared = {'n': 1, **{k: v for k, v in request_row.items() if k != 'head'}}
    remark = {'id': identity, 'kind': 'remark', 'page': '/', 'files': [declared]}
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(lambda _: send('/api/feedback', body=remark)['statusCode'], range(2))) == [200, 201]
    row = json.loads(stored['feedback/inbox/' + identity + '.json'][0])
    assert row['text'] == '' and stored[remote_attachment_key(identity, row['files'][0], 2)][0] == jpeg
    assert json.loads(send('/api/feedback/receipt', 'GET', query={'id': identity})['body']) == {'accepted': True}
    runtime['ATTACH_LIMITS'] = ATTACH_LIMITS | {'day_files': 2}
    parallel_reads = Barrier(2, action=lambda: setattr(get, 'released', True))
    with ThreadPoolExecutor(2) as pool:
        codes = pool.map(lambda _: send(slots, body={'id': str(uuid.uuid4()), 'files': [request_row]})['statusCode'], range(2))
        assert sorted(codes) == [200, 400]
    runtime['ATTACH_LIMITS'] = ATTACH_LIMITS
    identity = str(uuid.uuid4())
    words = {'id': identity, 'kind': 'remark', 'page': '/', 'text': 'Here is the family photograph.'}
    envelope = 'feedback/inbox/' + identity + '.json'
    assert send('/api/feedback', body=words)['statusCode'] == 201
    first_words = stored[envelope][0]
    ask = {'id': identity, 'single': True, 'files': [request_row]}
    assert send(slots, body=ask)['statusCode'] == 200
    query = {'id': identity, 'n': '1', 'part': '0', 'sha': declared['sha256']}
    assert send('/api/feedback/file', 'PUT', jpeg, query=query)['statusCode'] == 201
    original = original_key(identity, sub, declared | {'kind': 'jpg'})
    broken.add(original)
    with_file = words | {'file_upload': True, 'files': [declared]}
    assert send('/api/feedback', body=with_file)['statusCode'] == 503 and stored[envelope][0] == first_words
    assert json.loads(send('/api/feedback', body=words | {'text': 'Edited retry'})['body'])['text'] == words['text']
    broken.remove(original)
    monkeypatch.setenv('ATTACHMENT_STORAGE_BYTES', str(3 * len(jpeg) - 1))  # saved, parallel hold, retry
    assert 'file_storage_full' in send('/api/feedback', body=with_file)['body'] and original not in stored
    monkeypatch.setenv('ATTACHMENT_STORAGE_BYTES', str(3 * len(jpeg)))
    assert send('/api/feedback', body=with_file)['statusCode'] == 200 and stored[original][0] == jpeg
    assert json.loads(send(slots, body=ask)['body']) == {'accepted': True} and stored[envelope][0] == first_words
    claims.update(person='p-daniel', username='reader')
    put('site/desk/photo-people.json', b'{"shared_person":"p-daniel","people":{"p-daniel":"p-daniel"},"default":true}')
    shared = {}; exec(dedent(shared_template().split('        ZipFile: |\n')[1].split('\n  FeedbackUrl:')[0]), shared)
    api, share_query = '/api/feedback', {'research_share': '1', 'subject': 'p-daniel'}
    consent = {'kind': 'research_share', 'subject': 'p-daniel', 'text': 'Choice', 'page': '/', 'research_share_mode': 'self'}
    assert send(api, 'GET', query=share_query)['statusCode'] == send(api, body=consent | {'id': str(uuid.UUID(int=1)), 'research_share_allowed': True})['statusCode'] == 403
    claims.update(role='owner', username='owner')
    for handler in (runtime['handler'], shared['handler']):
        current_share = lambda: json.loads(send(api, 'GET', query=share_query, handler=handler)['body'])
        assert current_share() == {'mode': 'self', 'choice': None, 'default': False}
        for index, enabled in enumerate((True, False), start=1):
            row = consent | {'id': str(uuid.UUID(int=index)), 'research_share_allowed': enabled}
            if enabled:
                for bad in ({'research_share_years': 74}, {'research_share_years': 75.0}, {'files': [declared]}):
                    assert send(api, body=row | bad, handler=handler)['statusCode'] == 400
            assert send(api, body=row, handler=handler)['statusCode'] == 201
            assert send(api, body=row, handler=handler)['statusCode'] == 200 and send(api, body=row | {'research_share_allowed': not enabled}, handler=handler)['statusCode'] == 409
            assert current_share()['choice']['allowed'] is enabled
        for index in (1, 2):
            del stored[f'feedback/inbox/{uuid.UUID(int=index)}.json']
    media = dict(kind='guest_media', subject='p-daniel', text='No', page='/', guest_media_mode='self',
                 id=str(uuid.uuid4()), guest_media_allowed=False)
    assert send(api, body=media, handler=shared['handler'])['statusCode'] == 403
    assert send(api, body=media)['statusCode'] == 201
    assert not json.loads(send(api, 'GET', query={'guest_media': '1', 'subject': 'p-daniel'})['body'])['choice']['allowed']
    revocation = f"feedback-rate/revoked/{sub}/{'x' * 16}"
    broken.add(revocation)
    logout = send('/auth/logout', 'GET')
    assert logout['statusCode'] == 302 and all('Max-Age=0' in c for c in logout['cookies'])
    broken.remove(revocation)
    send('/auth/logout', 'GET')
    assert send('/api/feedback/file', 'PUT', jpeg, query=query)['statusCode'] == 403
    sub, scope = str(uuid.uuid4()), {'guest_cut': 'bay', 'edition': 'b' * 64}
    claims.update(sub=sub, role='guest', correspondent_id='archivist', door='d' * 32, guest_cut='bay')
    runtime['time'] = NS(time=lambda: 120, sleep=lambda _: None)
    note = words | {'page': '/g/bay/', 'build': scope['edition']}
    assert send(api, 'GET', query=scope | share_query)['statusCode'] == send(api, body=row, query=scope)['statusCode'] == 403
    grant = {'id': identity, 'build': scope['edition'], 'files': [request_row]}
    assert 'guest_scope' in send(slots, body=grant | {'single': True}, query=scope)['body']
    assert send(api, body=note | {'build': 'a' * 64}, query=scope)['statusCode'] == 409
    assert send(api, body=note | {'file_upload': True, 'files': [declared]}, query=scope)['statusCode'] == 403
    monkeypatch.setenv('ATTACHMENT_STORAGE_BYTES', str(1024**3))
    slot = json.loads(send(slots, body=grant, query=scope)['body'])['uploads'][0]
    from urllib.parse import parse_qsl
    query = dict(parse_qsl(slot['url'].partition('?')[2]))
    assert send('/api/feedback/file', 'PUT', jpeg, query=query)['statusCode'] == 201
    put(f"site/g/bay/{claims['door']}/{scope['edition']}/proposal-anchors.json", b'{"g-1":"p-amaro"}')
    proposal = note | {'kind': 'add_person', 'anchor': 'g-1', 'where': 'g-1 · Amaro', 'relation': 'child',
                       'new_person': {'given': 'Clara'}, 'text': 'Clara', 'files': [declared]}
    assert send(api, body=proposal | {'anchor': 'g-99'}, query=scope)['statusCode'] == 403
    result = send(api, body=proposal, query=scope)
    assert result['statusCode'] == 201
    receipt = json.loads(result['body'])['id']
    for guest_id in (str(uuid.uuid4()) for _ in range(19)):
        assert send(api, body=note | {'id': guest_id}, query=scope)['statusCode'] == 201
    assert send(api, body=note | {'id': str(uuid.uuid4())}, query=scope)['statusCode'] == 429
    assert send(api, body=proposal, query=scope)['statusCode'] == 200
    items = json.loads(send(api, 'GET', query=scope)['body'])['items']
    assert len(items) == 20 and all(item['id'] != identity for item in items) and any(i.get('where') == 'g-1 · Amaro' for i in items)
    assert next(item for item in items if item['id'] == receipt)['anchor'] == 'g-1' and 'p-amaro' not in json.dumps(items)
    assert send(api, 'GET', query=scope)['statusCode'] == 429
    assert send(api, body=note | {'kind': 'withdraw_person', 'previous': receipt}, query=scope)['statusCode'] == 201


@pytest.mark.full
def test_unknown_ancestor_is_never_offered_a_guess(family):
    family.path('privacy').write_text('{"life_decisions": [{"person": "p-walter", "status": "unknown", "basis": "Unresolved"}]}', encoding='utf-8')
    graph = json.loads(publication(family, 'reader-private').files()['graph.json'])
    assert not any(slot.get('guess') for slot in project(family, graph, {}, words(family))[1]['blanks'].get('p-walter', []))
