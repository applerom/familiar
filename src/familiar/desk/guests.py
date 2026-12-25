"""A reviewed historical cut has its own address on the personal desk."""
import base64
import hashlib
import json
import mimetypes
import re
import secrets
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from familiar.checks.engine import load, record_path
from familiar.instance.gate import boundary, publication
from familiar.instance.paper_withdrawals import Withdrawals
from familiar.instance.subjects import protected_record, unreviewed_group
from familiar.instance.writer import stage_guest
from familiar.reader.assets import contained, sha256

from . import accounts, aws, doors


def check_slug(slug):
    if not isinstance(slug, str) or not re.fullmatch('[a-z0-9][a-z0-9-]{0,62}', slug):
        raise ValueError('Choose a guest slug of up to 63 lowercase letters, digits and hyphens')


def _record(instance, state, slug):
    response = aws._aws(instance, 'cloudfront-keyvaluestore', 'get-key',
                        '--kvs-arn', state['session_store'], '--key', 'guest:' + slug, missing=True)
    return json.loads(response['Value']) if response else {}


def door(instance, state, slug):
    value = _record(instance, state, slug)
    if not value.get('enabled'):
        return {}
    if not re.fullmatch('[0-9a-f]{32}', value['door']) or not re.fullmatch('[0-9a-f]{64}', value['edition']):
        raise ValueError('Invalid guest door')
    return value


def _release(value):
    if not re.fullmatch('[0-9a-f]{64}', value['edition']):
        raise ValueError('Invalid guest edition')
    if 'dependencies' in value:
        if not re.fullmatch('[0-9a-f]{32}', value['door']):
            raise ValueError('Invalid guest generation')
        return value['door'] + '/' + value['edition']
    return value['edition']


def _delete_prefix(instance, state, prefix):
    aws._aws(instance, 's3', 'rm', f"s3://{state['bucket']}/{prefix}",
             '--recursive', '--only-show-errors', binary=True, timeout=300)


def _close(instance, state, slug, reason):
    """Revoke the generation before cleaning it. A retry only touches that generation."""
    closing = None

    def revoke():
        nonlocal closing
        current = _record(instance, state, slug)
        closing = current if current.get('cleanup') else None
        if closing or not current.get('enabled') and reason is not None:
            return None
        why = reason(current) if reason is not None else 'removed'
        if not why:
            return None
        release = _release(current) if current.get('enabled') else ''
        generation = release.split('/')[0]
        closing = {'enabled': False, 'revocation': secrets.token_hex(16),
                   'cleanup': generation, 'reason': why}
        return closing

    key = 'guest:' + slug
    accounts.put_edge(instance, state, key, revoke)
    if closing is None or not closing['cleanup']:
        return
    generation = closing['cleanup']
    if not re.fullmatch('[0-9a-f]{32}|[0-9a-f]{64}', generation):
        raise ValueError('Invalid retired guest generation')
    print(f"Guest door closed: /g/{slug}/ ({closing['reason']})", flush=True)
    _delete_prefix(instance, state, f'site/g/{slug}/{generation}/')

    def finish():
        if _record(instance, state, slug) == closing:
            return {'enabled': False, 'revocation': closing['revocation']}

    accounts.put_edge(instance, state, key, finish)


def close_withdrawn(instance, state):
    result = aws._aws(instance, 'cloudfront-keyvaluestore', 'list-keys', '--kvs-arn', state['session_store'])
    slugs = [row['Key'][6:] for row in result.get('Items', []) if row['Key'].startswith('guest:')]
    if not slugs:
        return
    withdrawals = Withdrawals(instance)
    media = instance.path('media')
    manifest = load(media / 'manifest.json', {'assets': []})
    withdrawals.add_media(manifest)
    assets = {row['export']: row for row in manifest['assets']}

    from familiar.reader.guest_feeds import may_pass, private_photos
    from familiar.reader.scans import selected_capture
    from .photo_choices import guest_media_allowed
    allow_images = guest_media_allowed(instance)

    def withdrawn(scan):
        if scan.get('kind') == 'feed-media':
            from familiar.instance.gallery import photographs
            name, digest = scan['asset'], scan['sha256']
            photos = photographs(instance)
            row = assets.get(name) or photos.get(name)
            return (scan.get('photo') and not allow_images or not may_pass(row)
                    or any(withdrawals.linked(ref) for ref in ('/' + name, *scan['records']))
                    or bool(withdrawals.digests.intersection((digest, scan['source_sha256'])))
                    or name in private_photos(photos) or not row or row.get('sha256') != digest
                    or row.get('source_sha256', row.get('original_sha256')) != scan['source_sha256'])
        if not allow_images:
            return True
        record = load(record_path(instance, scan['record']), {}) if scan.get('record') else {}
        if record and (not may_pass(record) or protected_record(record) or unreviewed_group(record)):
            return True
        if scan.get('kind') == 'capture':
            _, file = selected_capture(instance, record)
            return (not file or sha256(file) != scan['sha256'] or scan['sha256'] in withdrawals.digests
                    or any(withdrawals.linked(ref) for ref in (scan['source'], scan['record'])))
        asset = assets.get(scan['asset'])
        return (any(withdrawals.linked(ref) for ref in ('/' + scan['asset'], scan['source'], scan['record']))
                or bool(withdrawals.digests.intersection((scan['sha256'], scan['source_sha256'])))
                or not asset or asset['sha256'] != scan['sha256']
                or asset.get('source_sha256') != scan['source_sha256']
                or not may_pass(asset)
                or not scan.get('imported') and record.get('kind') not in {'home-paper', 'archive-record', 'index-entry'}
                or not (path := contained(media, asset['file'])).is_file() or sha256(path) != scan['sha256'])

    def reason(slug, current):
        if 'dependencies' not in current:
            return 'scan permissions were not recorded; publish a fresh reviewed cut'
        digest = current['dependencies']
        if not re.fullmatch('[0-9a-f]{64}', digest):
            return 'scan permissions could not be verified'
        key = f'site/g/{slug}/{_release(current)}/dependencies-{digest}.json'
        with TemporaryDirectory(prefix='familiar-guest-') as temporary:
            path = Path(temporary) / 'dependencies.json'
            response = aws._aws(instance, 's3api', 'get-object', '--bucket', state['bucket'],
                                '--key', key, str(path), missing=True)
            raw = path.read_bytes() if response is not None else b''
        if hashlib.sha256(raw).hexdigest() != digest:
            return 'scan permissions could not be verified'
        if any(withdrawn(scan) for scan in json.loads(raw)):
            return 'scan permission withdrawn'

    for slug in slugs:
        check_slug(slug)
        _close(instance, state, slug, lambda current: reason(slug, current))


def binding(instance, state, slug, correspondent):
    check_slug(slug)
    if not correspondent or not re.fullmatch('[a-z0-9][a-z0-9-]{0,95}', correspondent):
        raise ValueError('Provide --correspondent with the id of a person in family/people-we-talk-to')
    path = instance._inside('family/people-we-talk-to/' + correspondent + '.json')
    card = json.loads(path.read_bytes()) if path.is_file() else {}
    if (not isinstance(card, dict) or card.get('id') != correspondent or card.get('kind', 'person') != 'person'
            or not isinstance(card.get('name'), str) or not card['name'].strip()):
        raise ValueError('A matching correspondent card with id and name is required')
    current = door(instance, state, slug)
    if not current:
        raise ValueError('Publish the reviewed guest cut before issuing this login')
    # Reuse the pool's existing 200-character binding. Only the guest role decodes it.
    return ':'.join((slug, correspondent, current['door']))


@boundary('consume')
def stage(instance, slug, cut, output):
    check_slug(slug)
    material = publication(instance, 'guest', selection=cut.read_text(encoding='utf-8-sig'))
    return stage_guest(instance, output, slug, material) / 'index.html'


@boundary('consume')
@aws.cloud_command
def deliver(instance, slug, cut):
    """Switch only this door, after every reviewed object is in place."""
    check_slug(slug)
    key = 'guest:' + slug
    names = doors.names(instance) if cut is not None else None
    state = accounts.target(instance, guest=True, names=names)
    if cut is None:
        _close(instance, state, slug, None)
        return 'Guest door closed and files removed: /g/' + slug + '/'

    close_withdrawn(instance, state)
    current = _record(instance, state, slug)
    if current.get('cleanup'):
        raise ValueError('Guest door is closing; retry publication after cleanup')
    generation = current['door'] if current.get('enabled') else secrets.token_hex(16)
    text = cut.read_text(encoding='utf-8-sig')
    material = publication(instance, 'guest', selection=text)
    edition = material.data()['edition']
    dependencies = json.dumps([use['scan_dependency'] for use in material.manifest['uses']
                               if 'scan_dependency' in use], separators=(',', ':')).encode()
    replacement = {'enabled': True, 'edition': edition, 'door': generation,
                   'dependencies': hashlib.sha256(dependencies).hexdigest()}
    prefix = f'site/g/{slug}/{_release(replacement)}/'
    with TemporaryDirectory(prefix='familiar-guest-') as temporary:
        directory = stage_guest(instance, Path(temporary) / 'upload', slug, material)
        origin = next(('https://' + host for host, route in names.items() if route.get('guest') == slug),
                      state['url'])
        aws._anonymous(state | {'url': origin}, extra=('/g/' + slug + '/',))
        material.check(instance)
        metadata = Path(temporary) / ('dependencies-' + replacement['dependencies'] + '.json')
        metadata.write_bytes(dependencies)
        # The Lambda resolves branch-local card numbers. Neither the staged reader
        # nor the review ticket carries this map of internal family identifiers.
        anchors = Path(temporary) / 'proposal-anchors.json'
        anchors.write_bytes(json.dumps(material.guest_anchors()).encode())
        payload = {name.removeprefix('piece/'): raw for name, raw in material.files().items()}
        media_types = {'.js': 'text/javascript', '.css': 'text/css', '.woff2': 'font/woff2', '.webp': 'image/webp'}

        def upload(item):
            leaf, raw = item
            path = temporary_files.get(leaf, directory / leaf)
            aws._aws(instance, 's3api', 'put-object', '--bucket', state['bucket'],
                     '--key', prefix + leaf, '--body', str(path),
                     '--checksum-sha256', base64.b64encode(hashlib.sha256(raw).digest()).decode(),
                     '--content-type', media_types.get(path.suffix) or mimetypes.guess_type(leaf)[0] or 'application/octet-stream',
                     '--cache-control', 'max-age=0,s-maxage=300,must-revalidate', timeout=300)
        temporary_files = {p.name: p for p in (metadata, anchors)}
        with ThreadPoolExecutor(max_workers=6) as pool:
            list(pool.map(upload, (payload | {name: p.read_bytes() for name, p in temporary_files.items()}).items()))

        def revalidate():
            latest = _record(instance, state, slug)
            if latest != current:
                # Removal may have listed the old prefix while this upload was still writing it.
                if not latest.get('enabled') or latest.get('door') != generation:
                    _delete_prefix(instance, state, prefix)
                raise ValueError('Guest cut or door changed during upload')
            if cut.read_text(encoding='utf-8-sig') != text:
                raise ValueError('Guest cut or door changed during upload')
            material.check(instance)
            return replacement

        accounts.put_edge(instance, state, key, revalidate)
    return 'Guest cut published: ' + (origin + '/' if origin != state['url'] else '/g/' + slug + '/')
