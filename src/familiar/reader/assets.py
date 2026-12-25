# START_MODULE_CONTRACT: MOD-READER-ASSETS
# PURPOSE: Resolve permanent family media by stable identifier and verify every delivered byte.
# PRD_REF: docs/PRD.md#INSTANCE
# INVARIANTS:
# - media paths and digests cannot escape or silently change [review: engine lead]
# - embedded metadata cannot cross an unrecognized binary format [review: engine lead]
# - a publication refusal identifies the input file [review: engine lead]
# - asset collection follows declared reference fields, never same-named prose [review: engine lead]
# - a document's anchor to the reader root is navigation, never a media dependency [review: engine lead]
# - an archival gallery photo resolves without replacing the existing media catalogue [review: engine lead]
# - family-only keepsake artwork has no public asset path, including a second reference or dependency [test: tests/gate/test_desk_guarantees.py::test_family_asks_carry_over_and_private_memory]
# - a held image and its derived bytes stay out of public packets, under every registered or generated name [test: scripts/check_demo_visibility.py::check_sign_renditions]
# - source image rights follow aliases and treatments into every outside edition [review: engine lead]
# CHANGES_WITH:
# - MOD-PUBLICATION (all reachable asset text is scanned by the projection)
# - docs/reader-export.md
# :END_MODULE_CONTRACT
import json
import posixpath
import re
from html.parser import HTMLParser
from pathlib import PurePosixPath


def sha256(path):
    from familiar.instance.writer import input_digest
    return input_digest(path)


def publication_bytes(data, name, *, source=None):
    """Default-deny embedded metadata; original bytes are never edited.

    Only rendering chunks are declared for binary images. Opaque formats need
    a supported derivative; changing a file extension does not grant publication.
    """
    location = source if source is not None else name
    if name.endswith(('.html', '.svg', '.txt')):
        try:
            data.decode('utf-8-sig')
        except UnicodeDecodeError as error:
            raise ValueError(f'{location}: {error}') from error
        return data
    if data.startswith(b'\x89PNG\r\n\x1a\n'):
        allowed = {b'IHDR', b'PLTE', b'IDAT', b'IEND', b'tRNS', b'sRGB', b'gAMA', b'cHRM', b'pHYs', b'sBIT'}
        at = 8
        while at + 12 <= len(data):
            length = int.from_bytes(data[at:at + 4], 'big')
            kind = data[at + 4:at + 8]
            if kind not in allowed or at + length + 12 > len(data):
                raise ValueError(f'{location}: undeclared embedded PNG metadata or invalid chunk: {kind!r}')
            at += length + 12
            if kind == b'IEND':
                if at != len(data):
                    raise ValueError(f'{location}: undeclared trailing image metadata')
                return data
        raise ValueError(f'{location}: incomplete PNG')
    if data.startswith(b'\xff\xd8'):
        if not data.endswith(b'\xff\xd9'):
            raise ValueError(f'{location}: incomplete JPEG or undeclared trailing metadata')
        # Entropy coding escapes literal FF bytes; these sequences are markers.
        for marker in [*range(0xE1, 0xEE), 0xEF, 0xFE]:
            if bytes([0xFF, marker]) in data:
                raise ValueError(f'{location}: undeclared embedded JPEG metadata; use a clean derivative')
        for marker, signature in [(0xE0, b'JFIF\x00'), (0xEE, b'Adobe')]:
            at = 0
            while (at := data.find(bytes([0xFF, marker]), at)) >= 0:
                if data[at + 4:at + 9] != signature:
                    raise ValueError(f'{location}: undeclared JPEG application segment')
                length = int.from_bytes(data[at + 2:at + 4], 'big')
                if (marker == 0xE0 and (at + 18 > len(data) or length != 16 + 3 * data[at + 16] * data[at + 17])) or (marker == 0xEE and length != 14):
                    raise ValueError(f'{location}: undeclared JPEG application metadata length')
                at += 2
        return data
    if data.startswith(b'RIFF') and data[8:12] == b'WEBP':
        at = 12
        while at + 8 <= len(data):
            kind = data[at:at + 4]
            length = int.from_bytes(data[at + 4:at + 8], 'little')
            if kind not in {b'VP8 ', b'VP8L', b'VP8X', b'ALPH', b'ANIM', b'ANMF'}:
                raise ValueError(f'{location}: undeclared embedded WebP metadata')
            at += 8 + length + length % 2
        if at == len(data):
            return data
        raise ValueError(f'{location}: invalid WebP')
    raise ValueError(f'{location}: unsupported opaque reader media; supply PNG, JPEG, WebP or checked textual derivative')


def relative(value):
    if not isinstance(value, str) or not value or '\\' in value or ':' in value:
        raise ValueError('invalid bundle path')
    path = PurePosixPath(value)
    if path.is_absolute() or any(p in ('', '.', '..') for p in value.split('/')):
        raise ValueError('invalid bundle path')
    return path.as_posix()


def contained(root, value):
    from familiar.instance.gate import observed
    path = observed(root / relative(value)).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError('media path escapes its root')
    return path


def catalog(instance, *, omitted=(), only=None):
    from familiar.instance.gallery import KIND, asset_file, permits_display, photographs
    from familiar.reader.card_reading import OWNER_NOTES

    root = instance.path('media')
    file = root / 'manifest.json'
    data = json.loads(file.read_text(encoding='utf-8')) if file.is_file() else {'schema_version': 1, 'assets': []}
    if data.get('schema_version') != 1 or type(data.get('schema_version')) is not int:
        raise ValueError('unsupported media manifest version')
    result, ids = {}, set()
    for row in data['assets']:
        if not isinstance(row.get('id'), str) or not row['id'] or row['id'] in ids:
            raise ValueError('media ids must be unique nonempty strings')
        ids.add(row['id'])
        public = relative(row['export'])
        if public in omitted or only is not None and public != only:
            continue
        if public in result or public in {'graph.json', 'reader-profile.json', 'bundle.json', OWNER_NOTES}:
            raise ValueError('duplicate or reserved media output')
        if not row.get('kind') or not row.get('origin'):
            raise ValueError('media kind and family origin are required')
        source = contained(root, row['file'])
        if not source.is_file() or sha256(source) != row['sha256']:
            raise ValueError(f'media checksum mismatch: {row["id"]}')
        result[public] = (row, source)
    photos = photographs(instance)
    if photos and not permits_display(instance):
        return result
    for public, photo in photos.items():
        if only is not None and public != only or public in omitted or photo.get('show') == 'private':
            continue
        if public in result or public in ids:
            raise ValueError('duplicate family photograph output or media id: ' + public)
        result[public] = ({'id': public, 'kind': KIND, 'sha256': photo['sha256']}, asset_file(instance, public, photo))
    return result


def tree_icons(graph, files, origins):
    """Derive small faces only from the selected, already delivered drawings.

    Never open a family original here. A withdrawn or unselected picture cannot
    produce an icon. Keep the source digest for the same final exclusion check.
    """
    from io import BytesIO
    from familiar.instance.writer import cached_rendition, content_digest, payload_bytes

    def render():
        from PIL import Image
        with Image.open(BytesIO(payload_bytes(source))) as image:
            image.thumbnail((160, 160), Image.Resampling.LANCZOS)
            buf = BytesIO()
            image.convert('RGB').save(buf, 'JPEG', quality=88, optimize=True)
            return buf.getvalue()

    icons = {}
    for person in graph.get('people', {}).values():
        picture = person.get('portrait') or next((p for p in person.get('illustrations', [])
                                                  if p.get('role') == 'identity-question'), {})
        drawing = picture.get('ours') or {}
        if drawing.get('kind') not in {'photo-restoration', 'ours-drawing'}:
            continue
        source = files.get(drawing.get('asset', '').lstrip('/'))
        if source is None or picture.get('asset', '').lstrip('/') not in files:
            continue
        digest = content_digest(source)
        if digest not in icons:
            name = 'tree-icons/' + digest + '.jpg'
            if name in files:
                raise ValueError('A tree icon takes an existing asset name')
            files[name] = cached_rendition('jpg', ['tree-icon', 160, 88, digest], render,
                                            validate=lambda data: publication_bytes(data, name))
            origins[name] = digest
            icons[digest] = '/' + name
        drawing['treeIcon'] = icons[digest]


def used_assets(value, assets):
    """Collect local references, including inline HTML and Markdown image URLs."""
    import re

    from familiar.instance.publication import SCHEMAS
    used = set()
    def walk(node, shape='graph'):
        if node is None:
            return
        if isinstance(shape, tuple):
            for child in node.values():
                walk(child, shape[1])
            return
        if isinstance(shape, list):
            for child in node:
                walk(child, shape[0])
            return
        if isinstance(node, dict):
            schema = SCHEMAS.get(shape, {})
            for key, child in node.items():
                child_shape = schema[key].shape if key in schema else 'text'
                direct = key in {'asset', 'full', 'cover', 'orig', 'originalAsset'}
                direct |= (shape, key) in {('game-truth', 'record'), ('source', 'image')}
                if direct and child_shape == 'reference' and isinstance(child, str) and child:
                    if not child.startswith('/') or child.startswith('//'):
                        raise ValueError('reader asset must be a registered local absolute URL')
                    ref = relative(child[1:])
                    if ref not in assets:
                        raise ValueError(f'unregistered local asset: {ref}')
                    used.add(ref)
                else:
                    walk(child, child_shape)
        elif isinstance(node, list):
            for child in node:
                walk(child)
        elif isinstance(node, str):
            for ref in re.findall(r'(?:src=["\']|\]\()/([^"\'\s)<>]+)', node):
                ref = relative(ref)
                if ref not in assets:
                    raise ValueError(f'unregistered inline asset: {ref}')
                used.add(ref)
    walk(value)
    return used


def manifest_rows(instance):
    from familiar.feeds.builder import read
    from familiar.instance.gate import shared

    return shared(instance, 'media-manifest-rows',
                  lambda: {row['export']: row for row in read(instance.path('media') / 'manifest.json', {}).get('assets', [])})


def image_restrictions(instance, names, digests=()):
    """Follow identical bytes and declared derivatives across delivery catalogues."""
    from familiar.instance.gallery import photographs

    rows = manifest_rows(instance) | {name: dict(photo, source_sha256=photo['original_sha256'])
                                      for name, photo in photographs(instance).items()}
    digests = set(digests) | {rows[name]['sha256'] for name in names if name in rows}
    parents = {name: image_parents(row, rows) for name, row in rows.items()}
    while derived := {row['sha256'] for name, row in rows.items()
                      if parents[name] & digests and row['sha256'] not in digests}:
        digests.update(derived)
    return set(names) | {name for name, row in rows.items() if row['sha256'] in digests}, digests


def image_parents(row, rows):
    origin = row.get('origin')
    origin = origin if isinstance(origin, dict) else {}
    original = origin.get('original') or row.get('original_asset')
    by_name = rows.get(original.lstrip('/'), {}) if isinstance(original, str) else {}
    return {value for value in (row.get('source_sha256'), row.get('original_sha256'),
                                origin.get('sha256'), by_name.get('sha256')) if isinstance(value, str) and value}


_HOME_LICENSE = re.compile(r'\bдля\s+(?:работы\s+дома|домашнего\s+чтения)\b', re.IGNORECASE)


def home_only(row):
    """Structured redistribution refusal, including the legacy licence wording."""
    if not isinstance(row, dict):
        return False
    return (row.get('redistribution') is False or row.get('redistribution') in ('denied', 'forbidden')
            or row.get('scope') in ('home-only', 'local-only')
            or row.get('permission_status') in ('home-only', 'local-only')
            or bool(_HOME_LICENSE.search(str(row.get('license', ''))))
            or any(home_only(row.get(key)) for key in ('rights', 'source', 'origin')))


def home_media(instance, graph=None, *, films=False):
    """Resolve home-only image provenance before delivering original or derived bytes."""
    from familiar.checks.engine import load, record_paths
    from familiar.instance.gate import shared
    from familiar.instance.subjects import normalized
    from .scans import candidates, capture_path

    def find():
        from collections import defaultdict

        records, names, digests = set(), set(), set()
        rows = manifest_rows(instance)
        for rid, path in record_paths(instance).items():
            record = load(path, {})
            if not home_only(record):
                continue
            records.add(rid)
            for ref in candidates(record, all_references=True):
                candidate = ref.locator.lstrip('/')
                if candidate in rows:
                    names.add(candidate)
                elif (file := capture_path(instance, ref)) is not None and file.is_file():
                    digests.add(sha256(file))
        ancestors = defaultdict(set)
        for name, row in rows.items():
            origin = row.get('origin')
            origin = origin if isinstance(origin, dict) else {}
            refs = [row.get('source_id'), origin.get('record'), *(origin.get('records') or [])]
            parents = image_parents(row, rows)
            ancestors[row['sha256']].update(parents)
            if any(normalized(ref) in records for ref in refs if isinstance(ref, str)):
                names.add(name)
                digests.update(parents)
            elif home_only(row):
                names.add(name)
        pending = set(digests)
        while pending:
            fresh = ancestors[pending.pop()] - digests
            digests.update(fresh)
            pending.update(fresh)
        return records, names, digests

    records, authored, digests = shared(instance, 'home-only-media-rights', find)
    names = set(authored)

    def restrict(value, inherited=False):
        if isinstance(value, list):
            for item in value:
                restrict(item, inherited)
        elif isinstance(value, dict):
            refs = [value.get('record'), *value.get('_image_records', [])]
            restricted = inherited or home_only(value) or any(
                normalized(ref) in records for ref in refs if isinstance(ref, str))
            for key, child in value.items():
                image = key in ('asset', 'image', 'photoAsset', 'originalAsset', 'orig', 'ours', 'versions')
                if restricted and image and isinstance(child, str) and child.startswith('/') and not child.startswith('//'):
                    name = child[1:]
                    if name in rows or name.startswith(('family-photos/', 'tree-icons/', 'sources/scans/')):
                        names.add(name)
                elif isinstance(child, (dict, list)):
                    restrict(child, restricted and image)

    rows = manifest_rows(instance)
    restrict(graph)
    catalogues = {}
    for path in instance.path('feeds').glob('*/pictures.json'):
        pictures = load(path, {})
        catalogues[path.parent] = pictures
        restrict(pictures)
    if films:
        # Older imported feeds kept their rights statements with the export map.
        for path in instance.path('feeds').glob('*/studio/import.json'):
            imported = load(path, {})
            exports = imported.get('exports', {})
            for locator, credit in imported.get('supplemental_credits', {}).items():
                name = exports.get(locator, locator.removeprefix('media/'))
                if name in rows and isinstance(credit, dict) and any(
                        isinstance(value, str) and _HOME_LICENSE.search(value) for value in credit.values()):
                    names.add(name)
    names, digests = image_restrictions(instance, names, digests)
    if films:
        for folder, pictures in catalogues.items():
            film = load(folder / 'film.json', {})
            for frame in film.get('frames', []):
                image = pictures.get(frame.get('picture'), {})
                assets = [image.get('asset'), *(child.get('asset') if isinstance(child, dict) else child
                                                for child in (image.get('orig'), image.get('ours')))]
                if any(isinstance(asset, str) and asset.lstrip('/') in names for asset in assets):
                    if isinstance(asset := film.get('asset'), str):
                        names.add(asset.lstrip('/'))
                        if isinstance(digest := film.get('sha256'), str):
                            digests.add(digest)
                    break
    return names, digests


def bind_image_origin(instance, image):
    """The registered bytes retain their paper and rights under alternate names."""
    rows = manifest_rows(instance)
    def assets(picture):
        if isinstance(picture, str):
            yield picture.lstrip('/')
        elif isinstance(picture, dict):
            for key in ('asset', 'full', 'orig', 'ours'):
                yield from assets(picture.get(key))
            for version in picture.get('versions', []):
                yield from assets(version)

    names = set(assets(image))
    digests = {rows[name]['sha256'] for name in names if name in rows}
    origins = [row.get('origin') for name, row in rows.items() if name in names or row['sha256'] in digests]
    origins = [origin for origin in origins if isinstance(origin, dict)]
    records = set(image.get('_image_records', [])) | {origin['record'] for origin in origins if origin.get('record')}
    if records:
        image['_image_records'] = sorted(records)
    if any(origin.get('family_only') for origin in origins):
        image['family_only'] = True


def private_keepsakes(instance):
    """Find family-only artwork, including alternate exports of the same file."""
    from familiar.feeds.service import folders, read
    from familiar.instance.gate import shared

    def find():
        names = set()
        for folder in folders(instance):
            artwork = {item['asset'] for items in read(folder / 'keepsakes.json', {}).values() for item in items
                       if item.get('family_only') and item.get('asset')}
            sign = read(folder / 'feed.json', {}).get('sign') or {}
            if artwork and sign.get('keepsake') in artwork:
                artwork.add(sign['asset'])
            names.update(asset.lstrip('/') for asset in artwork)
        return names

    return shared(instance, 'private-keepsake-assets', find)


def dependencies(used, media, pages, *, omitted=()):
    """A local record page can reference its preserved scan: copy that too."""
    import re
    from urllib.parse import urlsplit

    from .documents import BACK_SCRIPT
    used = used.difference(omitted)
    pending = list(used)
    known = set(media) | set(pages)
    class References(HTMLParser):
        in_style = False

        def handle_starttag(self, tag, attrs):
            if tag == 'script' and name in pages and attrs == [('defer', None), ('src', '/' + BACK_SCRIPT)]:
                refs.append('/' + BACK_SCRIPT)
                return
            if tag in {'script', 'iframe', 'object', 'embed', 'base'}:
                raise ValueError('active document content is not a reader asset')
            self.in_style = tag == 'style'
            for key, value in attrs:
                if key.startswith('on'):
                    raise ValueError('event handler in reader asset')
                if (key.rsplit(':', 1)[-1] in {'href', 'src', 'poster'} and value
                        and not (tag == 'a' and key == 'href' and value == '/')):
                    refs.append(value)
                if key == 'srcset' and value:
                    refs.extend(part.strip().split()[0] for part in value.split(',') if part.strip())
                if key == 'style' and value:
                    self.css(value)

        def handle_endtag(self, tag):
            if tag == 'style':
                self.in_style = False

        def handle_data(self, text):
            if self.in_style:
                self.css(text)

        def css(self, text):
            if re.search(r'@import', text, re.IGNORECASE):
                raise ValueError('stylesheet imports are not self-contained')
            refs.extend(re.findall(r'url\(["\']?([^\)"\']+)', text, flags=re.IGNORECASE))
    while pending:
        name = pending.pop()
        if not name.endswith(('.html', '.svg')):
            continue
        data = pages[name] if name in pages else media[name][1].read_bytes()
        refs = []
        References().feed(data.decode('utf-8-sig'))
        for ref in refs:
            parsed = urlsplit(ref)
            if parsed.scheme or parsed.netloc or ref.startswith('//'):
                raise ValueError('external reference inside a document asset')
            if not parsed.path:
                continue
            path = relative(posixpath.normpath(posixpath.join(posixpath.dirname(name), parsed.path))
                            if not parsed.path.startswith('/') else parsed.path[1:])
            if path in omitted:
                continue
            if path not in known:
                raise ValueError('unregistered document dependency: ' + path)
            if path not in used:
                used.add(path)
                pending.append(path)
    return used
