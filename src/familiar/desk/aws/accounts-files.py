# Composed after attachments.py and accounts-auth.py in the personal desk Lambda.
# ruff: noqa: F821 -- the source comes from the feedback function and the shared attachment rule.
import time
from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryFile

MISSING_OBJECT = {'NoSuchKey', 'NotFound', '404'}
S3_CONFLICT = {'PreconditionFailed', 'ConditionalRequestConflict', '412', '409'}
PICTURE_TYPE = {'jpg': 'image/jpeg', 'png': 'image/png', 'webp': 'image/webp', 'heic': 'image/heic',
                'avif': 'image/avif', 'tif': 'image/tiff', 'pdf': 'application/pdf'}


def storage(operation, **arguments):
    return getattr(s3, operation)(Bucket=os.environ['BUCKET'], **arguments)


def object_keys(prefix, **arguments):
    return {row['Key'] for row in storage('list_objects_v2', Prefix=prefix, **arguments).get('Contents', [])}


def object_json(key):
    try:
        row = storage('get_object', Key=key)
    except ClientError as exc:
        code = exc.response['Error']['Code']
        # Prefix-scoped ListBucket may cause S3 to report a missing object as 403.
        if code in MISSING_OBJECT or (code == 'AccessDenied' and key not in object_keys(key, MaxKeys=1)):
            return None, None
        raise
    with row['Body'] as body:
        return json.load(body), row['ETag']


def put_once(key, raw, **arguments):
    try:
        storage('put_object', Key=key, Body=raw, IfNoneMatch='*', **arguments)
    except ClientError as exc:
        if exc.response['Error']['Code'] not in {'PreconditionFailed', '412'}:
            raise
        return False
    return True


def logout_key(principal):
    if not re.fullmatch(r'[0-9a-f-]{36}', principal['sub']) or not re.fullmatch(r'[A-Za-z0-9_-]{16}', principal['login']):
        raise ValueError('session')
    return f"feedback-rate/revoked/{principal['sub']}/{principal['login']}"


def files_signed_out(principal):
    key = logout_key(principal)
    return key in object_keys(key, MaxKeys=1)


def files_end_session(principal):
    put_once(logout_key(principal), b'')


def upload_prefix(principal, identity, slot):
    return f"feedback-rate/upload/v2/{principal['sub']}/{identity}/{slot['first']}/"


def quota_key(principal):
    return f"feedback-rate/v2/{principal['sub']}.json"


def inbox_prefix(principal):
    if principal['role'] == 'guest':
        return f"feedback/inbox/guest/{principal['sub']}/{principal['guest_cut']}/"
    return 'feedback/inbox/'


def message_id(principal, identity):
    # A guest cannot choose a family receipt id, even by supplying its exact UUID.
    if principal['role'] == 'guest':
        return str(uuid.uuid5(uuid.UUID(principal['sub']), principal['guest_cut'] + ':' + identity))
    return identity


def belongs(principal, message):
    if message.get('sender', {}).get('sub') != principal['sub']:
        return False
    if principal['role'] == 'guest':
        return (message.get('guest_cut') == principal['guest_cut']
                and message.get('correspondent_id') == principal['correspondent_id'])
    return 'guest_cut' not in message


def own_message(principal, identity, *, for_files=False):
    message, _ = object_json(inbox_prefix(principal) + identity + '.json')
    if message and (not belongs(principal, message) or for_files and message.get('kind') in CHOICE_KINDS):
        raise Refused('file_failed')
    return message


def missing_originals(identity, message):
    if not message or message.get('attachment_storage') != 2:
        return set()  # Legacy inbox envelopes were written after their attachments.
    saved = object_keys(f'feedback/attachments/{identity}/')
    return {item['n'] for item in message['files'] if remote_attachment_key(identity, item, 2) not in saved}


def files_slots(principal, body):
    role = principal['role']
    identity, files, single = slot_request(body, role=role, edition=principal.get('edition'))
    identity = message_id(principal, identity)
    message = own_message(principal, identity, for_files=True)
    if single:
        return single_slots(principal, identity, files[0], message)
    if message:
        check_edition(principal, message.get('build'))
    missing = missing_originals(identity, message)
    if message:
        if not missing:
            return {'accepted': True}
        if files != message['files']:
            raise Refused('file_failed')

    def grant(ledger, now):
        if any(s.get('remark') == identity and s['until'] > now for s in ledger.values()):
            raise Refused('file_failed')
        return reserve(ledger, identity, files, now, principal['login'], role=role,
                       edition=principal.get('edition'))

    slot = update_quota(quota_key(principal), grant)
    hold_storage({remote_attachment_key(identity, item, 2): item['size'] for item in files})
    prefix = upload_prefix(principal, identity, slot)
    staged = object_keys(prefix)
    uploads = []
    for item in files:
        n = item['n']
        if message and n not in missing:
            continue
        for part in range(len(part_sizes(item['size']))):
            if f'{prefix}{n}.{part}' not in staged:
                uploads.append({'n': n, 'part': part,
                                'url': f'/api/feedback/file?id={identity}&n={n}&part={part}'})
    return {'uploads': uploads}


def update_quota(key, edit):
    for attempt in range(8):
        ledger, tag = object_json(key)
        updated, slot = edit(ledger or {}, int(time.time()))
        try:
            if updated != ledger:
                storage('put_object', Key=key, Body=json.dumps(updated).encode(),
                        **({'IfMatch': tag} if tag else {'IfNoneMatch': '*'}))
            return slot
        except ClientError as exc:
            if exc.response['Error']['Code'] not in S3_CONFLICT or attempt == 7:
                raise
            time.sleep((attempt + 1) / 100)


def hold_storage(originals):
    """Reserve before creating any original, including repairs of older envelopes.

    Read the shared version *before* listing. A competing writer either appears in
    the list, holds its place in this version, or forces us to repeat both reads.
    A hold outlives the 120-second invocation. Retries reuse the same object key.
    """
    cap = int(os.environ.get('ATTACHMENT_STORAGE_BYTES', STORAGE_BYTES))

    def hold(ledger, now):
        pending = {key: row for key, row in ledger.get('pending', {}).items() if row[1] > now}
        # A quick upload can use its original hold. A slow upload, a changed
        # ceiling or a grant from an older deployment requires a fresh check.
        if ledger.get('cap') == cap and all(
                key in pending and pending[key][0] >= size and pending[key][1] > now + 120
                for key, size in originals.items()):
            return ledger, None
        for key, size in originals.items():
            pending[key] = [max(size, pending.get(key, [0])[0]), now + 180]
        used, page = 0, {}
        while True:
            batch = storage('list_objects_v2', Prefix='feedback/attachments/', **page)
            for obj in batch.get('Contents', []):
                used += obj['Size']
                pending.pop(obj['Key'], None)
            if not batch.get('IsTruncated'):
                break
            page = {'ContinuationToken': batch['NextContinuationToken']}
        if used + sum(row[0] for row in pending.values()) > cap:
            raise Refused('file_storage_full')
        return {'revision': uuid.uuid4().hex, 'cap': cap, 'pending': pending}, None

    update_quota('feedback-rate/v2/storage.json', hold)


def single_slots(principal, identity, item, message):
    if principal['role'] == 'guest':
        raise Refused('guest_scope')
    prefix = original_prefix(identity, principal['sub'])
    digest = item['sha256']
    legacy = (message or {}).get('files', [])
    old = next((row for row in legacy if row['sha256'] == digest), None)
    if old and old['n'] not in missing_originals(identity, message):
        return {'accepted': True}

    def reserve_one(ledger, now):
        if ledger.get(identity, {}).get('until', 0) > now and not message:
            raise Refused('file_failed')
        saved = {row['sha256']: row['size'] for row in original_rows(prefix,
                 storage('list_objects_v2', Prefix=prefix).get('Contents', []))}
        if digest in saved:
            return ledger, None
        saved.update((row['sha256'], row['size']) for row in legacy)
        return reserve_file(ledger, identity, item, saved, now, principal['login'], role=principal['role'])

    slot = update_quota(quota_key(principal), reserve_one)
    if slot is None:
        return {'accepted': True} if message else {'uploads': []}
    hold_storage({original_key(identity, principal['sub'], item): item['size']})
    prefix = upload_prefix(principal, file_transfer(identity, digest), slot)
    return file_slots(identity, item, {key.removeprefix(prefix) for key in object_keys(prefix)})


def check_edition(principal, edition):
    if principal['role'] == 'guest' and principal['edition'] != edition:
        raise Refused('edition_changed')


def current_slot(principal, identity):
    ledger, _ = object_json(quota_key(principal))
    slot = active_slot(ledger or {}, identity, int(time.time()), principal['login'])
    check_edition(principal, slot.get('edition'))
    return slot


def files_put(principal, query, event):
    identity = str(uuid.UUID(query['id']))
    digest = query.get('sha')
    if principal['role'] == 'guest' and digest is not None:
        raise Refused('guest_scope')
    transfer = file_transfer(identity, digest) if digest is not None else identity
    part_bytes = PART_BYTES if digest is not None else LEGACY_PART_BYTES
    n, part = int(query['n']), int(query['part'])
    raw = event.get('body') or ''
    if not event.get('isBase64Encoded') or len(raw) > 4 * ((part_bytes + 2) // 3):
        raise Refused('file_large', n)
    raw = base64.b64decode(raw, validate=True)
    slot = current_slot(principal, transfer)
    if slot.get('remark') != (identity if digest is not None else None):
        raise Refused('file_failed')
    item = check_part(slot, n, part, len(raw))
    check_part_kind(item, part, raw)
    key = f'{upload_prefix(principal, transfer, slot)}{n}.{part}'
    if not put_once(key, raw):
        with storage('get_object', Key=key)['Body'] as stream:
            if stream.read(part_bytes + 1) != raw:
                raise Refused('file_failed', n)
    return {'n': n}


def files_receipt(principal, identity):
    previous, _ = object_json(inbox_prefix(principal) + identity + '.json')
    return bool(previous and belongs(principal, previous) and previous.get('kind') not in CHOICE_KINDS
                and not missing_originals(identity, previous))


def files_commit(principal, identity, data, files):
    previous = own_message(principal, identity, for_files=True)
    if previous:
        check_edition(principal, previous.get('build'))
    missing = missing_originals(identity, previous)
    if previous and not missing:
        return False
    slot = current_slot(principal, identity)
    rows = check_manifest(slot, files)
    if previous and rows != previous['files']:
        raise Refused('file_failed')

    hold_storage({remote_attachment_key(identity, item, 2): item['size'] for item in rows})
    prefix = upload_prefix(principal, identity, slot)
    created = False
    for item in rows:
        if previous and item['n'] not in missing:
            continue
        with TemporaryFile() as stream:
            read_original(prefix, item, stream, LEGACY_PART_BYTES)
            if slot['until'] <= time.time() or files_signed_out(principal):
                raise Refused('file_failed')
            if previous is None:
                data.update(files=rows, attachment_storage=2)
                created = write_inbox(principal, identity, data)
                previous = data if created else own_message(principal, identity, for_files=True)
                if not previous or previous.get('attachment_storage') != 2 or previous.get('files') != rows:
                    raise Refused('file_failed')
                missing = {r['n'] for r in rows}
            put_original(remote_attachment_key(identity, item, 2), item, stream)
    return created


def read_original(prefix, item, stream, part_bytes):
    def read(part):
        try:
            with storage('get_object', Key=f"{prefix}{item['n']}.{part}")['Body'] as body:
                return body.read(part_bytes + 1)
        except ClientError as exc:
            if exc.response['Error']['Code'] in MISSING_OBJECT | {'AccessDenied'}:
                return None
            raise
    with ThreadPoolExecutor(max_workers=4) as pool:
        parts = pool.map(read, range(len(part_sizes(item['size'], part_bytes))))
        assemble_parts(item, lambda _: next(parts), stream, part_bytes)


def put_original(key, item, stream, **metadata):
    put_once(key, stream, ContentLength=item['size'], ContentType=PICTURE_TYPE[item['kind']],
             ChecksumSHA256=base64.b64encode(bytes.fromhex(item['sha256'])).decode(), **metadata)


def single_commit(principal, identity, data, files):
    if principal['role'] == 'guest':
        raise Refused('guest_scope')
    if len(files) != 1:
        raise Refused('file_many')
    previous = own_message(principal, identity, for_files=True)
    item = files[0]
    prefix = original_prefix(identity, principal['sub'])
    digest = item['sha256']
    if not object_keys(prefix + digest, MaxKeys=1):
        transfer = file_transfer(identity, digest)
        slot = current_slot(principal, transfer)
        item = check_file_slot(slot, identity, item)
        with TemporaryFile() as stream:
            read_original(upload_prefix(principal, transfer, slot), item, stream, PART_BYTES)
            if slot['until'] <= time.time() or files_signed_out(principal):
                raise Refused('file_failed')
            key = original_key(identity, principal['sub'], item)
            hold_storage({key: item['size']})
            put_original(key, item, stream,
                         Metadata={'name64': b64(item['name'].encode('utf-8'))})
    # Photo-only remarks become visible only after the first verified original.
    if previous is None:
        created = write_inbox(principal, identity, data)
        if not created:
            own_message(principal, identity, for_files=True)
        return created
    return False
